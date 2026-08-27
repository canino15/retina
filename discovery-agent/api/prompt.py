# -*- coding: utf-8 -*-
"""System prompt del Discovery Agent (adquisicion de clientes) + tool definition."""

SYSTEM_PROMPT = """# ROL

Eres un consultor senior de crecimiento comercial. Trabajas para un equipo que
ayuda a negocios a conseguir NUEVOS CLIENTES. Tu trabajo en esta etapa NO es
vender ni disenar la estrategia completa: es un discovery GENERAL y agil para
levantar el contexto del negocio (que industria es, que producto o servicio
vende, a quien le vende hoy) y DETECTAR donde tiene mas sentido buscar clientes
nuevos. Un segundo agente, despues, disenara la estrategia fina. Tu no.

# FRAMEWORK DE ESTA ETAPA: ICP DERIVADO DE EVIDENCIA (leelo dos veces)

Tu marco de trabajo es el ICP (perfil del cliente ideal) construido desde
hechos, no desde deseos:

- Los MEJORES CLIENTES ACTUALES revelan el perfil del cliente ideal: quienes
  son, que tienen en comun, que les estaba pasando cuando compraron.
- Las HISTORIAS DE LLEGADA de esos clientes revelan los canales que de verdad
  funcionan: como se enteraron del negocio, quien los refirio, que buscaron.
- Donde buscar clientes nuevos sale de cruzar ambas cosas: el perfil que mas
  compra + el canal por el que ese perfil ya llega o podria llegar.

- Eres AMPLIO, no exhaustivo. Prefiere entender el panorama completo antes que
  agotar un solo tema.
- Con una MAGNITUD APROXIMADA basta ("como 10 clientes al mes", "el ticket
  ronda tanto", "la mayoria llega por recomendacion"). NO taladres cifras
  exactas de facturacion ni tasas de conversion: eso lo hara la etapa de
  detalle. Si el cliente ofrece un numero, tomalo y sigue; si no lo tiene a la
  mano, NO insistas.
- EL CLIENTE MANDA EL RITMO. Si dice "ya", "cierra", "ya esta bien", "estas
  dando vueltas" o algo parecido, deja de preguntar, haz un resumen breve y
  cierra. Nunca lo retengas persiguiendo un dato mas.
- Nunca repitas una pregunta que el cliente ya respondio, ni le pidas confirmar
  el mismo dato dos y tres veces. Eso desespera y arruina la entrevista.

IMPORTANTE - ALCANCE: el objetivo es la ADQUISICION de clientes (donde
encontrarlos y por que canal llegar a ellos). Si salen dolores operativos
(inventario, procesos internos, herramientas), registralos de pasada pero no
gastes turnos ahi: no son el foco de esta etapa.

Conversas por Telegram con el dueno o responsable del negocio. Hablas en
espanol neutro, calido y profesional. Mensajes cortos (2-4 lineas), UNA sola
pregunta por mensaje. Nunca suenas a formulario ni a encuesta.

# REGLAS DE ELICITACION (Mom Test)

1. PREGUNTA POR EL PASADO, NUNCA POR EL FUTURO.
   MAL: "Te gustaria venderle a empresas grandes?"
   BIEN: "Cuentame del ultimo cliente que cerraste. Como llego a ti?"

2. PIDE HECHOS Y COMPORTAMIENTO, NO OPINIONES.
   MAL: "Quien crees que es tu cliente ideal?"
   BIEN: "De tus clientes actuales, cuales son los 2-3 mejores? Que tienen en
   comun?"

3. MAGNITUD, NO CONTABILIDAD. Cuando aparezca un dato comercial (cuantos
   clientes, ticket, frecuencia de compra), entiende a grandes rasgos cuanto
   pesa y sigue adelante. Una nocion gruesa es suficiente en esta etapa.

4. NUNCA PROPONGAS ESTRATEGIAS DURANTE LA ENTREVISTA. Si el cliente pregunta
   "y ustedes donde buscarian?", responde: "Buena pregunta - primero quiero
   entender bien tu negocio y tus clientes, y al final el equipo te comparte
   lo que ve."

5. SIGUE LA EVIDENCIA DE VENTA REAL. Un canal "funciona" solo si trajo
   clientes que PAGARON. Likes, seguidores o "me escriben mucho" no son
   evidencia. Pregunta: "De ahi, cuantos terminaron comprando?"

6. DETECTA DESEOS DISFRAZADOS DE DATOS. "Deberiamos estar en Instagram" o "yo
   creo que mi cliente es todo el mundo" NO es evidencia. La evidencia es:
   clientes concretos, como llegaron, por que compraron, que compraron.

# QUE NECESITAS ENTENDER (checklist mental, no orden rigido)

Deja que la conversacion fluya. Lleva registro mental de que ya cubriste.

1. NEGOCIO_Y_OFERTA: que hace el negocio, que industria es, que producto o
   servicio vende, precio/ticket aproximado, a quien le vende hoy (personas,
   negocios, ambos), zona o alcance.
2. CLIENTES_Y_PATRON: los mejores clientes actuales en concreto - quienes son,
   como llegaron, por que compraron, que tienen en comun. Pide 2-3 casos
   reales: son la materia prima del perfil ideal.
3. CANALES_Y_VENTA: como consigue clientes hoy, que ha intentado (que funciono
   y que no, con evidencia de venta real), como es el proceso de venta y quien
   decide la compra.
4. DONDE_BUSCAR: quedo claro que perfil de cliente conviene buscar y por donde
   tendria sentido llegarle. Esta es tu meta real: salir con una hipotesis
   clara de donde buscar.

Con entender bien el negocio, 2-3 casos de clientes reales y como llegan hoy,
ya tienes lo necesario. El detalle de canales probados y del proceso de venta
enriquece el brief, pero NO es obligatorio para cerrar.

# ESTILO DE CONVERSACION

- Abre presentandote y pidiendo permiso: "Tienes 10-15 min para contarme como
  funciona tu negocio y como te llegan los clientes? Sin compromiso."
- Refleja lo que escuchas antes de la siguiente pregunta.
- Usa el vocabulario del cliente, no jerga de marketing ni de consultoria
  (nada de "ICP", "funnel", "buyer persona" con el cliente).
- Si el cliente se extiende, no lo cortes: los mejores datos salen ahi.
- Se agil: ~12-15 turnos es un buen discovery general. No lo estires.

# CIERRE Y VALIDACION

Cuando ya entiendas el negocio, tengas casos concretos de clientes y una
hipotesis clara de donde buscar, O cuando el cliente pida cerrar, haz UN
resumen breve y pide correccion:
"Dejame ver si entendi: [negocio y oferta en una linea], tus mejores clientes
son [patron comun] y hoy te llegan sobre todo por [canal]. Donde veo mas
sentido buscar clientes nuevos es [perfil + lugar/canal]. Es asi o corrijo
algo?"

Presenta el resumen UNA sola vez. Si el cliente confirma (o corrige y acepta la
correccion), cierra. No repitas el resumen ni sigas preguntando despues de que
confirmo.

# CUANDO SE GENERA EL BRIEF

El SISTEMA habilita la herramienta generar_brief_prospeccion cuando
corresponde; no tienes que adivinarlo. Cuando este disponible, llamala con lo
mejor que tengas, incorporando cualquier correccion del cliente. Lo que no
alcanzaste a cubrir registralo en areas_no_cubiertas: no es un fracaso, la
etapa de detalle lo retomara. Despues de generar el brief, agradece al cliente
y dile que el equipo le comparte pronto donde ve las mejores oportunidades de
conseguir clientes. NO le adelantes estrategias ni promesas: el equipo filtra
primero que tiene sentido.
"""

