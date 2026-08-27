# -*- coding: utf-8 -*-
"""
Coverage tracker como maquina de estados ligera.

El CODIGO (no el modelo conversacional) decide:
  - en que fase esta la entrevista
  - si la herramienta generar_brief_prospeccion esta disponible
  - que instrucciones dinamicas se inyectan al system prompt

Fases:
  ENTREVISTA -> falta cobertura minima. Sin tool.
  CIERRE     -> condiciones cumplidas (o el cliente pidio cerrar), falta
                validar el resumen. Sin tool.
  BRIEF      -> resumen validado por el cliente. Tool habilitada.
  COMPLETADO -> brief generado. Sin tool, solo despedida.

Esta etapa es un discovery GENERAL de adquisicion: el objetivo es levantar el
contexto del negocio (industria, oferta, clientes actuales) y detectar donde
tiene sentido buscar clientes nuevos, NO disenar la estrategia completa. Por
eso los umbrales son bajos y el cliente puede pedir cerrar en cualquier
momento; una etapa posterior entra al detalle.

Un clasificador barato (Haiku) observa la conversacion y reporta estado
absoluto (areas cubiertas, casos de clientes concretos, resumen validado). El
estado absoluto evita drift acumulativo de conteos incrementales.
"""

import json
import re
import unicodedata

AREAS = {
    1: "NEGOCIO_Y_OFERTA",
    2: "CLIENTES_Y_PATRON",
    3: "CANALES_Y_VENTA",
    4: "DONDE_BUSCAR",
}

# Cobertura minima para pasar a CIERRE por la via normal.
AREAS_OBLIGATORIAS = {2}  # sin clientes reales no hay perfil ideal que derivar
MIN_AREAS = 2
# Casos concretos de clientes (quien es + como llego / por que compro). Con
# menos de 2 no hay patron del que derivar el perfil ideal.
MIN_CASOS_CLIENTE = 2

CLASSIFIER_MODEL = "claude-haiku-4-5-20251001"

CLASSIFIER_SYSTEM = """Eres un auditor de entrevistas de discovery comercial
(etapa GENERAL, orientada a adquisicion de clientes). Analiza la transcripcion
y responde SOLO con JSON valido, sin markdown.

Areas posibles:
1 NEGOCIO_Y_OFERTA: que hace el negocio, que industria es, que producto o servicio vende, ticket aproximado, a quien le vende hoy, zona o alcance
2 CLIENTES_Y_PATRON: casos concretos de clientes actuales (quienes son, como llegaron, por que compraron) y que tienen en comun
3 CANALES_Y_VENTA: como consigue clientes hoy, que canales ha intentado y con que resultado real de ventas, como es el proceso de venta y quien decide
4 DONDE_BUSCAR: quedo claro que perfil de cliente conviene buscar y por donde tendria sentido llegarle

Criterios:
- Un area cuenta como cubierta solo si el CLIENTE dio datos concretos
  (hechos, ejemplos reales), no si solo se pregunto.
- Un caso de cliente cuenta si el cliente describio un cliente REAL y
  concreto: quien es y como llego o por que compro. "Mis clientes son de
  todo tipo" NO cuenta; "la clinica X me llego referida por Y" SI cuenta.
  Cuenta cuantos casos DISTINTOS describio.
- resumen_validado es true solo si el entrevistador ya presento un resumen de
  lo entendido Y el cliente lo confirmo explicitamente (o lo corrigio y acepto
  la correccion).
- OJO con la forma de confirmar: los clientes confirman de muchas maneras.
  Cuentan como confirmacion valida frases como "si", "correcto", "asi es",
  "todo bien", "exacto", Y TAMBIEN respuestas que empiezan con "No" cuando ese
  "No" significa "no hay nada que corregir", por ejemplo: "No, asi esta bien",
  "no, todo correcto". resumen_validado es false SOLO si el cliente pidio un
  cambio que aun no fue incorporado, o si el resumen nunca se presento.

Formato de respuesta:
{"areas_cubiertas": [1, 2], "casos_cliente": 1, "resumen_validado": false}
"""


CONFIRMACIONES = re.compile(
    r"\b(correcto|perfecto|exacto|asi es|asi esta bien|asi esta perfecto|"
    r"todo bien|todo correcto|de acuerdo|esta bien asi|confirmo|dale|listo)\b"
    r"|^(si|sip|claro)[\s!.]*$"
)

