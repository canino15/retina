# -*- coding: utf-8 -*-
"""
Discovery Agent - Telegram bot en Vercel (serverless).

Arquitectura: agente ReAct para la conversacion + maquina de estados en
codigo (tracker.py) que controla fases y habilita la herramienta de brief
solo cuando las condiciones se cumplen verificablemente.
"""

import json
import os

import httpx
from anthropic import Anthropic
from fastapi import FastAPI, Header, Request

from api.prompt import BRIEF_TOOL, MENSAJE_BIENVENIDA, SYSTEM_PROMPT
from api.tracker import bloque_dinamico, clasificar, compute_fase

app = FastAPI()

TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_SECRET = os.environ.get("TELEGRAM_SECRET", "")
ADMIN_CHAT_ID = os.environ.get("ADMIN_CHAT_ID", "")
REDIS_URL = os.environ["UPSTASH_REDIS_REST_URL"].rstrip("/")
REDIS_TOKEN = os.environ["UPSTASH_REDIS_REST_TOKEN"]
MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")
MAX_HISTORY = 60

anthropic_client = Anthropic()
TG_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"

ESTADO_INICIAL = {
    "areas_cubiertas": [],
    "pain_points_cuantificados": 0,
    "resumen_validado": False,
    "completado": False,
    "turnos": 0,
}


# ---------- Redis (Upstash REST) ----------

async def redis_cmd(*args):
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(
            REDIS_URL,
            headers={"Authorization": f"Bearer {REDIS_TOKEN}"},
            json=list(args),
        )
        r.raise_for_status()
        return r.json().get("result")


async def get_history(chat_id):
    raw = await redis_cmd("GET", f"hist:{chat_id}")
    return json.loads(raw) if raw else []


async def save_history(chat_id, history):
    await redis_cmd("SET", f"hist:{chat_id}", json.dumps(history[-MAX_HISTORY:]))


async def get_state(chat_id):
    raw = await redis_cmd("GET", f"state:{chat_id}")
    return json.loads(raw) if raw else dict(ESTADO_INICIAL)


async def save_state(chat_id, state):
    await redis_cmd("SET", f"state:{chat_id}", json.dumps(state))


async def already_processed(update_id):
    res = await redis_cmd("SET", f"upd:{update_id}", "1", "NX", "EX", "86400")
    return res is None


# ---------- Telegram ----------

async def send_message(chat_id, text):
    chunks = [text[i : i + 4000] for i in range(0, len(text), 4000)] or [""]
    async with httpx.AsyncClient(timeout=15) as client:
        for chunk in chunks:
            await client.post(
                f"{TG_API}/sendMessage",
                json={"chat_id": chat_id, "text": chunk},
            )


async def send_typing(chat_id):
    async with httpx.AsyncClient(timeout=10) as client:
        await client.post(
            f"{TG_API}/sendChatAction",
            json={"chat_id": chat_id, "action": "typing"},
        )


# ---------- Agente ----------

def call_claude(messages, system, tools):
    return anthropic_client.messages.create(
        model=MODEL,
        max_tokens=1500,
        system=system,
        tools=tools,
        messages=messages,
    )


