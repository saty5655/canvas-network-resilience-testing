
import asyncio
import json
import random
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

app = FastAPI(title="Q1 Canvas Automation Testbed")

BASE_DIR = Path(__file__).resolve().parent


# Fibonacci delay generator
def fibonacci_delay():
    a, b = 1, 1

    while True:
        delay_ms = min(a * 1000, 8000)

        yield delay_ms

        a, b = b, a + b


# 1. Serve the main HTML page
@app.get("/")
async def home():
    return FileResponse(BASE_DIR / "index.html")


# 2. Serve CSS
@app.get("/style.css")
async def stylesheet():
    return FileResponse(BASE_DIR / "style.css")


# 3. Serve JavaScript
@app.get("/canvas.js")
async def javascript():
    return FileResponse(BASE_DIR / "canvas.js")


# 4. WebSocket connection

@app.websocket("/ws")
async def canvas_stream(websocket: WebSocket):
    await websocket.accept()

    message_sequence = 0
    target_sequence = 0
    delay_generator = fibonacci_delay()

    try:
        while True:
            target_sequence += 1

            x = random.randint(100, 650)
            y = random.randint(100, 300)

            # Send loading state
            message_sequence += 1

            loading_state = {
                "status": "loading",
                "x": x,
                "y": y,
                "balance": 1000,
                "sequence": message_sequence,
                "target_id": target_sequence
            }

            await websocket.send_text(json.dumps(loading_state))

            # Fibonacci delay
            delay_ms = next(delay_generator)

            print(
                f"Target: {target_sequence} | "
                f"Fibonacci delay: {delay_ms} ms"
            )

            await asyncio.sleep(delay_ms / 1000)

            # Send active state with a NEW sequence number
            message_sequence += 1

            active_state = {
                "status": "active",
                "x": x,
                "y": y,
                "balance": 1000,
                "sequence": message_sequence,
                "target_id": target_sequence
            }

            await websocket.send_text(json.dumps(active_state))

            await asyncio.sleep(2)

    except WebSocketDisconnect:
        print("Browser disconnected from WebSocket")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
