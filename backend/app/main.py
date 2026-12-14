from dotenv import load_dotenv

load_dotenv()

import anthropic
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app import db
from app.agent import run_agent

app = FastAPI(title="Agent Task Runner")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_claude():
    return anthropic.AsyncAnthropic()  # 读取环境变量 ANTHROPIC_API_KEY


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/tasks")
def tasks():
    return db.list_tasks()


@app.websocket("/ws")
async def ws_task(ws: WebSocket):
    await ws.accept()
    try:
        data = await ws.receive_json()  # {"prompt": "..."}
        prompt = (data.get("prompt") or "").strip()
        if not prompt:
            await ws.send_json({"type": "error", "message": "prompt 不能为空"})
            return
        steps: list[dict] = []

        async def emit(event: dict):
            steps.append(event)
            await ws.send_json(event)

        try:
            out = await run_agent(prompt, get_claude(), emit)
            status = "done"
            await ws.send_json({"type": "done", **out})
        except Exception as exc:
            out = {"result": str(exc), "input_tokens": 0, "output_tokens": 0}
            status = "failed"
            await ws.send_json({"type": "error", "message": str(exc)})
        db.save_task({"prompt": prompt, "status": status, "steps": steps, **out})
    except WebSocketDisconnect:
        pass  # 用户关掉页面：本练习不做断线补齐
    finally:
        try:
            await ws.close()
        except RuntimeError:
            pass
