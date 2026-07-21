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
from api.tracker import (
    bloque_dinamico,
    clasificar,
    compute_fase,
    es_confirmacion,
    pide_cierre,
)

app = FastAPI()

TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_SECRET = os.environ.get("TELEGRAM_SECRET", "")
ADMIN_CHAT_ID = os.environ.get("ADMIN_CHAT_ID", "")
REDIS_URL = os.environ["UPSTASH_REDIS_REST_URL"].rstrip("/")
REDIS_TOKEN = os.environ["UPSTASH_REDIS_REST_TOKEN"]
MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")
# Techo de seguridad, no limite operativo: una entrevista normal (~25 turnos)
# son ~50 mensajes. Con 60 se recortaba evidencia temprana y el clasificador
# (que relee el historial) hacia RETROCEDER el estado de cobertura.
MAX_HISTORY = 200

anthropic_client = Anthropic()
TG_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"

ESTADO_INICIAL = {
    "areas_cubiertas": [],
    "pain_points_cuantificados": 0,
    "resumen_validado": False,
    "cierre_solicitado": False,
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

def call_claude(messages, system, tools, tool_choice=None, max_tokens=1500):
    kwargs = {
        "model": MODEL,
        "max_tokens": max_tokens,
        "system": system,
        "tools": tools,
        "messages": messages,
    }
    if tool_choice:
        kwargs["tool_choice"] = tool_choice
    return anthropic_client.messages.create(**kwargs)


# System prompt congelado con cache_control: se escribe al cache una vez y
# cada turno posterior lo lee a ~10% del precio. El estado dinamico NO va
# aqui (invalidaria el prefijo cacheado en cada turno).
SYSTEM_CACHED = [
    {
        "type": "text",
        "text": SYSTEM_PROMPT,
        "cache_control": {"type": "ephemeral"},
    }
]


async def run_agent(chat_id, user_text):
    history = await get_history(chat_id)
    state = await get_state(chat_id)
    history.append({"role": "user", "content": user_text})

    # 1. CLASIFICAR: estado absoluto observado por el auditor barato.
    # RATCHET TOTAL: el clasificador relee el historial (que puede estar
    # recortado), asi que su observacion solo puede SUMAR progreso, nunca
    # restarlo. Sin esto, la cobertura retrocedia y el bot re-preguntaba
    # areas ya cubiertas en entrevistas largas.
    observado = clasificar(anthropic_client, history)
    if observado:
        print(f"chat={chat_id} clasificador={json.dumps(observado)}")
        state["areas_cubiertas"] = sorted(
            set(state.get("areas_cubiertas", [])) | set(observado["areas_cubiertas"])
        )
        state["pain_points_cuantificados"] = max(
            state.get("pain_points_cuantificados", 0),
            observado["pain_points_cuantificados"],
        )
        state["resumen_validado"] = (
            state.get("resumen_validado", False) or observado["resumen_validado"]
        )
    state["turnos"] = state.get("turnos", 0) + 1

    # EL CLIENTE MANDA: si en este turno pide cerrar, se marca de forma
    # permanente. compute_fase lo respeta saltando a validar/cerrar apenas
    # haya un piso minimo de contexto. Es un latch: una vez pedido, no se
    # revierte (el cliente no tiene que repetir "cierra ya" en cada turno).
    if pide_cierre(user_text):
        state["cierre_solicitado"] = True

    # 2. DECIDIR FASE: determinista, en codigo
    fase = compute_fase(state)

    # Redes de seguridad en CIERRE (el clasificador puede no detectar la
    # confirmacion): (a) confirmacion determinista por regex una vez que el
    # resumen ya se presento (2do turno en CIERRE en adelante); (b) si tras
    # 3 turnos nadie pidio correcciones, se fuerza la validacion para que
    # la entrevista nunca quede atascada.
    if fase == "CIERRE":
        state["turnos_cierre"] = state.get("turnos_cierre", 0) + 1
        # Una vez presentado el resumen (turno 2 en adelante), tanto una
        # confirmacion como un nuevo empujon de cierre ("ya", "cierra")
        # validan. A los 3 turnos se fuerza para no quedar atascado.
        if state["turnos_cierre"] >= 2 and (
            es_confirmacion(user_text) or pide_cierre(user_text)
        ):
            state["resumen_validado"] = True
        elif state["turnos_cierre"] >= 3:
            state["resumen_validado"] = True
        fase = compute_fase(state)
    else:
        state["turnos_cierre"] = 0

    # 3. GATE DE HERRAMIENTAS: el brief solo existe para el modelo en fase BRIEF.
    # En BRIEF se FUERZA la llamada (tool_choice): sin esto el modelo puede
    # narrar "voy a generar el brief" sin emitir el tool_use y quedarse atascado.
    tools = [BRIEF_TOOL] if fase == "BRIEF" else []
    tool_choice = (
        {"type": "tool", "name": "generar_discovery_brief"}
        if fase == "BRIEF"
        else None
    )

    # 4. LLAMADA PRINCIPAL
    # Breakpoint incremental: cache_control en el ultimo mensaje del historial
    # hace que cada turno reutilice todo el prefijo anterior desde cache.
    messages = list(history)
    messages[-1] = {
        "role": "user",
        "content": [
            {
                "type": "text",
                "text": user_text,
                "cache_control": {"type": "ephemeral"},
            }
        ],
    }
    # El estado dinamico viaja al final, fuera del system y fuera del
    # historial persistido: no invalida nada de lo cacheado.
    messages.append(
        {
            "role": "user",
            "content": (
                "<system-reminder>"
                + bloque_dinamico(state, fase)
                + "</system-reminder>"
            ),
        }
    )
    # El brief es un JSON grande (pain points con citas, mapa de solucion):
    # con 1500 tokens se trunca (stop_reason=max_tokens), el loop de tool_use
    # nunca entra y el turno termina vacio. En BRIEF se amplia el techo.
    max_tokens = 8000 if fase == "BRIEF" else 1500
    response = call_claude(messages, SYSTEM_CACHED, tools, tool_choice, max_tokens)
    print(
        f"chat={chat_id} fase={fase} turno={state['turnos']} "
        f"tools={[t['name'] for t in tools]} stop={response.stop_reason}"
    )
    if response.stop_reason == "max_tokens":
        print(f"WARN chat={chat_id} respuesta truncada por max_tokens en fase {fase}")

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
        # Sin tool_choice: tras guardar el brief el modelo debe despedirse con
        # texto; forzar la herramienta aqui causaria un loop infinito.
        response = call_claude(messages, SYSTEM_CACHED, tools)
        print(f"chat={chat_id} fase={fase} post-tool stop={response.stop_reason}")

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
                f"Turnos: {state.get('turnos', 0)}\n"
                f"Turnos en cierre: {state.get('turnos_cierre', 0)}",
            )
        elif text == "/id":
            await send_message(chat_id, f"Tu chat_id es: {chat_id}")
        elif text.startswith("/forzarbrief_admin"):
            # Rescate de admin: genera el brief de CUALQUIER chat con la
            # informacion disponible, en cualquier fase. Solo desde el admin.
            if not ADMIN_CHAT_ID or str(chat_id) != str(ADMIN_CHAT_ID):
                await send_message(chat_id, "Comando no disponible.")
            else:
                partes = text.split()
                if len(partes) != 2:
                    await send_message(chat_id, "Uso: /forzarbrief_admin <chat_id>")
                else:
                    target = partes[1]
                    t_state = await get_state(target)
                    if t_state.get("completado"):
                        await send_message(
                            chat_id, f"El chat {target} ya tiene brief generado."
                        )
                    elif not await redis_cmd("EXISTS", f"hist:{target}"):
                        await send_message(
                            chat_id, f"No hay historial para el chat {target}."
                        )
                    else:
                        t_state["forzar_brief"] = True
                        t_state["resumen_validado"] = True
                        await save_state(target, t_state)
                        await send_typing(chat_id)
                        reply = await run_agent(
                            target,
                            "[SISTEMA] Genera el brief AHORA con la informacion "
                            "disponible. Lo que falte registralo en "
                            "areas_no_cubiertas.",
                        )
                        await send_message(
                            chat_id,
                            f"Brief forzado para chat {target}. "
                            f"Respuesta del agente:\n\n{reply}",
                        )
        elif text == "/forzarbrief":
            # Rescate manual para entrevistas atascadas en CIERRE o BRIEF:
            # marca el resumen como validado y dispara el turno que genera
            # el brief (en BRIEF el tool_choice forzado hace el resto).
            state = await get_state(chat_id)
            if compute_fase(state) not in ("CIERRE", "BRIEF"):
                await send_message(
                    chat_id,
                    "Solo puedo forzar el brief en fase CIERRE o BRIEF. "
                    f"Fase actual: {compute_fase(state)}. Usa /estado para ver detalles.",
                )
            else:
                state["resumen_validado"] = True
                await save_state(chat_id, state)
                await send_typing(chat_id)
                reply = await run_agent(
                    chat_id, "Confirmo que el resumen es correcto."
                )
                await send_message(chat_id, reply)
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