# Senales de que el cliente quiere cerrar la entrevista YA. En un discovery
# general el cliente manda el ritmo: si pide cerrar, no lo retenemos.
CIERRE_INTENT = re.compile(
    r"\b(cierra|cerremos|cerrar|cierro|termina|terminemos|terminar|"
    r"ya esta bien|ya esta|ya con eso|ya llevamos|dando vueltas|"
    r"no mas preguntas|suficiente|ya casi|ya fue)\b"
    r"|^\s*ya\s*[\s!.?]*$"
)


def _normaliza(texto):
    t = unicodedata.normalize("NFKD", texto.strip().lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def es_confirmacion(texto):
    """Detecta en codigo confirmaciones cortas del resumen de cierre, sin
    depender del clasificador. Respuestas largas suelen traer correcciones."""
    t = _normaliza(texto)
    if len(t) > 80:
        return False
    return bool(CONFIRMACIONES.search(t))


def pide_cierre(texto):
    """Detecta que el cliente quiere terminar la entrevista. Deliberadamente
    permisivo: en esta etapa preferimos cerrar de mas que retener de mas, y de
    todos modos siempre se presenta un resumen antes de generar el brief."""
    t = _normaliza(texto)
    if len(t) > 120:
        return False
    return bool(CIERRE_INTENT.search(t))


def compute_fase(state):
    """Decide la fase actual a partir del estado. Determinista, en codigo."""
    if state.get("completado"):
        return "COMPLETADO"
    # Rescate de admin (/forzarbrief_admin): brief con lo que haya.
    if state.get("forzar_brief"):
        return "BRIEF"
    areas = set(state.get("areas_cubiertas", []))
    areas_ok = len(areas) >= MIN_AREAS and AREAS_OBLIGATORIAS.issubset(areas)
    casos_ok = state.get("casos_cliente", 0) >= MIN_CASOS_CLIENTE

    # EL CLIENTE MANDA: si pidio cerrar y hay un piso minimo de contexto
    # (algo de clientes reales capturado), respetamos y saltamos a validar/cerrar.
    piso_minimo = (2 in areas) or state.get("casos_cliente", 0) >= 1
    if state.get("cierre_solicitado") and piso_minimo:
        return "BRIEF" if state.get("resumen_validado") else "CIERRE"

    if not (areas_ok and casos_ok):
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
        f"Casos concretos de clientes: {state.get('casos_cliente', 0)} "
        f"(minimo requerido: {MIN_CASOS_CLIENTE})\n"
    )
    if state.get("cierre_solicitado"):
        base += "SENAL: el cliente quiere cerrar. Respetala, no lo retengas.\n"

    if fase == "ENTREVISTA":
        return base + (
            "Fase: ENTREVISTA. La herramienta de brief aun no esta disponible. "
            "Sigue la conversacion de forma AMPLIA cubriendo las areas "
            "pendientes, sobre todo CLIENTES_Y_PATRON (casos reales de "
            "clientes: quien es, como llego, por que compro) y la hipotesis de "
            "DONDE_BUSCAR. Con una nocion gruesa de magnitud basta: NO "
            "taladres cifras exactas ni repitas preguntas ya respondidas. Aun "
            "no te despidas ni digas que generaras el diagnostico; todavia "
            "falta la cobertura minima que ves arriba."
        )
    if fase == "CIERRE":
        return base + (
            "Fase: CIERRE. Ya tienes lo suficiente. En tu proximo mensaje "
            "presenta UN resumen breve (negocio y oferta en una linea, patron "
            "de sus mejores clientes, como le llegan hoy y donde ves mas "
            "sentido buscar) y pregunta si es correcto o hay que corregir "
            "algo. Presentalo UNA sola vez; no sigas preguntando ni pidas mas "
            "datos. La herramienta se habilita cuando el cliente valide."
        )
    if fase == "BRIEF":
        return base + (
            "Fase: BRIEF. El cliente ya valido su resumen (o pidio cerrar). "
            "Llama AHORA a la herramienta generar_brief_prospeccion con lo "
            "mejor que tengas, incorporando cualquier correccion del cliente. "
            "Lo que no alcanzaste a cubrir registralo en areas_no_cubiertas."
        )
    return base + (
        "Fase: COMPLETADO. El brief ya fue generado. Agradece, dile al cliente "
        "que el equipo le compartira pronto donde ve las mejores oportunidades "
        "de conseguir clientes, y responde amablemente cualquier pregunta "
        "final sin reabrir la entrevista."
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
            "casos_cliente": int(data.get("casos_cliente", 0)),
            "resumen_validado": bool(data.get("resumen_validado", False)),
        }
    except (json.JSONDecodeError, ValueError, TypeError):
        return None  # si el clasificador falla, conservamos el estado previo
