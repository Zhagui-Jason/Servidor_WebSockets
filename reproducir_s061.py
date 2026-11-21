"""Reproduce el CSV simulado de Gabriel (s061.csv) hacia el servidor, como si fueran nodos reales.

Agrupa las filas de cada nodo en paquetes del formato 1 (sensor "radar_mmwave") y los manda
a /ingest. Solo usa la librería estándar. Ejemplos:
  python reproducir_s061.py --csv s061.csv                  # 10x más rápido que el tiempo real
  python reproducir_s061.py --csv s061.csv --velocidad 1    # en tiempo real (unos 2 minutos)
  python reproducir_s061.py --csv s061.csv --velocidad 100  # casi instantáneo
"""

import argparse
import csv
import json
import time
import urllib.error
import urllib.request

PASO_MUESTRAS_S = 0.1  # el CSV trae una muestra cada ~100 ms


def paquetes_desde_csv(ruta: str, muestras_por_paquete: int):
    """Genera (indice_de_paquete, lista_de_paquetes_de_todos_los_nodos), en orden de tiempo."""
    por_nodo: dict[int, list[dict]] = {}
    with open(ruta, newline="", encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            por_nodo.setdefault(int(fila["node_id"]), []).append({
                "t_ms": int(fila["t_ms"]),
                "n_obj": int(fila["n_obj"]),
                "x_mm": float(fila["x_mm"]),
                "y_mm": float(fila["y_mm"]),
                "vel_cms": float(fila["vel_cms"]),
            })
    total = max(len(m) for m in por_nodo.values())
    n_paquetes = -(-total // muestras_por_paquete)  # división hacia arriba
    for i in range(n_paquetes):
        paquetes = []
        for node_id, muestras in sorted(por_nodo.items()):
            trozo = muestras[i * muestras_por_paquete:(i + 1) * muestras_por_paquete]
            if not trozo:
                continue
            paquetes.append({
                "node_id": node_id,
                "seq": i,
                "t_ms": trozo[-1]["t_ms"],
                "battery_pct": 100,
                "sensor": "radar_mmwave",
                "samples": trozo,
            })
        yield i, paquetes


def enviar(url: str, paquete: dict) -> str:
    peticion = urllib.request.Request(
        url,
        data=json.dumps(paquete).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(peticion, timeout=3) as r:
            return r.read().decode()
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}: {e.read().decode()}"
    except OSError as e:
        return f"sin conexión: {e}"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--csv", required=True, help="ruta de s061.csv")
    p.add_argument("--url", default="http://127.0.0.1:8000/ingest")
    p.add_argument("--velocidad", type=float, default=10.0, help="1 = tiempo real, 10 = diez veces más rápido")
    p.add_argument("--muestras-por-paquete", type=int, default=10, help="10 muestras = 1 paquete por segundo y nodo")
    a = p.parse_args()

    espera = a.muestras_por_paquete * PASO_MUESTRAS_S / a.velocidad
    enviados = errores = 0
    for i, paquetes in paquetes_desde_csv(a.csv, a.muestras_por_paquete):
        for paquete in paquetes:
            respuesta = enviar(a.url, paquete)
            enviados += 1
            if '"ok":true' not in respuesta:
                errores += 1
                print(f"nodo {paquete['node_id']} seq={i}: {respuesta}")
        if i % 20 == 0:
            print(f"paquete {i}: enviados {enviados}, con error {errores}")
        time.sleep(espera)
    print(f"Listo: {enviados} paquetes enviados, {errores} con error")


if __name__ == "__main__":
    main()
