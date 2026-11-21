
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field
import asyncio
import time

from nodos import RegistroNodos

app = FastAPI()

# Estado de los nodos ESP32 (paquetes recibidos por HTTP)
registro = RegistroNodos()

# Coordenadas ficticias para las pruebas
posiciones = [
    {"x": 1.4, "y": 2.2, "z": 0.0},
    {"x": 2.0, "y": 2.5, "z": 0.0},
    {"x": 2.5, "y": 3.0, "z": 0.0},
    {"x": 1.8, "y": 3.2, "z": 0.0}
]


# ---------- Formato 1: Nodo -> Pi (HTTP POST) ----------

class Muestra(BaseModel):
    # Cada sensor trae campos distintos (rssi, distancia, ...): solo t_ms es obligatorio.
    model_config = ConfigDict(extra="allow")
    t_ms: int


class PaqueteNodo(BaseModel):
    node_id: int = Field(ge=1)
    seq: int = Field(ge=0)
    t_ms: int
    battery_pct: int = Field(ge=0, le=100)
    sensor: str
    samples: list[Muestra] = Field(min_length=1)


@app.get("/")
async def inicio():
    return {"mensaje": "Servidor de tesis funcionando"}


@app.post("/ingest")
async def ingest(paquete: PaqueteNodo):
    resultado = registro.registrar(paquete.model_dump())
    if resultado["perdidos"]:
        print(f"Nodo {paquete.node_id}: faltaron {resultado['perdidos']} paquete(s) antes de seq={paquete.seq}")
    return {"ok": True, **resultado}


@app.get("/nodos")
async def estado_nodos():
    return registro.resumen()


# ---------- Formato 3: Pi -> VR (WebSocket falso) ----------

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
