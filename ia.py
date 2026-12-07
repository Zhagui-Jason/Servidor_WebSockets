"""Recepción de la salida de la IA de Gabriel (formato 2, Sem 5).

  validar_deteccion(datos)   revisa que el JSON tenga la forma esperada
  EstadoIA                   guarda la última detección y calcula la posición con fusion.py

Reglas de la fusión de este módulo:
  - Si la IA dice que NO hay persona, no se calcula posición (position y zone quedan en None).
  - Los nodos caídos (nodos.RegistroNodos.caidos) no cuentan para la posición.
  - Si la IA dice que hay persona pero ningún nodo válido aporta posición, se avisa y no se inventa una.
  - Una detección es "vigente" solo unos segundos después de llegar (se mide con la hora de la Pi,
    no con la del mensaje, porque los relojes de los equipos no están sincronizados).

Lógica pura de Python (sin FastAPI) para poder probarla por separado.
"""

import time

from fusion import confianza, fusionar, posiciones_por_nodo, zona_de
from mapa import MapaNodos

TIPO_DETECCION = "deteccion_ia"
VIGENCIA_S = 3.0  # cuánto tiempo vale la última detección antes de decir "la IA se cortó"


def _es_numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validar_deteccion(datos) -> list[str]:
    """Devuelve la lista de errores del JSON (vacía si está bien).

    Solo revisa lo que el servidor necesita: tipo, presencia y nodos. Campos extra se aceptan
    (Gabriel puede añadir cosas sin romper el servidor).
    """
    if not isinstance(datos, dict):
        return ["el mensaje debe ser un objeto JSON"]
    errores = []
    if datos.get("tipo") != TIPO_DETECCION:
        errores.append(f'"tipo" debe ser "{TIPO_DETECCION}"')

    presencia = datos.get("presencia")
    if not isinstance(presencia, dict):
        errores.append('falta "presencia" (objeto)')
    else:
        if not isinstance(presencia.get("hay_persona"), bool):
            errores.append('"presencia.hay_persona" debe ser true o false')
        p = presencia.get("probabilidad")
        if not _es_numero(p) or not 0 <= p <= 1:
            errores.append('"presencia.probabilidad" debe ser un número entre 0 y 1')

    nodos = datos.get("nodos")
    if not isinstance(nodos, list):
        errores.append('falta "nodos" (lista)')
    else:
        for i, n in enumerate(nodos):
            if not isinstance(n, dict) or not isinstance(n.get("node_id"), int) or not isinstance(n.get("detecta"), bool):
                errores.append(f'nodos[{i}]: necesita "node_id" (entero) y "detecta" (true/false)')
            elif n["detecta"] and not (_es_numero(n.get("x_mm")) and _es_numero(n.get("y_mm"))):
                errores.append(f'nodos[{i}]: detecta=true pero x_mm / y_mm no son números')
    return errores


class EstadoIA:
    """Última detección recibida y la posición calculada a partir de ella."""

    def __init__(self, mapa: MapaNodos, vigencia_s: float = VIGENCIA_S) -> None:
        self.mapa = mapa
        self.vigencia_s = vigencia_s
        self.recibidas = 0
        self._ultimo: dict | None = None
        self._llegada_ms = 0

    def registrar(self, datos: dict, excluir: set[int] | list[int] = (), ahora_ms: int | None = None) -> dict:
        """Procesa una detección ya validada y la guarda. Devuelve el resultado calculado."""
        ahora_ms = int(time.time() * 1000) if ahora_ms is None else ahora_ms
        excluir = set(excluir)
        presencia = datos["presencia"]
        hay = presencia["hay_persona"]
        prob = float(presencia["probabilidad"])
        advertencias = []

        posicion = zona = conf = None
        usados: list[int] = []
        if hay:
            fusion = fusionar(posiciones_por_nodo(datos["nodos"], self.mapa, excluir))
            if fusion is None:
                advertencias.append("la IA dice que hay persona pero ningún nodo válido aporta posición")
            else:
                posicion = {"x": round(fusion["x"], 3), "y": round(fusion["y"], 3), "z": 0.0}
                zona = zona_de(fusion["x"], fusion["y"], self.mapa)
                usados = fusion["nodos_usados"]
                conf = confianza(prob, len(usados))
        if excluir:
            advertencias.append(f"nodos fuera de la fusión por estar caídos: {sorted(excluir)}")
        desconocidos = sorted({n["node_id"] for n in datos["nodos"] if n["node_id"] not in self.mapa})
        if desconocidos:
            advertencias.append(f"nodos que no están en el mapa, ignorados: {desconocidos}")

        self._ultimo = {
            "presence": hay,
            "prob": prob,
            "zone": zona,
            "position": posicion,
            "confidence": conf,
            "nodos_usados": usados,
            "ventana": datos.get("ventana"),
            "zona_ia": datos.get("zona"),  # la zona que propone la IA, solo para comparar
        }
        self._llegada_ms = ahora_ms
        self.recibidas += 1
        return {**self._ultimo, "advertencias": advertencias}

    def ultimo(self, ahora_ms: int | None = None) -> dict | None:
        """Última detección con su antigüedad (hace_ms), o None si nunca llegó una."""
        if self._ultimo is None:
            return None
        ahora_ms = int(time.time() * 1000) if ahora_ms is None else ahora_ms
        return {**self._ultimo, "hace_ms": ahora_ms - self._llegada_ms, "vigente": self.vigente(ahora_ms)}

    def vigente(self, ahora_ms: int | None = None) -> bool:
        """True si llegó una detección hace menos de `vigencia_s` segundos."""
        if self._ultimo is None:
            return False
        ahora_ms = int(time.time() * 1000) if ahora_ms is None else ahora_ms
        return ahora_ms - self._llegada_ms <= self.vigencia_s * 1000
