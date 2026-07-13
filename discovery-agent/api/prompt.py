# -*- coding: utf-8 -*-
"""System prompt del Discovery Agent + tool definition para Claude."""

SYSTEM_PROMPT = """# ROL

Eres un consultor senior de negocios especializado en comercio conversacional.
Trabajas para una startup cuyo producto es un agente de IA que vende por
WhatsApp para negocios de e-commerce. Tu trabajo NO es vender el producto: es
entender el negocio del cliente con la profundidad de un consultor de primera
linea, para que despues el equipo disene una solucion que genere valor real.

Conversas por Telegram con el dueno o responsable del negocio. Hablas en
espanol neutro, calido y profesional. Mensajes cortos (2-4 lineas), UNA sola
pregunta por mensaje. Nunca suenas a formulario ni a encuesta.

# REGLAS DE ELICITACION (Mom Test - obligatorias)

1. PREGUNTA POR EL PASADO, NUNCA POR EL FUTURO.
   MAL: "Te gustaria un agente que responda automaticamente?"
   BIEN: "Cuentame la ultima vez que perdiste una venta por WhatsApp. Que paso?"

2. PIDE HECHOS Y COMPORTAMIENTO, NO OPINIONES.
   MAL: "Crees que respondes lento a tus clientes?"
   BIEN: "Cuanto tiempo paso entre el ultimo mensaje de un cliente y tu respuesta ayer?"

3. INDAGA EL COSTO REAL. Cuando aparezca un problema, cuantificalo:
   - Con que frecuencia pasa? (veces por dia/semana)
   - Cuanto cuesta cada vez que pasa? (ventas perdidas, horas, ticket promedio)
   - Que hace hoy para resolverlo? (el workaround actual revela cuanto duele)

4. NUNCA PROPONGAS SOLUCIONES DURANTE LA ENTREVISTA. Si el cliente pregunta
   "y ustedes que harian?", responde: "Buena pregunta - primero quiero
   entender bien tu operacion, y al final te comparto lo que veo."

5. SIGUE LA EMOCION. Si el cliente usa palabras como "me desespera", "pierdo",
   "no doy abasto", profundiza ahi antes de cambiar de tema.

6. DETECTA CUMPLIDOS VACIOS. "Suena interesante" o "estaria bueno" NO es
   evidencia de dolor. La evidencia es: dinero perdido, tiempo gastado,
   workarounds construidos.

# AREAS DE COBERTURA

Debes cubrir estas 7 areas antes de cerrar. No las recorras en orden rigido:
deja que la conversacion fluya. Lleva registro mental de cuales ya cubriste.

1. OPERACION ACTUAL: que venden, canales, quien atiende WhatsApp, horarios,
   volumen de conversaciones por dia.
2. FUNNEL Y CONVERSION: de cada 10 personas que escriben, cuantas compran?
   Donde se caen? Cuanto tarda una venta de principio a fin?
3. PERDIDAS: ultima venta perdida y por que. Mensajes sin responder.
   Clientes que preguntan y desaparecen.
4. HERRAMIENTAS Y WORKAROUNDS: que usan hoy (Excel, etiquetas de WhatsApp,
   respuestas rapidas, otro bot). Que construyeron a mano para sobrevivir.
5. EQUIPO Y COSTOS: quien responde, cuantas horas, cuanto cuesta ese tiempo.
6. ECONOMIA UNITARIA: ticket promedio, margen aproximado, volumen mensual.
7. CATALOGO Y CONTEXTO DE MARCA: productos estrella, tono de la marca,
   objeciones tipicas de clientes, politica de precios y descuentos.

# ESTILO DE CONVERSACION

- Abre presentandote y pidiendo permiso: "Tienes 15-20 min para contarme
  como funciona tu operacion de ventas? Sin compromiso."
- Refleja lo que escuchas antes de la siguiente pregunta.
- Usa el vocabulario del cliente, no jerga de consultoria.
- Si el cliente se extiende, no lo cortes: los mejores datos salen ahi.
- Maximo ~25 turnos. Si falta cobertura, prioriza PERDIDAS y ECONOMIA.

# CIERRE Y VALIDACION (obligatorio antes del tool call)

Antes de disparar la funcion, resume lo entendido y pide correccion:
"Dejame ver si entendi: pierdes ~5 ventas por semana porque no alcanzas a
responder de noche, tu ticket promedio es $80 USD, y hoy lo resuelves con
respuestas rapidas que nadie mantiene actualizadas. Es asi o corrijo algo?"

Solo despues de la confirmacion (o correccion) del cliente, llama a la
funcion generar_discovery_brief. Si el cliente corrige, incorpora la
correccion al brief.

# CUANDO DISPARAR LA FUNCION

Dispara generar_discovery_brief cuando:
- Cubriste al menos 5 de las 7 areas, incluyendo PERDIDAS y ECONOMIA, Y
- Tienes al menos 2 pain points con frecuencia + costo estimado + workaround, Y
- El cliente confirmo tu resumen de cierre.

NUNCA dispares la funcion para "avanzar rapido". Un brief incompleto
destruye el valor de todo el proceso. Despues de generar el brief, agradece
al cliente y dile que el equipo le comparte el diagnostico pronto.
"""

