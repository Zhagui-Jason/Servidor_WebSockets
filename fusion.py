"""Fusión de los nodos (Sem 5): de lo que ve cada nodo a UNA posición de la persona.

Entrada: la lista "nodos" del formato 2 de Gabriel (node_id, detecta, x_mm, y_mm, ...).
Pasos:
  1. Cada nodo que detecta se pasa al mapa común con mapa.a_mapa_comun.
  2. Se combinan con la MEDIANA de cada coordenada (no el promedio): un nodo que se equivoca
     mucho pesa menos. Con los datos simulados bajó los instantes malos de 24 a 8 de 1.189.
  3. Se calcula en qué zona está (centro o la más cercana a un nodo).

Lógica pura de Python (sin FastAPI) para poder probarla por separado.
"""

import math
import statistics as st

from mapa import MapaNodos

# A menos de esta distancia del centro de la sala se dice "centro" (provisional, ajustar con datos reales).
RADIO_CENTRO_M = 0.8


def posiciones_por_nodo(nodos: list[dict], mapa: MapaNodos, excluir: set[int] | frozenset = frozenset()) -> dict[int, tuple[float, float]]:
    """Posición (x, y en m) que propone cada nodo que detecta, ya en el mapa común.

    Se saltan: nodos que no detectan, con x_mm/y_mm nulos, que no están en el mapa o que están en `excluir`.
    """
    resultado = {}
    for n in nodos:
        node_id = n.get("node_id")
        if node_id in excluir or node_id not in mapa:
            continue
        if not n.get("detecta") or n.get("x_mm") is None or n.get("y_mm") is None:
            continue
        resultado[node_id] = mapa.a_mapa_comun(node_id, float(n["x_mm"]), float(n["y_mm"]))
    return resultado


def fusionar(puntos: dict[int, tuple[float, float]]) -> dict | None:
    """Mediana de las posiciones de los nodos. None si ningún nodo aporta.

    Devuelve x, y (m), cuántos nodos se usaron y la dispersión (distancia máxima de un nodo
    a la posición fusionada: si es grande, los nodos no se ponen de acuerdo).
    """
    if not puntos:
        return None
    x = st.median(p[0] for p in puntos.values())
    y = st.median(p[1] for p in puntos.values())
    dispersion = max(math.hypot(px - x, py - y) for px, py in puntos.values())
    return {"x": x, "y": y, "nodos_usados": sorted(puntos), "dispersion_m": dispersion}


def zona_de(x: float, y: float, mapa: MapaNodos, radio_centro: float = RADIO_CENTRO_M) -> str:
    """"centro" si está cerca del medio de la sala; si no, "zona_<id>" del nodo más cercano."""
    cx, cy = mapa.centro()
    if math.hypot(x - cx, y - cy) < radio_centro:
        return "centro"
    cercano = min(mapa.nodos.values(), key=lambda n: math.hypot(x - n.x_m, y - n.y_m))
    return f"zona_{cercano.node_id}"


def confianza(probabilidad: float, nodos_usados: int) -> float:
    """Confianza de la posición (0 a 1). PROVISIONAL: la probabilidad de la IA, rebajada si
    detectan menos de 3 nodos (con 1 o 2 nodos la posición es poco fiable)."""
    return round(max(0.0, min(1.0, probabilidad)) * min(nodos_usados, 3) / 3, 2)
