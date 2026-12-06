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
| `mapa.py` | Mapa base: dónde está cada nodo y cómo pasar lo que ve cada uno al mapa común |
| `mensajes.py` | Mensajes del WebSocket `/ws` (posición y calibración) y cómo se atiende a la app |
| `config/nodos.csv` | Posición y orientación de cada nodo (columnas: `node_id`, `x_m`, `y_m`, `mira_grados`) |
| `simular_nodo.py` | Simula un nodo ESP32 mandando paquetes (con pérdidas opcionales) |
| `reproducir_s061.py` | Reproduce el CSV simulado de Gabriel hacia el servidor |
| `probar_mapa.py` | Compara el mapa con la posición real de los datos simulados de Gabriel |
| `probar_cliente.py` | Cliente de prueba del WebSocket (con `--calibrar` pide la calibración) |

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
| `GET /mapa` | Depuración | Posición y orientación de cada nodo en el mapa común |
| `GET /mapa/convertir` | Depuración | Convierte un punto visto por un nodo (`node_id`, `x_mm`, `y_mm`) al mapa común |
| `POST /grabacion/iniciar` | Jason | Empieza una sesión con su etiqueta |
| `POST /grabacion/detener` | Jason | Termina la sesión y devuelve un resumen |
| `GET /grabacion` | Jason | Dice si se está grabando |
| `WS /ws` | App de VR | Posición y presencia (por ahora simuladas) y calibración de los nodos (ver abajo) |

## Mensajes del WebSocket `/ws`

Todos los mensajes llevan un campo `type` para saber qué son. La lógica está en `mensajes.py`.

| `type` | Dirección | Qué es |
| --- | --- | --- |
| `person_position` | servidor → app | Posición y presencia de la persona, una vez por segundo (simulada por ahora) |
| `calibration_request` | app → servidor | La app pide las posiciones de los nodos |
| `calibration_nodes` | servidor → app | Respuesta con las posiciones de los 5 nodos, en el sistema de ejes del equipo |

La app pide la calibración enviando `{"type": "calibration_request"}` (texto o binario) y el servidor
responde con:

```json
{"type": "calibration_nodes", "nodes": [
  {"id": 1, "x": 0.0, "y": 0.0, "z": 0.0}, {"id": 2, "x": 3.53, "y": 0.0, "z": 0.0},
  {"id": 3, "x": 4.62, "y": 3.35, "z": 0.0}, {"id": 4, "x": 1.76, "y": 5.43, "z": 0.0},
  {"id": 5, "x": -1.09, "y": 3.35, "z": 0.0}]}
```

Las coordenadas están en metros, en el sistema de ejes del equipo: origen en el piso bajo el nodo 1,
X hacia el nodo 2 e Y hacia adentro de la sala. La altura `z` es 0 en todos los nodos.

Un mensaje que el servidor no entiende (JSON roto o `type` desconocido) se ignora y avisa en la
terminal, sin cerrar la conexión. Para probarlo sin Godot: `python probar_cliente.py --calibrar`.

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

## Mapa base de los nodos

Cada nodo ve a la persona en su propio sistema de coordenadas. El mapa guarda dónde está cada nodo
(`config/nodos.csv`) y convierte lo que ve cada uno a un sistema común.

- **Mapa común:** origen en el centro del cuarto, X e Y horizontales, en metros. La altura Z queda
  fija en el suelo (`z = 0`), porque con los nodos en un solo plano no se puede estimar bien.
- **Cada nodo:** `y` hacia donde mira, `x` a su derecha, en milímetros.
- **`mira_grados`:** se mide desde el eje X positivo en sentido antihorario (90 = hacia +Y, 270 = hacia -Y).

Para cambiar o añadir un nodo, edita `config/nodos.csv` y reinicia el servidor. Si el archivo tiene
un error (columna que falta, valor que no es número, `node_id` repetido), el servidor no arranca y
dice cuál es el problema.

Con los datos simulados de Gabriel (`s061.csv`), el error medio es de unos 0,09 m promediando los
nodos que detectan, y de 0,13 m por nodo. Menos del 1% de las lecturas se alejan más de 0,5 m, y usar la
mediana en vez del promedio reduce los instantes malos (de 24 a 8 de 1.189): conviene tenerlo
en cuenta en la Sem 5. Son datos simulados, con el sensor real el error será mayor.

## Probar sin hardware

```
python simular_nodo.py --perdida 0.2
python reproducir_s061.py --csv RUTA\s061.csv --velocidad 20
python probar_mapa.py --sensores RUTA\s061.csv --verdad RUTA\s061_verdad.csv
```

Reemplaza `RUTA` por la carpeta donde tengas los archivos de Gabriel (o ponlos junto a `main.py`).
