
from fastapi import Body, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal
import time

from grabador import Grabador, comprobar_coherencia
from ia import EstadoIA, validar_deteccion
from mapa import Z_SUELO_M, cargar_mapa
from mensajes import atender_cliente
from nodos import RegistroNodos
from salida import MODOS_SIN_IA, Salida

app = FastAPI()

# Estado de los nodos ESP32 (paquetes recibidos por HTTP)
registro = RegistroNodos()

# Mapa base: dónde está cada nodo (config/nodos.csv). Si el archivo tiene errores,
# el servidor no arranca y dice cuál es el problema.
mapa = cargar_mapa()

# Grabador de sesiones etiquetadas (guarda en la carpeta grabaciones/)
grabador = Grabador()

# Última detección de la IA (formato 2) y decisión de qué se envía a la app de VR
estado_ia = EstadoIA(mapa)
salida = Salida(estado_ia)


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
    sensor_ok: bool = True  # opcional: el nodo avisa si su sensor dejó de responder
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


# ---------- Mapa base de los nodos ----------

@app.get("/mapa")
async def ver_mapa():
    return {
        "unidades": "metros",
        "origen": "en el piso, bajo el nodo 1 (X hacia el nodo 2, Y hacia adentro de la sala)",
        "z_fija_m": Z_SUELO_M,
        "convencion_nodo": "cada nodo ve x a su derecha e y hacia adelante (en mm); "
                           "mira_grados se mide desde +X en sentido antihorario",
        "nodos": mapa.listar(),
    }


@app.get("/mapa/convertir")
async def convertir_al_mapa(node_id: int, x_mm: float, y_mm: float):
    """Pasa un punto visto por un nodo (en mm) al mapa común (en m). Sirve para probar desde /docs."""
    if node_id not in mapa:
        raise HTTPException(status_code=404, detail=f"el nodo {node_id} no está en el mapa")
    x, y = mapa.a_mapa_comun(node_id, x_mm, y_mm)
    return {"node_id": node_id, "x_m": round(x, 3), "y_m": round(y, 3), "z_m": Z_SUELO_M}


# ---------- Grabador de sesiones etiquetadas ----------

class PosicionReal(BaseModel):
    """Dónde estaba la persona de verdad, en el mapa común (sistema de ejes del equipo)."""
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


# ---------- Formato 2: IA -> Pi (HTTP POST) ----------

@app.post("/ia")
async def recibir_ia(datos: dict = Body(...)):
    """Recibe la detección de la IA (formato 2), calcula la posición y la guarda para la app de VR.

    Se valida a mano (ia.validar_deteccion): si el JSON está mal formado responde 422 con la lista de errores.
    """
    errores = validar_deteccion(datos)
    if errores:
        raise HTTPException(status_code=422, detail=errores)
    return {"ok": True, **estado_ia.registrar(datos, excluir=registro.caidos())}


@app.get("/ia/ultimo")
async def ultima_deteccion_ia():
    """Última detección procesada, con su antigüedad. Sirve para depurar."""
    return estado_ia.ultimo() or {"mensaje": "todavía no ha llegado ninguna detección de la IA"}


# ---------- Qué recibe la app de VR ----------

@app.get("/salida")
async def ver_salida():
    """De dónde saldría ahora el mensaje para la app: real (IA), simulada o vacia."""
    return salida.estado()


@app.post("/salida/sin_ia")
async def cambiar_salida_sin_ia(modo: str):
    """Qué enviar cuando la IA no manda datos: simulada (posiciones falsas) o vacia (sin presencia)."""
    if modo not in MODOS_SIN_IA:
        raise HTTPException(status_code=422, detail=f"modo no válido: usa {' o '.join(MODOS_SIN_IA)}")
    salida.cambiar_sin_ia(modo)
    return salida.estado()


# ---------- Formato 3: Pi -> VR (WebSocket) ----------

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Envía a la app la posición (real si la IA manda datos, si no simulada o vacía) y responde a la calibración.

    Los mensajes y la lógica están en mensajes.py.
    """
    await websocket.accept()
    print("Cliente conectado")
    try:
        await atender_cliente(websocket, salida.proveedor_para_cliente(), mapa)
    except WebSocketDisconnect:
        pass
    print("Cliente desconectado")
