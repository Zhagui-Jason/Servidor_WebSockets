"""Mapa base de los nodos (Sem 4).

Cada nodo ve a la persona en SU propio sistema de coordenadas. Este módulo guarda dónde está
cada nodo en el mapa común y convierte lo que ve cada uno a ese mapa.

Convenciones (acordadas con los datos simulados de Gabriel y verificadas contra su verdad):

  Mapa común:    sistema de ejes del equipo: origen en el piso bajo el nodo 1, X hacia el nodo 2,
                 Y hacia adentro de la sala, en metros.
                 La altura Z queda fija a la altura del suelo (z = 0), como indica el SRS.
  Ángulos:       "mira_grados" se mide desde el eje X positivo, en sentido antihorario
                 (90 = hacia +Y, 270 = hacia -Y).
  Cada nodo:     y = hacia donde mira el nodo (adelante), x = a su derecha, en milímetros.

La posición de los nodos está en config/nodos.csv (columnas: node_id, x_m, y_m, mira_grados).
Lógica pura de Python (sin FastAPI) para poder probarla por separado.
"""

import csv
import math
from dataclasses import dataclass
from pathlib import Path

RUTA_POR_DEFECTO = Path(__file__).parent / "config" / "nodos.csv"

# La altura real no se puede estimar con los nodos en un solo plano (ver SRS): z fija en el suelo.
Z_SUELO_M = 0.0


@dataclass(frozen=True)
class Nodo:
    node_id: int
    x_m: float
    y_m: float
    mira_grados: float


class MapaNodos:
    def __init__(self, nodos: list[Nodo]) -> None:
        if not nodos:
            raise ValueError("el mapa de nodos está vacío")
        ids = [n.node_id for n in nodos]
        if len(set(ids)) != len(ids):
            raise ValueError("hay node_id repetidos en el mapa de nodos")
        self.nodos = {n.node_id: n for n in nodos}

    def __contains__(self, node_id: int) -> bool:
        return node_id in self.nodos

    def listar(self) -> list[dict]:
        """Nodos en orden, listos para devolver como JSON."""
        return [
            {"node_id": n.node_id, "x_m": n.x_m, "y_m": n.y_m, "z_m": Z_SUELO_M, "mira_grados": n.mira_grados}
            for _, n in sorted(self.nodos.items())
        ]

    def centro(self) -> tuple[float, float]:
        """Punto medio de los nodos (sirve para decidir si alguien está en el centro de la sala)."""
        n = len(self.nodos)
        return (sum(p.x_m for p in self.nodos.values()) / n, sum(p.y_m for p in self.nodos.values()) / n)

    def a_mapa_comun(self, node_id: int, x_mm: float, y_mm: float) -> tuple[float, float]:
        """Pasa un punto visto por un nodo (en mm, x = derecha, y = adelante) al mapa común (en m).

        Lanza KeyError si el nodo no está en el mapa.
        """
        nodo = self.nodos[node_id]
        theta = math.radians(nodo.mira_grados)
        adelante = (math.cos(theta), math.sin(theta))   # hacia donde mira el nodo
        derecha = (math.sin(theta), -math.cos(theta))   # adelante girado 90° en sentido horario
        x, y = x_mm / 1000.0, y_mm / 1000.0
        return (
            nodo.x_m + y * adelante[0] + x * derecha[0],
            nodo.y_m + y * adelante[1] + x * derecha[1],
        )


def cargar_mapa(ruta=RUTA_POR_DEFECTO) -> MapaNodos:
    """Lee config/nodos.csv. Si falta una columna o un valor no es número, lanza un error claro."""
    columnas = {"node_id", "x_m", "y_m", "mira_grados"}
    with open(ruta, newline="", encoding="utf-8") as f:
        lector = csv.DictReader(f)
        faltan = columnas - set(lector.fieldnames or [])
        if faltan:
            raise ValueError(f"{ruta}: faltan las columnas {sorted(faltan)}")
        nodos = []
        for numero, fila in enumerate(lector, start=2):  # la fila 1 es el encabezado
            try:
                nodos.append(Nodo(
                    node_id=int(fila["node_id"]),
                    x_m=float(fila["x_m"]),
                    y_m=float(fila["y_m"]),
                    mira_grados=float(fila["mira_grados"]),
                ))
            except (TypeError, ValueError) as e:
                raise ValueError(f"{ruta}, fila {numero}: valor no válido ({e})") from e
    return MapaNodos(nodos)
