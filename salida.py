"""Qué se envía a la app de VR en cada momento (Sem 5).

Hay tres fuentes posibles para cada mensaje person_position:

  real      la última detección de la IA, si es reciente (ia.EstadoIA.vigente)
  simulada  las posiciones falsas de siempre (para que Johnny pueda probar su app sin IA)
  vacia     presence = false, sin posición (la IA se cortó y no queremos mostrar a nadie)

Mientras la IA esté mandando datos se usa siempre "real". Cuando la IA no manda (nunca llegó o
se cortó), se usa lo que diga `sin_ia`: "simulada" (por defecto, no rompe lo que ya funciona) o
"vacia". Se cambia en caliente con POST /salida/sin_ia?modo=...

Lógica pura de Python (sin FastAPI) para poder probarla por separado.
"""

import time

from ia import EstadoIA
from mensajes import mensaje_persona, mensaje_posicion

MODOS_SIN_IA = ("simulada", "vacia")

# Coordenadas ficticias para las pruebas (dentro de la sala, en el sistema del equipo).
POSICIONES_SIMULADAS = [
    {"x": 1.4, "y": 2.2, "z": 0.0},
    {"x": 2.0, "y": 2.5, "z": 0.0},
    {"x": 2.5, "y": 3.0, "z": 0.0},
    {"x": 1.8, "y": 3.2, "z": 0.0},
]


class Salida:
    def __init__(self, estado_ia: EstadoIA, sin_ia: str = "simulada") -> None:
        self.estado_ia = estado_ia
        self.sin_ia = "simulada"
        self.cambiar_sin_ia(sin_ia)

    def cambiar_sin_ia(self, modo: str) -> None:
        if modo not in MODOS_SIN_IA:
            raise ValueError(f"modo no válido: {modo!r} (usa {' o '.join(MODOS_SIN_IA)})")
        self.sin_ia = modo

    def fuente_actual(self, ahora_ms: int | None = None) -> str:
        """"real", "simulada" o "vacia": de dónde saldría el próximo mensaje."""
        return "real" if self.estado_ia.vigente(ahora_ms) else self.sin_ia

    def proveedor_para_cliente(self):
        """Función sin argumentos que da el siguiente mensaje para UN cliente (cada uno lleva su contador)."""
        contador = 0

        def siguiente(ahora_ms: int | None = None) -> dict:
            nonlocal contador
            ahora_ms = int(time.time() * 1000) if ahora_ms is None else ahora_ms
            fuente = self.fuente_actual(ahora_ms)
            if fuente == "real":
                u = self.estado_ia.ultimo(ahora_ms)
                return mensaje_persona(ahora_ms, u["presence"], u["prob"], u["zone"], u["position"], u["confidence"])
            if fuente == "simulada":
                posicion = POSICIONES_SIMULADAS[contador % len(POSICIONES_SIMULADAS)]
                contador += 1
                return mensaje_posicion(ahora_ms, posicion)
            return mensaje_persona(ahora_ms, False, 0.0, None, None, None)

        return siguiente

    def estado(self) -> dict:
        return {"fuente_actual": self.fuente_actual(), "sin_ia": self.sin_ia,
                "ia_recibidas": self.estado_ia.recibidas, "vigencia_s": self.estado_ia.vigencia_s}
