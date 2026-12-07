"""Estado de los nodos ESP32 que mandan datos a la Pi (formato 1).

Lógica pura de Python (sin FastAPI) para poder probarla por separado.
"""

import time
from collections import deque
from dataclasses import dataclass, field

# Cuántos paquetes recientes se guardan por nodo en memoria.
# El grabador con etiquetas (Sem 3) guardará en disco; esto es solo para depurar.
MAX_RECIENTES = 200

# Un nodo que lleva más de estos segundos sin mandar nada se considera caído (Sem 5).
SEGUNDOS_CAIDO = 5.0


@dataclass
class EstadoNodo:
    node_id: int
    ultimo_seq: int = -1
    recibidos: int = 0
    perdidos: int = 0
    duplicados: int = 0
    reinicios: int = 0
    bateria_pct: int | None = None
    sensor: str | None = None
    ultimo_recibido_ms: int = 0
    sensor_ok: bool = True  # el nodo avisa si su sensor (LD2450) dejó de responder
    recientes: deque = field(default_factory=lambda: deque(maxlen=MAX_RECIENTES))

    def estado(self, ahora_ms: int | None = None, segundos: float = SEGUNDOS_CAIDO) -> str:
        """"activo", "caido" (dejó de mandar paquetes) o "sensor_fallando" (manda, pero sin sensor)."""
        ahora_ms = int(time.time() * 1000) if ahora_ms is None else ahora_ms
        if self.ultimo_recibido_ms and ahora_ms - self.ultimo_recibido_ms > segundos * 1000:
            return "caido"
        if not self.sensor_ok:
            return "sensor_fallando"
        return "activo"

    def resumen(self) -> dict:
        ahora = int(time.time() * 1000)
        return {
            "node_id": self.node_id,
            "ultimo_seq": self.ultimo_seq,
            "recibidos": self.recibidos,
            "perdidos": self.perdidos,
            "duplicados": self.duplicados,
            "reinicios": self.reinicios,
            "bateria_pct": self.bateria_pct,
            "sensor": self.sensor,
            "estado": self.estado(ahora),
            "hace_ms": ahora - self.ultimo_recibido_ms if self.ultimo_recibido_ms else None,
        }


class RegistroNodos:
    def __init__(self) -> None:
        self.nodos: dict[int, EstadoNodo] = {}

    def registrar(self, paquete: dict, ahora_ms: int | None = None) -> dict:
        """Registra un paquete del formato 1 y devuelve qué pasó con su seq.

        estado: "ok" | "con_perdida" | "duplicado" | "reinicio"
        """
        ahora = int(time.time() * 1000) if ahora_ms is None else ahora_ms
        nodo = self.nodos.setdefault(paquete["node_id"], EstadoNodo(paquete["node_id"]))
        seq = paquete["seq"]
        faltaron = 0

        if nodo.ultimo_seq == -1:
            estado = "ok"  # primer paquete que vemos de este nodo
        elif seq == nodo.ultimo_seq:
            nodo.duplicados += 1
            return {"estado": "duplicado", "perdidos": 0, "ultimo_seq": nodo.ultimo_seq}
        elif seq < nodo.ultimo_seq:
            # El nodo se reinició (el contador vuelve a 0) o el paquete llegó tarde.
            nodo.reinicios += 1
            estado = "reinicio"
        elif seq > nodo.ultimo_seq + 1:
            faltaron = seq - nodo.ultimo_seq - 1
            nodo.perdidos += faltaron
            estado = "con_perdida"
        else:
            estado = "ok"

        nodo.ultimo_seq = seq
        nodo.recibidos += 1
        nodo.bateria_pct = paquete.get("battery_pct")
        nodo.sensor = paquete.get("sensor")
        nodo.sensor_ok = paquete.get("sensor_ok", True)
        nodo.ultimo_recibido_ms = ahora
        # recibido_ms es la hora de la Pi: sirve si el reloj del nodo no está sincronizado.
        nodo.recientes.append({**paquete, "recibido_ms": ahora})
        return {"estado": estado, "perdidos": faltaron, "ultimo_seq": seq}

    def resumen(self) -> list[dict]:
        return [n.resumen() for _, n in sorted(self.nodos.items())]

    def caidos(self, ahora_ms: int | None = None, segundos: float = SEGUNDOS_CAIDO) -> list[int]:
        """Ids de los nodos que ya conocíamos pero que no sirven ahora: callados o con el sensor fallando.

        La fusión (fusion.py) los deja fuera para que un nodo muerto no tuerza la posición.
        Un nodo que nunca ha mandado nada no aparece aquí: simplemente no existe todavía.
        """
        return sorted(i for i, n in self.nodos.items() if n.estado(ahora_ms, segundos) != "activo")
