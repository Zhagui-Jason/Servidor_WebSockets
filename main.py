
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal
import asyncio
import time

from grabador import Grabador, comprobar_coherencia
from nodos import RegistroNodos

app = FastAPI()

# Estado de los nodos ESP32 (paquetes recibidos por HTTP)
registro = RegistroNodos()

# Grabador de sesiones etiquetadas (guarda en la carpeta grabaciones/)
grabador = Grabador()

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
    datos = paquete.model_dump()
    resultado = registro.registrar(datos)
    if resultado["perdidos"]:
        print(f"Nodo {paquete.node_id}: faltaron {resultado['perdidos']} paquete(s) antes de seq={paquete.seq}")
    # Si hay una grabación en curso, se guarda el paquete con la hora de llegada a la Pi.
    # Un paquete duplicado no se guarda dos veces.
    if resultado["estado"] != "duplicado":
        grabador.registrar({**datos, "recibido_ms": int(time.time() * 1000)})
    return {"ok": True, "grabando": grabador.activa, **resultado}


@app.get("/nodos")
async def estado_nodos():
    return registro.resumen()


# ---------- Grabador de sesiones etiquetadas ----------

class PosicionReal(BaseModel):
    """Dónde estaba la persona de verdad, en el mapa común (origen en el centro)."""
    x_m: float
    y_m: float


class EtiquetaSesion(BaseModel):
    """Qué pasaba durante la sesión. La IA de Gabriel aprende de estas etiquetas."""

    # --- Obligatorias ---
    presencia: bool                      # ¿había una persona durante la sesión?
    barrera: Literal["ninguna", "puerta", "panel", "escombro"]  # qué había entre el nodo y la persona

    # --- Opcionales (el LD2450 de 24 GHz depende mucho del material que atraviesa) ---
    material: Literal["madera", "plastico", "yeso", "metal", "concreto", "otro"] | None = None
    grosor_cm: float | None = Field(default=None, ge=0)         # grosor de la barrera
    movimiento: Literal["quieto", "caminando"] | None = None     # el sensor detecta sobre todo movimiento
    distancia_m: float | None = Field(default=None, ge=0)        # distancia de la persona al nodo
    posicion_real: PosicionReal | None = None                    # para comparar con la estimación
    nota: str = ""

    @model_validator(mode="after")
    def campos_coherentes(self):
        error = comprobar_coherencia(self.model_dump())
        if error:
            raise ValueError(error)  # FastAPI lo devuelve como error 422
        return self


@app.post("/grabacion/iniciar")
async def iniciar_grabacion(etiqueta: EtiquetaSesion):
    try:
        meta = grabador.iniciar(etiqueta.model_dump())
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    print(f"Grabación iniciada: {meta['id']}")
    return meta


@app.post("/grabacion/detener")
async def detener_grabacion():
    try:
        resumen = grabador.detener()
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    print(f"Grabación terminada: {resumen['id']} ({resumen['paquetes']} paquetes)")
    return resumen


@app.get("/grabacion")
async def estado_grabacion():
    return grabador.estado()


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
