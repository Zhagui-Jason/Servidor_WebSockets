"""Grabador de sesiones etiquetadas (Sem 3).

Cada sesión crea una carpeta dentro de grabaciones/ con:
  - meta.json      : etiqueta de la sesión, hora de inicio/fin y cuántos paquetes llegaron
  - paquetes.jsonl : un paquete del formato 1 por línea, con "recibido_ms" (hora de la Pi)

Lógica pura de Python (sin FastAPI) para poder probarla por separado.
"""

import json
import time
from pathlib import Path

CARPETA_POR_DEFECTO = Path(__file__).parent / "grabaciones"


def _ahora_ms() -> int:
    return int(time.time() * 1000)


def comprobar_coherencia(etiqueta: dict) -> str | None:
    """Revisa que los campos de la etiqueta no se contradigan entre sí.

    Devuelve un mensaje de error, o None si todo es coherente. Evita grabar sesiones
    mal etiquetadas, que luego ensuciarían el entrenamiento de la IA.
    """
    if etiqueta.get("barrera") == "ninguna" and (etiqueta.get("material") or etiqueta.get("grosor_cm")):
        return "con barrera 'ninguna' no se indica material ni grosor"
    if not etiqueta.get("presencia") and (etiqueta.get("movimiento") or etiqueta.get("posicion_real")):
        return "sin presencia no hay movimiento ni posición real"
    return None


class Grabador:
    def __init__(self, carpeta=CARPETA_POR_DEFECTO) -> None:
        self.carpeta = Path(carpeta)
        self._archivo = None
        self._dir: Path | None = None
        self._meta: dict | None = None

    @property
    def activa(self) -> bool:
        return self._archivo is not None

    def iniciar(self, etiqueta: dict) -> dict:
        if self.activa:
            raise RuntimeError("ya hay una grabación en curso")
        base = time.strftime("%Y%m%d-%H%M%S")
        carpeta = self.carpeta / base
        n = 2
        while carpeta.exists():  # dos sesiones iniciadas en el mismo segundo
            carpeta = self.carpeta / f"{base}-{n}"
            n += 1
        carpeta.mkdir(parents=True)
        self._dir = carpeta
        self._archivo = open(carpeta / "paquetes.jsonl", "a", encoding="utf-8")
        self._meta = {
            "id": carpeta.name,
            "inicio_ms": _ahora_ms(),
            "fin_ms": None,
            "etiqueta": etiqueta,
            "paquetes": 0,
            "paquetes_por_nodo": {},
        }
        self._guardar_meta()
        return dict(self._meta)

    def registrar(self, paquete: dict) -> bool:
        """Guarda un paquete si hay una grabación en curso."""
        if not self.activa:
            return False
        self._archivo.write(json.dumps(paquete, ensure_ascii=False) + "\n")
        self._archivo.flush()
        self._meta["paquetes"] += 1
        nodo = str(paquete.get("node_id"))
        por_nodo = self._meta["paquetes_por_nodo"]
        por_nodo[nodo] = por_nodo.get(nodo, 0) + 1
        return True

    def detener(self) -> dict:
        if not self.activa:
            raise RuntimeError("no hay una grabación en curso")
        self._archivo.close()
        self._meta["fin_ms"] = _ahora_ms()
        self._guardar_meta()
        resumen = dict(self._meta)
        self._archivo = None
        self._dir = None
        self._meta = None
        return resumen

    def estado(self) -> dict:
        if not self.activa:
            return {"grabando": False}
        return {"grabando": True, **self._meta}

    def _guardar_meta(self) -> None:
        with open(self._dir / "meta.json", "w", encoding="utf-8") as f:
            json.dump(self._meta, f, ensure_ascii=False, indent=2)
