"""Comprueba el mapa base contra los datos simulados de Gabriel.

Convierte lo que ve cada nodo (s061.csv) al mapa común y lo compara con la posición real
(s061_verdad.csv). Sirve para validar el mapa ahora y la trilateración después (Sem 5).

Solo usa la librería estándar. Ejemplo:
  python probar_mapa.py --sensores s061.csv --verdad s061_verdad.csv
"""

import argparse
import csv
import math
import statistics as st

from mapa import cargar_mapa


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--sensores", required=True, help="s061.csv (lo que ve cada nodo)")
    p.add_argument("--verdad", required=True, help="s061_verdad.csv (dónde estaba la persona)")
    p.add_argument("--nodos", default=None, help="CSV de nodos (por defecto config/nodos.csv)")
    a = p.parse_args()

    mapa = cargar_mapa(a.nodos) if a.nodos else cargar_mapa()

    with open(a.verdad, newline="", encoding="utf-8") as f:
        verdad = {int(r["t_ms"]): (float(r["x_real_m"]), float(r["y_real_m"])) for r in csv.DictReader(f)}

    puntos_por_instante: dict[int, list[tuple[float, float]]] = {}
    sin_nodo = 0
    with open(a.sensores, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if int(r["n_obj"]) == 0:
                continue  # ese nodo no vio a nadie en este instante
            node_id = int(r["node_id"])
            if node_id not in mapa:
                sin_nodo += 1
                continue
            puntos_por_instante.setdefault(int(r["t_ms"]), []).append(
                mapa.a_mapa_comun(node_id, float(r["x_mm"]), float(r["y_mm"]))
            )

    por_nodo, promedio = [], []
    for t, puntos in puntos_por_instante.items():
        if t not in verdad:
            continue
        vx, vy = verdad[t]
        por_nodo += [math.hypot(x - vx, y - vy) for x, y in puntos]
        mx = sum(x for x, _ in puntos) / len(puntos)
        my = sum(y for _, y in puntos) / len(puntos)
        promedio.append(math.hypot(mx - vx, my - vy))

    if not promedio:
        raise SystemExit("No hay instantes en común entre los sensores y la verdad (revisa t_ms).")
    if sin_nodo:
        print(f"Aviso: {sin_nodo} lecturas de nodos que no están en el mapa, ignoradas.")
    print(f"Instantes comparados: {len(promedio)}")
    print(f"Error medio por nodo:               {st.mean(por_nodo):.3f} m")
    print(f"Error medio promediando los nodos:  {st.mean(promedio):.3f} m")
    print(f"Mediana (promediando los nodos):    {st.median(promedio):.3f} m")
    print(f"Peor caso (promediando los nodos):  {max(promedio):.3f} m")


if __name__ == "__main__":
    main()
