# Retesteo local del Discovery Agent

Herramienta **offline** para probar el agente actual contra conversaciones
reales ya guardadas, **sin tocar producción ni Telegram**. Un LLM hace de
**cliente simulado** usando una conversación real como su "memoria de hechos";
con él se entrevista al agente (`api/prompt.py` + `api/tracker.py`) para ver
**si llega a cierre y qué brief genera**.

```
conversación real (Upstash)  ──►  cliente simulado (LLM, sim_client.py)
                                         │  responde como el dueño
        agente actual  ◄── pregunta ─────┤
        (prompt+tracker)                 │
              └──── brief generado ──►  se imprime / se guarda
```

## Requisitos (una sola vez)

No necesitas otro ambiente ni un segundo bot. Solo tu máquina:

```powershell
cd discovery-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Variables de entorno (las mismas que ya usa el bot):

```powershell
$env:ANTHROPIC_API_KEY   = "sk-ant-..."
$env:ANTHROPIC_MODEL     = "<el mismo valor que en Vercel>"   # importante para fidelidad
$env:UPSTASH_REDIS_REST_URL   = "https://...upstash.io"
$env:UPSTASH_REDIS_REST_TOKEN = "..."
# opcional: modelo del cliente simulado (default: Haiku, barato)
# $env:SIM_MODEL = "claude-haiku-4-5-20251001"
```

> Los valores de Upstash y del modelo están en Vercel → tu proyecto →
> Settings → Environment Variables.

## Uso

**1. Ver qué conversaciones hay guardadas:**
```powershell
python -m eval.replay --list
```
Lista cada `chat_id`, cuántos mensajes tiene y un fragmento de la primera
respuesta del cliente, para que elijas cuál usar.

**2. Retestear el agente con una conversación (cliente simulado):**
```powershell
python -m eval.replay --chat 123456789
```
Imprime la conversación nueva turno a turno y, al final, si **llegó a cierre**,
si **generó brief**, la fase final, los turnos y el **brief completo**.

Guardar el resultado para comparar versiones:
```powershell
python -m eval.replay --chat 123456789 --out corridas/v2_chat123.json
```

**3. Exportar todas las conversaciones a JSON (respaldo / offline):**
```powershell
python -m eval.export            # crea ./export/hist_*.json y brief_*.json
python -m eval.replay --file export/hist_123456789.json   # retestea sin Redis
```

## Cómo iterar / A-B testing

1. Guardá una corrida base: `--out corridas/base.json`.
2. Cambiá `api/prompt.py` o `api/tracker.py`.
3. Volvé a correr el mismo `--chat` y compará: ¿llega a cierre en menos turnos?,
   ¿el brief captura mejor el ICP y dónde buscar?, ¿consigue casos concretos de
   clientes sin dar vueltas?

## Notas

- **`agent_turn` en `replay.py` espeja `api/index.py::run_agent`** (clasificador,
  fases, redes de cierre, gate de la herramienta). Si cambiás la orquestación en
  `index.py`, reflejá el cambio ahí para seguir midiendo el comportamiento real.
- El cliente simulado responde **solo con los hechos de la transcripción**; si el
  agente nuevo pregunta algo no cubierto, contesta plausible o dice que no tiene
  el dato, como haría un dueño real. No es la persona real, es una aproximación
  útil para regresión rápida.
- Costo aproximado por corrida: unos pocos centavos (agente + clasificador Haiku
  por turno + cliente simulado Haiku por turno).
