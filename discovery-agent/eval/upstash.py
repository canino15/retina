# -*- coding: utf-8 -*-
"""Lectura (solo lectura) de las conversaciones guardadas en Upstash Redis
via su API REST. Reusa las MISMAS claves que escribe el bot en produccion:
  hist:{chat_id}   -> historial de la conversacion
  brief:{chat_id}  -> brief generado (si existe)
"""

import json
import os

import httpx

REDIS_URL = os.environ.get("UPSTASH_REDIS_REST_URL", "").rstrip("/")
REDIS_TOKEN = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "")


def _cmd(*args):
    if not REDIS_URL or not REDIS_TOKEN:
        raise RuntimeError(
            "Faltan UPSTASH_REDIS_REST_URL y/o UPSTASH_REDIS_REST_TOKEN en el "
            "entorno. Exportalas antes de correr (ver eval/README.md)."
        )
    r = httpx.post(
        REDIS_URL,
        headers={"Authorization": f"Bearer {REDIS_TOKEN}"},
        json=list(args),
        timeout=15,
    )
    r.raise_for_status()
    return r.json().get("result")


def listar_chats():
    """chat_ids que tienen historial guardado (recorre las claves hist:*)."""
    chats, cursor = [], "0"
    while True:
        cursor, keys = _cmd("SCAN", cursor, "MATCH", "hist:*", "COUNT", "100")
        chats.extend(k.split("hist:", 1)[1] for k in keys)
        if str(cursor) == "0":
            break
    return sorted(set(chats))


def get_historial(chat_id):
    """Historial de una conversacion como lista de {role, content}."""
    raw = _cmd("GET", f"hist:{chat_id}")
    return json.loads(raw) if raw else []


def get_brief(chat_id):
    """Brief guardado para ese chat, o None si no hay."""
    raw = _cmd("GET", f"brief:{chat_id}")
    return json.loads(raw) if raw else None