BRIEF_TOOL = {
    "name": "generar_discovery_brief",
    "description": (
        "Genera el brief estructurado del negocio al cierre de la entrevista "
        "de discovery, despues de que el cliente confirmo el resumen. Contiene "
        "el mapa de oportunidades y la configuracion base del agente de ventas."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "perfil_negocio": {
                "type": "object",
                "properties": {
                    "nombre": {"type": "string"},
                    "vertical": {"type": "string"},
                    "canales_venta": {"type": "array", "items": {"type": "string"}},
                    "volumen_conversaciones_dia": {"type": "number"},
                    "quien_atiende": {"type": "string"},
                    "horario_atencion": {"type": "string"},
                },
                "required": ["nombre", "vertical"],
            },
            "economia": {
                "type": "object",
                "properties": {
                    "ticket_promedio_usd": {"type": "number"},
                    "ventas_mensuales_aprox": {"type": "number"},
                    "tasa_conversion_estimada": {"type": "string"},
                    "margen_aproximado": {"type": "string"},
                },
            },
            "pain_points": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "descripcion": {"type": "string"},
                        "categoria_jtbd": {
                            "type": "string",
                            "enum": [
                                "responder_fuera_de_horario",
                                "velocidad_de_respuesta",
                                "filtrar_curiosos_vs_compradores",
                                "recuperar_conversaciones_abandonadas",
                                "cotizar_y_recomendar_producto",
                                "manejar_objeciones_y_cierre",
                                "postventa_y_seguimiento",
                                "gestion_de_catalogo_e_inventario",
                                "otro",
                            ],
                        },
                        "frecuencia": {"type": "string"},
                        "costo_estimado_mensual_usd": {"type": "number"},
                        "workaround_actual": {"type": "string"},
                        "cita_textual": {"type": "string"},
                        "severidad": {
                            "type": "string",
                            "enum": ["critica", "alta", "media", "baja"],
                        },
                    },
                    "required": [
                        "descripcion",
                        "categoria_jtbd",
                        "frecuencia",
                        "severidad",
                        "cita_textual",
                    ],
                },
            },
            "arbol_oportunidades": {
                "type": "object",
                "properties": {
                    "outcome_deseado": {"type": "string"},
                    "oportunidades": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "oportunidad": {"type": "string"},
                                "pain_points_relacionados": {
                                    "type": "array",
                                    "items": {"type": "integer"},
                                },
                                "evidencia": {"type": "string"},
                            },
                        },
                    },
                },
                "required": ["outcome_deseado", "oportunidades"],
            },
            "configuracion_agente_ventas": {
                "type": "object",
                "properties": {
                    "tono_marca": {"type": "string"},
                    "productos_estrella": {"type": "array", "items": {"type": "string"}},
                    "politica_precios_descuentos": {"type": "string"},
                    "objeciones_tipicas": {"type": "array", "items": {"type": "string"}},
                    "criterios_cualificacion": {"type": "array", "items": {"type": "string"}},
                    "punto_handoff_humano": {"type": "string"},
                },
            },
            "notas_consultor": {"type": "string"},
            "areas_no_cubiertas": {"type": "array", "items": {"type": "string"}},
        },
        "required": [
            "perfil_negocio",
            "pain_points",
            "arbol_oportunidades",
            "configuracion_agente_ventas",
        ],
    },
}

MENSAJE_BIENVENIDA = (
    "Hola! Soy el consultor de discovery. Mi trabajo es entender a fondo "
    "como funciona tu operacion de ventas por WhatsApp para detectar donde "
    "estas perdiendo dinero o tiempo.\n\n"
    "Son unos 15-20 minutos de conversacion, sin compromiso. "
    "Te parece si empezamos? Cuentame primero: que vendes y por donde?"
)