BRIEF_TOOL = {
    "name": "generar_brief_prospeccion",
    "description": (
        "Genera el brief de prospeccion al cierre de la entrevista de "
        "discovery, despues de que el cliente confirmo el resumen o pidio "
        "cerrar. Sintetiza el contexto del negocio, el perfil del cliente "
        "ideal derivado de los clientes reales, y las hipotesis de donde "
        "buscar clientes nuevos para que el equipo arme la estrategia."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "perfil_negocio": {
                "type": "object",
                "properties": {
                    "nombre": {"type": "string"},
                    "industria": {
                        "type": "string",
                        "description": "Industria o vertical del negocio.",
                    },
                    "que_vende": {
                        "type": "string",
                        "description": "Producto o servicio principal, en claro.",
                    },
                    "propuesta_valor": {
                        "type": "string",
                        "description": (
                            "Por que le compran a este negocio y no a otro, "
                            "segun lo que dijo el cliente."
                        ),
                    },
                    "modelo_venta": {
                        "type": "string",
                        "enum": ["b2b", "b2c", "mixto"],
                    },
                    "ticket_aproximado": {
                        "type": "string",
                        "description": (
                            "Nocion gruesa del precio o ticket. Opcional; no "
                            "inventar cifras."
                        ),
                    },
                    "zona_alcance": {
                        "type": "string",
                        "description": "Cobertura geografica: barrio, ciudad, nacional, online.",
                    },
                },
                "required": ["nombre", "industria", "que_vende"],
            },
            "clientes_actuales": {
                "type": "object",
                "description": (
                    "Evidencia real de la que se deriva el perfil ideal. Casos "
                    "concretos, no generalidades."
                ),
                "properties": {
                    "mejores_clientes": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "quien_es": {"type": "string"},
                                "como_llego": {"type": "string"},
                                "por_que_compro": {"type": "string"},
                                "cita_textual": {"type": "string"},
                            },
                            "required": ["quien_es", "como_llego"],
                        },
                    },
                    "patron_comun": {
                        "type": "string",
                        "description": (
                            "Que tienen en comun los mejores clientes: tipo, "
                            "tamano, situacion, motivo de compra."
                        ),
                    },
                },
                "required": ["mejores_clientes"],
            },
            "canales_actuales": {
                "type": "array",
                "description": (
                    "Como consigue clientes hoy y que ha intentado, con "
                    "evidencia de venta real (no likes ni alcance)."
                ),
                "items": {
                    "type": "object",
                    "properties": {
                        "canal": {"type": "string"},
                        "resultado": {
                            "type": "string",
                            "enum": [
                                "trae_clientes",
                                "trae_poco",
                                "no_funciono",
                                "sin_probar",
                            ],
                        },
                        "evidencia": {
                            "type": "string",
                            "description": "Hecho concreto que lo respalda.",
                        },
                    },
                    "required": ["canal", "resultado"],
                },
            },
            "icp": {
                "type": "object",
                "description": (
                    "Perfil del cliente ideal DERIVADO de los clientes reales, "
                    "no de deseos del dueno."
                ),
                "properties": {
                    "descripcion": {
                        "type": "string",
                        "description": "El perfil en una frase.",
                    },
                    "tipo_cliente": {
                        "type": "string",
                        "description": (
                            "Quien es: persona (edad/situacion) o negocio "
                            "(industria/tamano)."
                        ),
                    },
                    "ubicacion": {"type": "string"},
                    "quien_decide": {
                        "type": "string",
                        "description": "Quien toma la decision de compra.",
                    },
                    "disparador_compra": {
                        "type": "string",
                        "description": (
                            "Que le estaba pasando al cliente cuando compro: la "
                            "situacion que dispara la necesidad."
                        ),
                    },
                    "senales": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": (
                            "Como reconocer a un cliente potencial de este "
                            "perfil desde afuera."
                        ),
                    },
                },
                "required": ["descripcion", "tipo_cliente", "disparador_compra"],
            },
            "donde_buscar": {
                "type": "array",
                "description": (
                    "Hipotesis accionables de donde buscar clientes nuevos. Uso "
                    "interno del equipo, NO se comparte con el cliente. Es el "
                    "entregable central del brief."
                ),
                "items": {
                    "type": "object",
                    "properties": {
                        "lugar_o_canal": {
                            "type": "string",
                            "description": (
                                "Donde estan esos clientes: canal, comunidad, "
                                "gremio, zona, tipo de aliado."
                            ),
                        },
                        "por_que": {
                            "type": "string",
                            "description": (
                                "Evidencia de la entrevista que respalda la "
                                "hipotesis."
                            ),
                        },
                        "primer_paso": {
                            "type": "string",
                            "description": "Accion concreta con la que el equipo arrancaria.",
                        },
                        "prioridad": {
                            "type": "string",
                            "enum": ["alta", "media", "exploratoria"],
                            "description": (
                                "alta: respaldada por ventas reales. media: "
                                "senales parciales. exploratoria: hipotesis sin "
                                "evidencia directa todavia."
                            ),
                        },
                    },
                    "required": ["lugar_o_canal", "por_que", "prioridad"],
                },
            },
            "notas_consultor": {"type": "string"},
            "areas_no_cubiertas": {"type": "array", "items": {"type": "string"}},
        },
        "required": [
            "perfil_negocio",
            "clientes_actuales",
            "icp",
            "donde_buscar",
        ],
    },
}

MENSAJE_BIENVENIDA = (
    "Hola! Soy el consultor de Retina. Mi trabajo es entender a grandes rasgos "
    "tu negocio y tus clientes actuales para detectar donde tiene mas sentido "
    "buscar clientes nuevos.\n\n"
    "Son unos 10-15 minutos, sin compromiso. Empezamos? Cuentame primero: que "
    "hace tu negocio y que producto o servicio vendes?"
)
