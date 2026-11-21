"""Simula un nodo ESP32 mandando el formato 1 al servidor.

Solo usa la librería estándar. Ejemplos:
  python simular_nodo.py                          # nodo 1, 20 paquetes, 1 por segundo
  python simular_nodo.py --node-id 3 --hz 5       # 5 paquetes por segundo
  python simular_nodo.py --perdida 0.2            # pierde ~20% de los paquetes a propósito
  python simular_nodo.py --reiniciar-en 10        # simula un reinicio del nodo en el paquete 10
"""

import argparse
import json
import random
import time
import urllib.error
import urllib.request


def ahora_ms() -> int:
    return int(time.time() * 1000)


def construir_paquete(node_id: int, seq: int, bateria: int) -> dict:
    t = ahora_ms()
    return {
        "node_id": node_id,
        "seq": seq,
        "t_ms": t,
        "battery_pct": bateria,
        "sensor": "wifi_rssi",
        "samples": [
            {"t_ms": t - 100, "rssi": random.randint(-70, -55)},
            {"t_ms": t, "rssi": random.randint(-70, -55)},
        ],
    }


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
    p.add_argument("--url", default="http://127.0.0.1:8000/ingest")
    p.add_argument("--node-id", type=int, default=1)
    p.add_argument("--paquetes", type=int, default=20)
    p.add_argument("--hz", type=float, default=1.0, help="paquetes por segundo")
    p.add_argument("--perdida", type=float, default=0.0, help="probabilidad (0 a 1) de no enviar un paquete")
    p.add_argument("--reiniciar-en", type=int, default=None, help="número de paquete donde el seq vuelve a 0")
    a = p.parse_args()

    seq = 0
    bateria = 100
    for i in range(a.paquetes):
        if a.reiniciar_en is not None and i == a.reiniciar_en:
            seq = 0
            print("-- el nodo se reinicia (seq vuelve a 0) --")
        if random.random() < a.perdida:
            print(f"seq={seq}: NO enviado (pérdida simulada)")
        else:
            print(f"seq={seq}:", enviar(a.url, construir_paquete(a.node_id, seq, bateria)))
        seq += 1
        bateria = max(0, bateria - (1 if random.random() < 0.1 else 0))
        time.sleep(1 / a.hz)


if __name__ == "__main__":
    main()
