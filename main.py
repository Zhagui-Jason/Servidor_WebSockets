
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import asyncio
import time

app = FastAPI()

# Coordenadas ficticias para las pruebas
posiciones = [
    {"x": 1.4, "y": 2.2, "z": 0.0},
    {"x": 2.0, "y": 2.5, "z": 0.0},
    {"x": 2.5, "y": 3.0, "z": 0.0},
    {"x": 1.8, "y": 3.2, "z": 0.0}
]

@app.get("/")
async def inicio():
    return {"mensaje": "Servidor de tesis funcionando"}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):

    await websocket.accept()

    print("Cliente conectado")

    contador = 0

    try:
        while True:

            posicion = posiciones[contador % len(posiciones)]

            datos = {
                "t_ms": int(time.time() * 1000),
                "presence": True,
                "prob": 0.91,
                "zone": "B2",
                "position": posicion,
                "confidence": 0.7
            }

            await websocket.send_json(datos)

            contador += 1

            await asyncio.sleep(1)

    except WebSocketDisconnect:
        print("Cliente desconectado")
