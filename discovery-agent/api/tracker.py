# -*- coding: utf-8 -*-
"""
Coverage tracker como maquina de estados ligera.

El CODIGO (no el modelo conversacional) decide:
  - en que fase esta la entrevista
  - si la herramienta generar_discovery_brief esta disponible
  - que instrucciones dinamicas se inyectan al system prompt

Fases:
  ENTREVISTA -> faltan areas o pain points cuantificados. Sin tool.
  CIERRE     -> condiciones cumplidas, falta validar resumen. Sin tool.
  BRIEF      -> resumen validado por el cliente. Tool habilitada.
  COMPLETADO -> brief generado. Sin tool, solo despedida.

Un clasificador barato (Haiku) observa la conversacion y reporta estado
absoluto (areas cubiertas, pains cuantificados, resumen validado). El
estado absoluto evita drift acumulativo de conteos incrementales.
"""

import json
import re
import unicodedata

AREAS = {
    1: "OPERACION_GENERAL",
    2: "FLUJO_DE_INFORMACION",
    3: "FRICCIONES_Y_PERDIDAS",
    4: "HERRAMIENTAS_Y_WORKAROUNDS",
    5: "TAREAS_REPETITIVAS_Y_COSTO",
    6: "ECONOMIA_DEL_DOLOR",
    7: "CONTEXTO_TECNOLOGICO",
}

# Areas obligatorias para pasar a CIERRE
AREAS_OBLIGATORIAS = {3, 6}
MIN_AREAS = 5
MIN_PAIN_POINTS = 2

CLASSIFIER_MODEL = "claude-haiku-4-5-20251001"

CLASSIFIER_SYSTEM = """Eres un auditor de entrevistas de discovery de negocio.
Analiza la transcripcion y responde SOLO con JSON valido, sin markdown.

Areas posibles:
1 OPERACION_GENERAL: que hace el negocio, procesos clave, quien hace que, volumen de operacion
2 FLUJO_DE_INFORMACION: como entra un pedido/cliente/tarea, por que manos y sistemas pasa, donde se traba
3 FRICCIONES_Y_PERDIDAS: errores concretos, retrabajos, demoras, cosas que se caen u olvidan
4 HERRAMIENTAS_Y_WORKAROUNDS: que usan hoy (Excel, WhatsApp, papel, software), soluciones caseras
5 TAREAS_REPETITIVAS_Y_COSTO: que se hace a mano repetidamente, quien, horas por semana
6 ECONOMIA_DEL_DOLOR: costo estimado de las fricciones en plata o tiempo (horas x personas, ventas dilatadas)
7 CONTEXTO_TECNOLOGICO: sistemas que ya usan, quien los administra, intentos previos de digitalizar

Criterios ESTRICTOS:
- Un area cuenta como cubierta solo si el CLIENTE dio datos concretos
  (numeros, hechos, ejemplos reales), no si solo se pregunto.
- Un pain point cuenta como cuantificado solo si tiene: descripcion del
  problema + frecuencia (veces por dia/semana/mes) + alguna nocion de costo
  (ventas perdidas, horas, dinero).
- resumen_validado es true solo si el entrevistador ya presento un resumen
  de lo entendido Y el cliente lo confirmo explicitamente (o lo corrigio y
  acepto la correccion).
- OJO con la forma de confirmar: los clientes confirman de muchas maneras.
  Cuentan como confirmacion valida frases como "si", "correcto", "asi es",
  "todo bien", "exacto", Y TAMBIEN respuestas que empiezan con "No" cuando
  ese "No" significa "no hay nada que corregir", por ejemplo:
  "No, asi esta bien", "no, todo correcto", "no, asi es la situacion real".
  resumen_validado es false SOLO si el cliente pidio un cambio que aun no
  fue incorporado, o si el resumen nunca se presento.

Formato de respuesta:
{"areas_cubiertas": [1, 3], "pain_points_cuantificados": 1, "resumen_validado": false}
"""


CONFIRMACIONES = re.compile(
    r"\b(correcto|perfecto|exacto|asi es|asi esta bien|asi esta perfecto|"
    r"todo bien|todo correcto|de acuerdo|esta bien asi|confirmo|dale|listo)\b"
    r"|^(si|sip|claro)[\s!.]*$"
)


