# Servidor de la tesis (Raspberry Pi)

Servidor en Python (FastAPI) que hace de intermediario entre los nodos ESP32, la IA y la app de VR.

```
Nodos ESP32 --(HTTP POST /ingest)--> ESTE SERVIDOR --(WebSocket /ws)--> App Godot (VR)
                                          ^
                                   IA de Gabriel (formato 2, Sem 5)
```

## Archivos

| Archivo | Para qué sirve |
| --- | --- |
| `main.py` | Rutas del servidor (HTTP y WebSocket) y validación de los datos con pydantic |
| `nodos.py` | Estado de cada nodo: paquetes recibidos, perdidos (por `seq`), duplicados y reinicios |
| `grabador.py` | Graba sesiones etiquetadas en disco para entrenar la IA |
| `simular_nodo.py` | Simula un nodo ESP32 mandando paquetes (con pérdidas opcionales) |
| `reproducir_s061.py` | Reproduce el CSV simulado de Gabriel hacia el servidor |
| `probar_cliente.py` | Cliente de prueba del WebSocket |

## Ejecutar

Con el entorno virtual activado (`.venv`):

```
uvicorn main:app --host 0.0.0.0 --port 8000
```

`0.0.0.0` permite que otros dispositivos (ESP32, celular, Quest) se conecten. En el navegador usa
`http://127.0.0.1:8000`. La página `/docs` permite probar todas las rutas sin escribir comandos.

## Rutas

| Ruta | Quién la usa | Qué hace |
| --- | --- | --- |
| `POST /ingest` | Nodos | Recibe un paquete del formato 1 y detecta paquetes perdidos |
| `GET /nodos` | Depuración | Estado de cada nodo |
| `POST /grabacion/iniciar` | Jason | Empieza una sesión con su etiqueta |
| `POST /grabacion/detener` | Jason | Termina la sesión y devuelve un resumen |
| `GET /grabacion` | Jason | Dice si se está grabando |
| `WS /ws` | App de VR | Posición y presencia (por ahora simuladas) |

## Etiqueta de una sesión

Se manda al iniciar una grabación. Con barrera `ninguna` no se indica material ni grosor, y sin
presencia no hay movimiento ni posición real (si no, el servidor responde 422).

| Campo | Obligatorio | Valores |
| --- | --- | --- |
| `presencia` | Sí | `true` o `false` |
| `barrera` | Sí | `ninguna`, `puerta`, `panel`, `escombro` |
| `material` | No | `madera`, `plastico`, `yeso`, `metal`, `concreto`, `otro` |
| `grosor_cm` | No | número |
| `movimiento` | No | `quieto`, `caminando` |
| `distancia_m` | No | número (persona a nodo) |
| `posicion_real` | No | `{"x_m": 1.2, "y_m": -0.5}` en el mapa común |
| `nota` | No | texto libre |

Cada sesión crea una carpeta en `grabaciones/` (no se sube a GitHub) con:
- `paquetes.jsonl`: un paquete por línea, con `recibido_ms` (hora de la Pi).
- `meta.json`: la etiqueta, inicio, fin y número de paquetes por nodo.

## Probar sin hardware

```
python simular_nodo.py --perdida 0.2
python reproducir_s061.py --csv RUTA\s061.csv --velocidad 20
```