async def run_agent(chat_id, user_text):
    history = await get_history(chat_id)
    state = await get_state(chat_id)
    history.append({"role": "user", "content": user_text})

    # 1. CLASIFICAR: estado absoluto observado por el auditor barato
    observado = clasificar(anthropic_client, history)
    if observado:
        state.update(observado)
    state["turnos"] = state.get("turnos", 0) + 1

    # 2. DECIDIR FASE: determinista, en codigo
    fase = compute_fase(state)

    # 3. GATE DE HERRAMIENTAS: el brief solo existe para el modelo en fase BRIEF
    tools = [BRIEF_TOOL] if fase == "BRIEF" else []
    system = SYSTEM_PROMPT + bloque_dinamico(state, fase)

    # 4. LLAMADA PRINCIPAL
    messages = list(history)
    response = call_claude(messages, system, tools)

    while response.stop_reason == "tool_use":
        assistant_blocks = [b.model_dump() for b in response.content]
        messages.append({"role": "assistant", "content": assistant_blocks})

        tool_results = []
        for block in response.content:
            if block.type == "tool_use" and block.name == "generar_discovery_brief":
                brief = block.input
                brief["_meta"] = {
                    "turnos": state["turnos"],
                    "areas_cubiertas": state["areas_cubiertas"],
                }
                await redis_cmd(
                    "SET", f"brief:{chat_id}", json.dumps(brief, ensure_ascii=False)
                )
                await redis_cmd("SADD", "briefs:index", str(chat_id))
                state["completado"] = True
                if ADMIN_CHAT_ID:
                    resumen = json.dumps(brief, ensure_ascii=False, indent=2)
                    await send_message(
                        ADMIN_CHAT_ID,
                        f"Nuevo discovery brief (chat {chat_id}):\n\n{resumen[:3800]}",
                    )
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": "Brief guardado correctamente.",
                    }
                )
        messages.append({"role": "user", "content": tool_results})
        response = call_claude(messages, system, tools)

    final_text = "".join(b.text for b in response.content if b.type == "text").strip()
    if not final_text:
        final_text = "Listo, seguimos."

    history.append({"role": "assistant", "content": final_text})
    await save_history(chat_id, history)
    await save_state(chat_id, state)
    return final_text


# ---------- Webhook ----------

@app.post("/webhook")
async def webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str = Header(default=""),
):
    if TELEGRAM_SECRET and x_telegram_bot_api_secret_token != TELEGRAM_SECRET:
        return {"ok": True}

    update = await request.json()

    if await already_processed(update.get("update_id", 0)):
        return {"ok": True}

    msg = update.get("message") or {}
    chat_id = (msg.get("chat") or {}).get("id")
    text = (msg.get("text") or "").strip()
    if not chat_id or not text:
        return {"ok": True}

    try:
        if text == "/start":
            await redis_cmd("DEL", f"hist:{chat_id}")
            await redis_cmd("DEL", f"state:{chat_id}")
            await save_history(
                chat_id, [{"role": "assistant", "content": MENSAJE_BIENVENIDA}]
            )
            await send_message(chat_id, MENSAJE_BIENVENIDA)
        elif text == "/reset":
            await redis_cmd("DEL", f"hist:{chat_id}")
            await redis_cmd("DEL", f"state:{chat_id}")
            await redis_cmd("DEL", f"brief:{chat_id}")
            await send_message(chat_id, "Listo, empezamos de cero. Escribe /start.")
        elif text == "/brief":
            raw = await redis_cmd("GET", f"brief:{chat_id}")
            if raw:
                await send_message(chat_id, raw[:3800])
            else:
                await send_message(chat_id, "Aun no hay brief generado en esta sesion.")
        elif text == "/estado":
            state = await get_state(chat_id)
            fase = compute_fase(state)
            await send_message(
                chat_id,
                f"Fase: {fase}\n"
                f"Areas cubiertas: {state.get('areas_cubiertas', [])}\n"
                f"Pain points cuantificados: {state.get('pain_points_cuantificados', 0)}\n"
                f"Resumen validado: {state.get('resumen_validado', False)}\n"
                f"Turnos: {state.get('turnos', 0)}",
            )
        elif text == "/id":
            await send_message(chat_id, f"Tu chat_id es: {chat_id}")
        else:
            await send_typing(chat_id)
            reply = await run_agent(chat_id, text)
            await send_message(chat_id, reply)
    except Exception as e:  # noqa: BLE001
        await send_message(
            chat_id, "Ups, tuve un problema tecnico. Intenta de nuevo en un momento."
        )
        print(f"ERROR chat {chat_id}: {e}")

    return {"ok": True}


@app.get("/")
async def health():
    return {"status": "ok", "service": "discovery-agent"}
