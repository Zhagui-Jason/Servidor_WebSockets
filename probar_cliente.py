
import asyncio
import websockets

async def probar():

    async with websockets.connect(
        "ws://127.0.0.1:8000/ws"
    ) as websocket:

        print("Conectado al servidor")

        for i in range(10):

            mensaje = await websocket.recv()

            print("Dato recibido:", mensaje)

asyncio.run(probar())
