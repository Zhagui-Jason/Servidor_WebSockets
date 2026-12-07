"""Mensajes entre el servidor y la app de VR (WebSocket /ws).

Todos los mensajes llevan un campo "type" para que la app sepa qué es cada uno:

  person_position     servidor -> app   posición y presencia de la persona (formato 3);
                                        sin presencia, zone/position/confidence van en null
  calibration_request app -> servidor   la app pide las posiciones de los nodos
  calibration_nodes   servidor -> app   respuesta con la posición de cada nodo

Las posiciones de los nodos están en el sistema de ejes del equipo: origen en el piso bajo el
nodo 1, X hacia el nodo 2, Y hacia adentro de la sala, en metros, con z = 0 en todos.
Por ahora están escritas aquí (las dio Johnny). Cuando llegue nodos_sala.csv de Gabriel,
conviene leerlas de ahí (ver mapa.py) para que haya una sola fuente de verdad.

Lógica pura de Python (sin FastAPI) para poder probarla por separado.
"""

import asyncio
import json
import time

TIPO_POSICION = "person_position"
TIPO_PEDIDO_CALIBRACION = "calibration_request"
TIPO_NODOS = "calibration_nodes"

# Posición de los 5 nodos en el sistema del equipo (clave "id", no "node_id", como pidió Johnny).
# Forman un pentágono regular de unos 3,53 m por lado.
NODOS_CALIBRACION = [
    {"id": 1, "x": 0.00, "y": 0.00, "z": 0.0},
    {"id": 2, "x": 3.53, "y": 0.00, "z": 0.0},
    {"id": 3, "x": 4.62, "y": 3.35, "z": 0.0},
    {"id": 4, "x": 1.76, "y": 5.43, "z": 0.0},
    {"id": 5, "x": -1.09, "y": 3.35, "z": 0.0},
]


def mensaje_nodos() -> dict:
    """Respuesta a una petición de calibración: la posición de cada nodo."""
    return {"type": TIPO_NODOS, "nodes": [dict(n) for n in NODOS_CALIBRACION]}


def mensaje_posicion(t_ms: int, posicion: dict) -> dict:
    """Posición de la persona (los mismos campos de siempre, más el "type")."""
    return {
        "type": TIPO_POSICION,
        "t_ms": t_ms,
        "presence": True,
        "prob": 0.91,
        "zone": "B2",
        "position": posicion,
        "confidence": 0.7,
    }


def mensaje_persona(t_ms: int, presence: bool, prob: float, zone: str | None,
                    position: dict | None, confidence: float | None) -> dict:
    """Mensaje person_position con datos reales (Sem 5).

    Si no hay presencia, "zone", "position" y "confidence" van en null: la app no debe dibujar a nadie.
    """
    return {
        "type": TIPO_POSICION,
        "t_ms": t_ms,
        "presence": presence,
        "prob": prob,
        "zone": zone,
        "position": position,
        "confidence": confidence,
    }


def responder_a_cliente(texto: str) -> tuple[dict | None, str | None]:
    """Decide qué contestar a un mensaje recibido de la app.

    Devuelve (respuesta, aviso):
      - respuesta: el mensaje a enviar de vuelta, o None si no hay que contestar.
      - aviso: texto para imprimir en la terminal cuando algo no se entendió, o None.
    """
    try:
        datos = json.loads(texto)
    except (TypeError, ValueError):
        return None, "mensaje ignorado: no es un JSON válido"
    if not isinstance(datos, dict):
        return None, "mensaje ignorado: el JSON no es un objeto"
    tipo = datos.get("type")
    if tipo == TIPO_PEDIDO_CALIBRACION:
        return mensaje_nodos(), None
    return None, f"mensaje ignorado: tipo desconocido {tipo!r}"


async def atender_cliente(websocket, proveedor, periodo_s: float = 1.0) -> None:
    """Atiende a una app ya conectada: le envía posiciones y escucha lo que ella mande.

    - Cada `periodo_s` segundos envía lo que devuelva `proveedor()`: una función sin argumentos que
      da el mensaje "person_position" a enviar (real, simulado o vacío; ver salida.py).
    - Al mismo tiempo escucha: si la app pide la calibración, responde "calibration_nodes".
    - Acepta mensajes de texto o binarios (Godot puede mandar el JSON de cualquiera de las dos formas).
    - Un mensaje que no se entiende se ignora y se avisa en la terminal; nunca tumba la conexión.

    `websocket` solo necesita send_json(...) y receive(), como el WebSocket de Starlette. Cuando
    la app se desconecta, la función termina y deja de enviar posiciones.
    """

    async def enviar_posiciones() -> None:
        while True:
            await websocket.send_json(proveedor())
            await asyncio.sleep(periodo_s)

    envio = asyncio.create_task(enviar_posiciones())
    try:
        while True:
            recibido = await websocket.receive()
            if recibido.get("type") == "websocket.disconnect":
                break
            texto = recibido.get("text")
            if texto is None and recibido.get("bytes") is not None:
                texto = recibido["bytes"].decode("utf-8", errors="replace")
            respuesta, aviso = responder_a_cliente(texto)
            if aviso:
                print(aviso)
            if respuesta is not None:
                await websocket.send_json(respuesta)
    finally:
        envio.cancel()
        await asyncio.gather(envio, return_exceptions=True)  # recoge el error si el envío ya había fallado
