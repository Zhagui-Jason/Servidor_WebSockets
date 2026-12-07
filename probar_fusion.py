"""Mide qué tan bien la fusión (fusion.py) encuentra a la persona, contra la posición real.

Para cada instante de s061.csv fusiona los nodos que detectan (mediana) y compara con s061_verdad.csv.
También cuenta cuántas veces la zona calculada coincide con la zona real del CSV de verdad.

  python probar_fusion.py --sensores s061.csv --verdad s061_verdad.csv [--nodos nodos_sala.csv]

Solo usa la librería estándar.
"""

import argparse
import csv
import math
import statistics as st

from fusion import fusionar, posiciones_por_nodo, zona_de
from mapa import cargar_mapa


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--sensores", required=True)
    p.add_argument("--verdad", required=True)
    p.add_argument("--nodos", default=None, help="CSV de nodos (por defecto config/nodos.csv)")
    a = p.parse_args()
    mapa = cargar_mapa(a.nodos) if a.nodos else cargar_mapa()

    with open(a.verdad, newline="", encoding="utf-8") as f:
        verdad = {int(r["t_ms"]): (float(r["x_real_m"]), float(r["y_real_m"]), r.get("zona", "")) for r in csv.DictReader(f)}

    nodos_por_t: dict[int, list[dict]] = {}
    with open(a.sensores, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            nodos_por_t.setdefault(int(r["t_ms"]), []).append({
                "node_id": int(r["node_id"]), "detecta": int(r["n_obj"]) > 0,
                "x_mm": float(r["x_mm"]) if r["x_mm"] else None, "y_mm": float(r["y_mm"]) if r["y_mm"] else None})

    errores, zonas_ok, zonas_tot, sin_dato = [], 0, 0, 0
    for t, nodos in nodos_por_t.items():
        if t not in verdad:
            continue
        f = fusionar(posiciones_por_nodo(nodos, mapa))
        if f is None:
            sin_dato += 1
            continue
        vx, vy, zona_real = verdad[t]
        errores.append(math.hypot(f["x"] - vx, f["y"] - vy))
        if zona_real:
            zonas_tot += 1
            zonas_ok += zona_de(f["x"], f["y"], mapa) == zona_real

    if not errores:
        raise SystemExit("No hay instantes en común entre los sensores y la verdad (revisa t_ms).")
    print(f"Instantes comparados:        {len(errores)} (sin ningún nodo detectando: {sin_dato})")
    print(f"Error medio de la fusión:    {st.mean(errores):.3f} m")
    print(f"Mediana del error:           {st.median(errores):.3f} m")
    print(f"Peor caso:                   {max(errores):.3f} m")
    print(f"Instantes con error > 0,5 m: {sum(e > 0.5 for e in errores)}")
    if zonas_tot:
        print(f"Zona acertada:               {zonas_ok}/{zonas_tot} ({100 * zonas_ok / zonas_tot:.0f} %)")
    else:
        print("Zona: el CSV de verdad no trae la columna 'zona' con datos.")


if __name__ == "__main__":
    main()
