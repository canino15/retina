# -*- coding: utf-8 -*-
"""
Harness de retesteo local del Discovery Agent.

Toma una conversacion real guardada (Upstash o archivo JSON), crea un CLIENTE
SIMULADO con ella y entrevista al AGENTE ACTUAL (api/prompt.py + api/tracker.py)
para ver SI LLEGA A CIERRE y QUE BRIEF GENERA. Corre 100% local: no toca
produccion, Redis de escritura ni Telegram.

Uso:
  python -m eval.replay --list
  python -m eval.replay --chat 123456789
  python -m eval.replay --file export/hist_123.json --max-turns 30 --out run.json
"""

import argparse
import copy
import json
import os
import sys

from anthropic import Anthropic

from api.prompt import BRIEF_TOOL, MENSAJE_BIENVENIDA, SYSTEM_PROMPT
from api.tracker import (
    bloque_dinamico,
    clasificar,
    compute_fase,
    es_confirmacion,
    pide_cierre,
)
from eval import upstash
from eval.sim_client import ClienteSimulado

# Modelo del agente bajo prueba: por defecto el MISMO que usa el bot en
# produccion (config via ANTHROPIC_MODEL). Ponlo igual al de Vercel para que
# el retesteo mida el comportamiento real.
MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")
# Modelo del cliente simulado (separado, mas barato por defecto).
SIM_MODEL = os.environ.get("SIM_MODEL", "claude-haiku-4-5-20251001")

ESTADO_INICIAL = {
    "areas_cubiertas": [],
    "pain_points_cuantificados": 0,
    "resumen_validado": False,
    "cierre_solicitado": False,
    "completado": False,
    "turnos": 0,
}


def agent_turn(client, history, state, user_text):
    """Un turno del agente bajo prueba, en memoria.

    ESPEJA api/index.py::run_agent (clasificar -> compute_fase -> redes de
    CIERRE -> gate de herramientas -> llamada -> loop de tool_use). Si cambias
    la orquestacion alla, refleja el cambio aqui para que el retesteo siga
    midiendo el comportamiento real. Devuelve (texto_final, brief_or_None)."""
    history.append({"role": "user", "content": user_text})

    observado = clasificar(client, history)
    if observado:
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

    if pide_cierre(user_text):
        state["cierre_solicitado"] = True

    fase = compute_fase(state)
    if fase == "CIERRE":
        state["turnos_cierre"] = state.get("turnos_cierre", 0) + 1
        if state["turnos_cierre"] >= 2 and (
            es_confirmacion(user_text) or pide_cierre(user_text)
        ):
            state["resumen_validado"] = True
        elif state["turnos_cierre"] >= 3:
            state["resumen_validado"] = True
        fase = compute_fase(state)
    else:
        state["turnos_cierre"] = 0

    tools = [BRIEF_TOOL] if fase == "BRIEF" else []
    tool_choice = (
        {"type": "tool", "name": "generar_discovery_brief"}
        if fase == "BRIEF"
        else None
    )

    messages = list(history)
    messages.append(
        {
            "role": "user",
            "content": (
                "<system-reminder>" + bloque_dinamico(state, fase) + "</system-reminder>"
            ),
        }
    )
    max_tokens = 8000 if fase == "BRIEF" else 1500

    kwargs = {
        "model": MODEL,
        "max_tokens": max_tokens,
        "system": SYSTEM_PROMPT,
        "tools": tools,
        "messages": messages,
    }
    if tool_choice:
        kwargs["tool_choice"] = tool_choice
    response = client.messages.create(**kwargs)

    brief = None
    while response.stop_reason == "tool_use":
        messages.append(
            {"role": "assistant", "content": [b.model_dump() for b in response.content]}
        )
        tool_results = []
        for block in response.content:
            if block.type == "tool_use" and block.name == "generar_discovery_brief":
                brief = block.input
                state["completado"] = True
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": "Brief guardado correctamente.",
                    }
                )
        messages.append({"role": "user", "content": tool_results})
        response = client.messages.create(
            model=MODEL,
            max_tokens=1500,
            system=SYSTEM_PROMPT,
            tools=tools,
            messages=messages,
        )

    final_text = (
        "".join(b.text for b in response.content if b.type == "text").strip()
        or "Listo, seguimos."
    )
    history.append({"role": "assistant", "content": final_text})
    return final_text, brief


