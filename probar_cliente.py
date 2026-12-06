"""Cliente de prueba del WebSocket /ws.

  python probar_cliente.py              # recibe 10 mensajes
  python probar_cliente.py --calibrar   # además pide la calibración, como hará la app de Johnny
  python probar_cliente.py --url ws://192.168.1.25:8000/ws   # contra el servidor de otro equipo
"""

import argparse
import asyncio
import json

import websockets


async def probar(url: str, calibrar: bool, cantidad: int) -> None:
    async with websockets.connect(url) as websocket:
        print("Conectado al servidor")

        if calibrar:
            print('Enviando: {"type": "calibration_request"}')
            await websocket.send(json.dumps({"type": "calibration_request"}))

        for _ in range(cantidad):
            mensaje = await websocket.recv()
            tipo = json.loads(mensaje).get("type")
            etiqueta = "CALIBRACIÓN" if tipo == "calibration_nodes" else "Dato"
            print(f"{etiqueta} recibido ({tipo}):", mensaje)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="ws://127.0.0.1:8000/ws")
    p.add_argument("--calibrar", action="store_true", help="pide las posiciones de los nodos")
    p.add_argument("--cantidad", type=int, default=10, help="cuántos mensajes recibir")
    a = p.parse_args()
    asyncio.run(probar(a.url, a.calibrar, a.cantidad))
