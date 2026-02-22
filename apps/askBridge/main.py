from fastapi import FastAPI, WebSocket

app = FastAPI()

@app.get("/")
async def root():
    return {"message": "Hello from AskBridge"}

@app.websocket("/chat")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    assistant = ChatAssistant()

    try:
        while True:
            data = await websocket.receive_text()
            async for response in assistant.handle_message(data):
                await websocket.send_text(response)
    except Exception as e:
        await websocket.close()

@app.post("/chat/stream")
async def stream_chat(message: dict):
    assistant = ChatAssistant()
    return StreamingResponse(
        assistant.handle_message(message["text"]),
        media_type="text/event-stream"
    )