def run_replay(transcript, max_turns=30, verbose=True):
    client = Anthropic()
    sim = ClienteSimulado(client, transcript, SIM_MODEL)

    history = [{"role": "assistant", "content": MENSAJE_BIENVENIDA}]
    state = copy.deepcopy(ESTADO_INICIAL)
    brief = None
    fases_vistas = set()

    if verbose:
        print(f"AGENTE: {MENSAJE_BIENVENIDA}\n")

    for _ in range(max_turns):
        user_text = sim.responder(history)
        if verbose:
            print(f"CLIENTE(sim): {user_text}")
        reply, b = agent_turn(client, history, state, user_text)
        if b:
            brief = b
        fase = compute_fase(state)
        fases_vistas.add(fase)
        if verbose:
            print(f"AGENTE [{fase} | t{state['turnos']}]: {reply}\n")
        if state.get("completado"):
            break

    llego_a_cierre = bool(
        fases_vistas & {"CIERRE", "BRIEF", "COMPLETADO"}
    )
    return {
        "modelo_agente": MODEL,
        "modelo_cliente_sim": SIM_MODEL,
        "llego_a_cierre": llego_a_cierre,
        "genero_brief": brief is not None,
        "fase_final": compute_fase(state),
        "turnos": state.get("turnos", 0),
        "areas_cubiertas": state.get("areas_cubiertas", []),
        "brief": brief,
        "transcript_nuevo": history,
    }


def main():
    ap = argparse.ArgumentParser(description="Retesteo local del Discovery Agent.")
    ap.add_argument("--list", action="store_true", help="Lista conversaciones en Upstash.")
    ap.add_argument("--chat", help="chat_id a usar como cliente simulado (desde Upstash).")
    ap.add_argument("--file", help="Ruta a un historial JSON exportado.")
    ap.add_argument("--max-turns", type=int, default=30, help="Tope de turnos (default 30).")
    ap.add_argument("--out", help="Guarda el resultado completo en este archivo JSON.")
    ap.add_argument("--quiet", action="store_true", help="No imprime la conversacion turno a turno.")
    args = ap.parse_args()

    if args.list:
        chats = upstash.listar_chats()
        if not chats:
            print("No hay conversaciones guardadas.")
            return
        print(f"{len(chats)} conversaciones:")
        for cid in chats:
            hist = upstash.get_historial(cid)
            primer = next((m["content"] for m in hist if m["role"] == "user"), "")
            print(f"  {cid}\t({len(hist)} msgs)\t{primer[:70]}")
        return

    if args.file:
        with open(args.file, encoding="utf-8") as f:
            transcript = json.load(f)
    elif args.chat:
        transcript = upstash.get_historial(args.chat)
        if not transcript:
            print(f"No hay historial para el chat {args.chat}.")
            sys.exit(1)
    else:
        print("Indica --chat <id> o --file <ruta>, o usa --list para ver las opciones.")
        sys.exit(1)

    result = run_replay(transcript, max_turns=args.max_turns, verbose=not args.quiet)

    print("\n===== RESULTADO =====")
    print(
        f"Llego a cierre: {result['llego_a_cierre']}  |  "
        f"Genero brief: {result['genero_brief']}  |  "
        f"Fase final: {result['fase_final']}  |  "
        f"Turnos: {result['turnos']}"
    )
    if result["brief"]:
        print("\n----- BRIEF GENERADO -----")
        print(json.dumps(result["brief"], ensure_ascii=False, indent=2))
    else:
        print("\n(No se genero brief dentro del tope de turnos.)")

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"\nResultado completo guardado en {args.out}")


if __name__ == "__main__":
    main()
