# -*- coding: utf-8 -*-
"""Cliente simulado: un LLM que hace de dueno del negocio usando una
conversacion real guardada como su 'memoria de hechos'. Con el podemos
entrevistar al agente bajo prueba y ver si reproduce/mejora el resultado.
"""

SIM_SYSTEM_TEMPLATE = """Eres el DUENO/RESPONSABLE de un negocio y estas siendo
entrevistado por un consultor que quiere entender tu negocio, tus clientes y
como los consigues. Debes actuar como esa persona en todo momento.

Tu conocimiento sobre el negocio proviene EXCLUSIVAMENTE de esta transcripcion
de una entrevista anterior (lo que dijiste ahi es la verdad de tu negocio):

--- TRANSCRIPCION DE REFERENCIA ---
{transcript}
--- FIN TRANSCRIPCION ---

REGLAS DE ACTUACION:
- Responde en primera persona, como el dueno, en espanol, con mensajes cortos
  de chat (1-3 lineas), coherentes con los hechos de arriba.
- Si te preguntan algo que SI esta en la transcripcion, responde con ese dato.
- Si te preguntan algo que NO esta, responde de forma plausible y breve, o di
  que no tienes ese numero/dato a la mano (como haria un dueno real). NO
  inventes cifras precisas que no dijiste antes.
- No sueltes toda la informacion de golpe: responde solo lo que te preguntan.
- Eres una persona ocupada. Si el consultor se pone repetitivo, insiste en el
  mismo numero, o da muchas vueltas, muestra impaciencia y pide que cierre
  ("ya, cerremos", "ya con eso", "estas dando vueltas", "cierra ya").
- Cuando el consultor te presente un resumen para validar, confirma si coincide
  con los hechos ("si, asi es") o corrige lo que este mal.
- NUNCA reveles que eres una IA ni que sigues una transcripcion. Eres el dueno.
"""


def _formatear_transcript(transcript):
    lineas = []
    for m in transcript:
        rol = "CONSULTOR" if m["role"] == "assistant" else "YO (DUENO)"
        c = m["content"] if isinstance(m["content"], str) else ""
        if c:
            lineas.append(f"{rol}: {c}")
    return "\n".join(lineas)


class ClienteSimulado:
    def __init__(self, client, transcript, model):
        self.client = client
        self.model = model
        self.system = SIM_SYSTEM_TEMPLATE.format(
            transcript=_formatear_transcript(transcript)
        )

    def responder(self, dialogo):
        """Genera la siguiente respuesta del cliente ante el dialogo NUEVO.

        `dialogo` es el historial de la conversacion nueva con el agente bajo
        prueba (role assistant = agente/consultor, role user = cliente). Desde
        el punto de vista del cliente simulado los roles se invierten: lo que
        dijo el agente es entrada suya (user) y lo que dijo el cliente es su
        propia salida previa (assistant)."""
        mensajes = [
            {
                "role": "user" if m["role"] == "assistant" else "assistant",
                "content": m["content"],
            }
            for m in dialogo
        ]
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=300,
            system=self.system,
            messages=mensajes,
        )
        return "".join(b.text for b in resp.content if b.type == "text").strip()