def es_confirmacion(texto):
    """Detecta en codigo confirmaciones cortas del resumen de cierre, sin
    depender del clasificador. Respuestas largas suelen traer correcciones."""
    t = unicodedata.normalize("NFKD", texto.strip().lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    if len(t) > 80:
        return False
    return bool(CONFIRMACIONES.search(t))


def compute_fase(state):
    """Decide la fase actual a partir del estado. Determinista, en codigo."""
    if state.get("completado"):
        return "COMPLETADO"
    # Rescate de admin (/forzarbrief_admin): brief con lo que haya.
    if state.get("forzar_brief"):
        return "BRIEF"
    areas = set(state.get("areas_cubiertas", []))
    areas_ok = len(areas) >= MIN_AREAS and AREAS_OBLIGATORIAS.issubset(areas)
    pains_ok = state.get("pain_points_cuantificados", 0) >= MIN_PAIN_POINTS
    if not (areas_ok and pains_ok):
        return "ENTREVISTA"
    if not state.get("resumen_validado"):
        return "CIERRE"
    return "BRIEF"


def bloque_dinamico(state, fase):
    """Instrucciones inyectadas al system prompt segun fase y estado."""
    cubiertas = sorted(set(state.get("areas_cubiertas", [])))
    pendientes = sorted(set(AREAS) - set(cubiertas))
    nombres = lambda ids: ", ".join(f"{i}-{AREAS[i]}" for i in ids) or "ninguna"

    base = (
        f"\n\n# ESTADO ACTUAL DE LA ENTREVISTA (gestionado por el sistema)\n"
        f"Areas cubiertas: {nombres(cubiertas)}\n"
        f"Areas pendientes: {nombres(pendientes)}\n"
        f"Pain points cuantificados: {state.get('pain_points_cuantificados', 0)} "
        f"(minimo requerido: {MIN_PAIN_POINTS})\n"
    )
    if fase == "ENTREVISTA":
        return base + (
            "Fase: ENTREVISTA. La herramienta de brief NO esta disponible aun. "
            "Continua la conversacion priorizando las areas pendientes, "
            "especialmente FRICCIONES_Y_PERDIDAS y ECONOMIA_DEL_DOLOR si faltan. "
            "Recuerda cuantificar cada pain point (frecuencia + costo). "
            "PROHIBIDO: despedirte, decir que vas a generar el diagnostico o "
            "dar la entrevista por terminada. El SISTEMA (no tu impresion) "
            "decide cuando esta completa; la fuente de verdad son las areas "
            "pendientes listadas arriba, aunque creas que ya las cubriste."
        )
    if fase == "CIERRE":
        return base + (
            "Fase: CIERRE. Ya tienes cobertura suficiente. En tu proximo "
            "mensaje presenta el resumen de validacion: lo que entendiste, "
            "con cifras, y pregunta si es correcto o hay que corregir algo. "
            "La herramienta de brief NO esta disponible hasta que el cliente "
            "valide. PROHIBIDO despedirte o decir que generaras el diagnostico: "
            "tu unico trabajo en esta fase es validar el resumen."
        )
    if fase == "BRIEF":
        return base + (
            "Fase: BRIEF. El cliente ya valido tu resumen. Llama AHORA a la "
            "herramienta generar_discovery_brief con toda la informacion "
            "recopilada, incorporando cualquier correccion del cliente."
        )
    return base + (
        "Fase: COMPLETADO. El brief ya fue generado. Agradece, dile al "
        "cliente que el equipo le compartira el diagnostico pronto, y "
        "responde amablemente cualquier pregunta final sin reabrir la entrevista."
    )


def transcript_para_clasificador(history, max_msgs=50):
    """Convierte el historial en texto plano para el clasificador."""
    lineas = []
    for m in history[-max_msgs:]:
        rol = "ENTREVISTADOR" if m["role"] == "assistant" else "CLIENTE"
        contenido = m["content"] if isinstance(m["content"], str) else ""
        if contenido:
            lineas.append(f"{rol}: {contenido}")
    return "\n".join(lineas)


def clasificar(anthropic_client, history):
    """Llama al clasificador y devuelve el estado absoluto observado."""
    transcript = transcript_para_clasificador(history)
    resp = anthropic_client.messages.create(
        model=CLASSIFIER_MODEL,
        max_tokens=200,
        system=CLASSIFIER_SYSTEM,
        messages=[{"role": "user", "content": transcript}],
    )
    texto = "".join(b.text for b in resp.content if b.type == "text")
    texto = texto.replace("```json", "").replace("```", "").strip()
    try:
        data = json.loads(texto)
        return {
            "areas_cubiertas": [
                a for a in data.get("areas_cubiertas", []) if a in AREAS
            ],
            "pain_points_cuantificados": int(
                data.get("pain_points_cuantificados", 0)
            ),
            "resumen_validado": bool(data.get("resumen_validado", False)),
        }
    except (json.JSONDecodeError, ValueError, TypeError):
        return None  # si el clasificador falla, conservamos el estado previo
