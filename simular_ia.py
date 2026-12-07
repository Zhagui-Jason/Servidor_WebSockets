"""Simula a la IA de Gabriel: manda detecciones (formato 2) a POST /ia del servidor.

Las arma a partir de s061.csv (lo que ve cada nodo) con ventanas de 10 s que avanzan de 1 en 1 s.
SUPUESTO (por confirmar con Gabriel): x_mm / y_mm de cada nodo es su ÚLTIMA detección dentro de la ventana.
La probabilidad y la presencia son inventadas (la IA real las calculará).

  python simular_ia.py --csv s061.csv                       # tiempo real: 1 mensaje por segundo
  python simular_ia.py --csv s061.csv --velocidad 10        # 10 veces más rápido
  python simular_ia.py --csv s061.csv --cortar-en 20        # deja de mandar tras 20 mensajes (prueba "la IA se cortó")
  python simular_ia.py --csv s061.csv --sin-persona-entre 5 10   # mensajes 5 a 10 con presencia = false

Solo usa la librería estándar.
"""

import argparse
import csv
import json
import time
import urllib.error
import urllib.request


def leer_sensores(ruta: str) -> dict[int, list[dict]]:
    """node_id -> lecturas ordenadas por tiempo."""
    por_nodo: dict[int, list[dict]] = {}
    with open(ruta, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            por_nodo.setdefault(int(r["node_id"]), []).append({
                "t_ms": int(r["t_ms"]), "n_obj": int(r["n_obj"]),
                "x_mm": float(r["x_mm"]) if r["x_mm"] else None,
                "y_mm": float(r["y_mm"]) if r["y_mm"] else None,
                "vel_cms": float(r["vel_cms"]) if r.get("vel_cms") else None,
            })
    for lecturas in por_nodo.values():
        lecturas.sort(key=lambda r: r["t_ms"])
    return por_nodo


def armar_deteccion(por_nodo: dict[int, list[dict]], fin_ms: int, ventana_s: float = 10.0, sin_persona: bool = False) -> dict:
    """Mensaje del formato 2 para la ventana que termina en fin_ms."""
    inicio_ms = int(fin_ms - ventana_s * 1000)
    nodos = []
    for node_id in sorted(por_nodo):
        con_dato = [r for r in por_nodo[node_id] if inicio_ms < r["t_ms"] <= fin_ms and r["n_obj"] > 0 and r["x_mm"] is not None]
        if con_dato and not sin_persona:
            u = con_dato[-1]
            nodos.append({"node_id": node_id, "detecta": True, "persistencia": round(len(con_dato) / (ventana_s * 10), 2),
                          "x_mm": u["x_mm"], "y_mm": u["y_mm"], "vel_cms": u["vel_cms"]})
        else:
            nodos.append({"node_id": node_id, "detecta": False, "persistencia": 0.0, "x_mm": None, "y_mm": None, "vel_cms": None})
    hay = any(n["detecta"] for n in nodos)
    return {
        "tipo": "deteccion_ia", "version": "2.0",
        "ventana": {"inicio_ms": inicio_ms, "fin_ms": fin_ms, "duracion_s": ventana_s},
        "presencia": {"hay_persona": hay, "probabilidad": 0.9 if hay else 0.05, "umbral": 0.5, "nivel": "alta" if hay else "baja"},
        "zona": None, "nodos": nodos, "segunda_opinion": {"usada": False, "fuente": None, "probabilidad": None},
        "latencia_ms": 0, "modelo": "simulador",
    }


def enviar(url: str, mensaje: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(mensaje).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--csv", required=True, help="s061.csv")
    p.add_argument("--url", default="http://127.0.0.1:8000/ia")
    p.add_argument("--velocidad", type=float, default=1.0, help="1 = un mensaje por segundo")
    p.add_argument("--cortar-en", type=int, default=None, help="dejar de mandar tras este número de mensajes")
    p.add_argument("--sin-persona-entre", type=int, nargs=2, metavar=("DESDE", "HASTA"), help="mensajes con presencia = false")
    a = p.parse_args()

    por_nodo = leer_sensores(a.csv)
    tiempos = sorted({r["t_ms"] for lecturas in por_nodo.values() for r in lecturas})
    primero, ultimo = tiempos[0] + 10_000, tiempos[-1]
    n = 0
    for fin in range(primero, ultimo + 1, 1000):
        if a.cortar_en is not None and n >= a.cortar_en:
            print("Corte simulado: la IA deja de mandar.")
            break
        vacio = bool(a.sin_persona_entre) and a.sin_persona_entre[0] <= n <= a.sin_persona_entre[1]
        try:
            r = enviar(a.url, armar_deteccion(por_nodo, fin, sin_persona=vacio))
        except (urllib.error.URLError, OSError) as e:
            raise SystemExit(f"No se pudo enviar a {a.url}: {e}. ¿Está corriendo el servidor?")
        pos = r.get("position")
        print(f"#{n} presencia={r['presence']} zona={r['zone']} pos={(pos['x'], pos['y']) if pos else None} nodos={r['nodos_usados']}")
        n += 1
        time.sleep(1.0 / a.velocidad)


if __name__ == "__main__":
    main()
