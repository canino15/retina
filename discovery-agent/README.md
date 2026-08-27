# Discovery Agent — Telegram + Vercel

Bot de Telegram que hace un **discovery general y ágil** a dueños de negocio
(metodología Mom Test) orientado a **adquisición de clientes**: levanta el
contexto del negocio (qué industria es, qué producto o servicio vende, a quién
le vende hoy) y detecta **dónde tiene sentido buscar clientes nuevos**. El
framework es el **ICP derivado de evidencia**: los mejores clientes actuales
revelan el perfil del cliente ideal, y sus historias de llegada revelan los
canales que de verdad funcionan. Genera un brief de prospección estructurado —
perfil del negocio, ICP, canales con evidencia e hipótesis de dónde buscar —
vía function calling de Claude.

Es la **primera pasada** (amplia, no exhaustiva). La estrategia fina de
canales la hará una etapa de detalle posterior; por eso aquí basta con una
noción gruesa de magnitud y **el cliente puede pedir cerrar en cualquier
momento**.

## Estructura

```
api/index.py    → webhook FastAPI (lógica del bot)
api/prompt.py   → system prompt + tool generar_brief_prospeccion
requirements.txt
vercel.json     → rewrites + maxDuration 60s
```

## Paso a paso

### 1. Crear el bot en Telegram (2 min)
1. Abre Telegram y busca **@BotFather**.
2. Envía `/newbot`, ponle nombre (ej. "Discovery Consultor") y username.
3. Guarda el **token** que te da (formato `123456:ABC-DEF...`).

### 2. Crear la base Redis en Upstash (3 min)
1. Crea cuenta gratis en https://upstash.com
2. Create Database → Redis → región cercana (us-east-1 va bien con Vercel).
3. En la pestaña REST API copia: **UPSTASH_REDIS_REST_URL** y **UPSTASH_REDIS_REST_TOKEN**.

### 3. API key de Anthropic
1. https://console.anthropic.com → API Keys → Create Key.

### 4. Subir el código a GitHub
```bash
cd discovery-agent
git init && git add . && git commit -m "discovery agent v0.1"
# crea un repo vacío en GitHub y luego:
git remote add origin https://github.com/TU_USUARIO/discovery-agent.git
git push -u origin main
```

### 5. Desplegar en Vercel
1. https://vercel.com → Add New → Project → importa el repo.
2. Framework preset: **Other** (lo detecta como Python automáticamente).
3. Antes de dar Deploy, agrega las **Environment Variables**:

| Variable | Valor |
|---|---|
| `TELEGRAM_BOT_TOKEN` | token de BotFather |
| `ANTHROPIC_API_KEY` | tu key de Anthropic |
| `UPSTASH_REDIS_REST_URL` | de Upstash |
| `UPSTASH_REDIS_REST_TOKEN` | de Upstash |
| `TELEGRAM_SECRET` | inventa una cadena aleatoria larga |
| `ADMIN_CHAT_ID` | (déjala vacía por ahora, paso 8) |

4. Deploy. Copia tu URL (ej. `https://discovery-agent-xxx.vercel.app`).

### 6. Registrar el webhook en Telegram
En tu terminal (reemplaza TOKEN, URL y SECRET):

```bash
curl "https://api.telegram.org/bot<TOKEN>/setWebhook" \
  -d "url=https://TU-APP.vercel.app/webhook" \
  -d "secret_token=<TELEGRAM_SECRET>"
```

Debe responder `{"ok":true,"result":true}`. Verifica con:
```bash
curl "https://api.telegram.org/bot<TOKEN>/getWebhookInfo"
```

### 7. Probar
1. Abre tu bot en Telegram y envía `/start`.
2. Simula ser un dueño de negocio (ej. un joyero que quiere más clientes):
   responde sus preguntas.
3. Comandos útiles: `/reset` (borrar sesión), `/brief` (ver el brief JSON),
   `/id` (tu chat_id).

### 8. Recibir los briefs en tu Telegram
1. Envíale `/id` a tu bot → te da tu chat_id.
2. En Vercel → Settings → Environment Variables → pon ese número en
   `ADMIN_CHAT_ID` → Redeploy.
3. Ahora cada brief generado te llega como mensaje directo.

## Cómo iterar

- **Ajustar el prompt**: edita `api/prompt.py`, commit + push → Vercel
  redespliega solo.
- **Ver logs**: Vercel → tu proyecto → Logs (ahí salen los errores del webhook).
- **Leer todos los briefs**: en Upstash → Data Browser → claves `brief:*`.
  El set `briefs:index` tiene los chat_ids con brief generado.
- **Cambiar modelo**: variable `ANTHROPIC_MODEL` (default `claude-sonnet-4-6`).

## Qué observar en las pruebas con gente real

1. ¿El agente pregunta por hechos pasados (clientes reales, cómo llegaron) o
   se le escapan hipotéticos ("¿a quién te gustaría venderle?")?
2. ¿Consigue 2-3 casos concretos de clientes sin taladrar cifras ni repetir
   preguntas ya respondidas?
3. ¿Distingue evidencia de venta real de deseos ("deberíamos estar en
   Instagram" no cuenta)?
4. ¿Respeta cuando la persona dice "ya, cierra" y cierra en vez de seguir?
5. ¿El resumen de cierre coincide con lo que la persona dijo?
6. ¿Sale con un **ICP claro** y al menos una hipótesis de **dónde buscar**?
7. ¿Cuántos turnos toma llegar al brief? (target: 12-15)
8. Guarda las transcripciones: son tu material de calibración del prompt.

## Limitaciones conscientes de este prototipo

- Serverless: si Claude tarda >60s se corta (no suele pasar con respuestas
  de 1500 tokens).
- Historial en Redis plano, sin coverage tracker explícito — el modelo lo
  lleva "mentalmente". Si en las pruebas ves que pierde el hilo en sesiones
  interrumpidas, ese es el primer upgrade.
- Sin doble pasada de extracción todavía: el brief sale del tool call en vivo.

## Coverage tracker como máquina de estados (v0.2)

`api/tracker.py` mueve el control de la entrevista del prompt al código:

**Fases**: ENTREVISTA → CIERRE → BRIEF → COMPLETADO

Las 4 áreas de esta etapa general: `1 NEGOCIO_Y_OFERTA`, `2 CLIENTES_Y_PATRON`,
`3 CANALES_Y_VENTA`, `4 DONDE_BUSCAR`.

1. **Clasificador auditor** (Haiku, ~$0.003/turno): tras cada mensaje del
   cliente, lee la transcripción y reporta estado absoluto: qué áreas tienen
   datos concretos, cuántos casos concretos de clientes describió (quién es +
   cómo llegó o por qué compró), y si el cliente ya validó el resumen.
2. **Transición determinista** (`compute_fase`): el código verifica ≥2 áreas
   (incluyendo CLIENTES_Y_PATRON) + ≥2 casos de clientes → CIERRE; resumen
   validado → BRIEF; brief guardado → COMPLETADO. **El cliente manda**: si pide
   cerrar ("ya", "cierra", "estás dando vueltas") y hay un piso mínimo de
   contexto, salta directo a CIERRE sin retenerlo (`pide_cierre` /
   `cierre_solicitado`).
3. **Gate de herramientas**: `generar_brief_prospeccion` solo se incluye en el
   request cuando la fase es BRIEF. En cualquier otra fase el modelo NO puede
   dispararla aunque "quiera" — imposible el brief prematuro.
4. **Prompt dinámico**: cada turno se inyecta el estado (áreas cubiertas /
   pendientes, fase, instrucción específica). Las sesiones interrumpidas se
   retoman sin perder el hilo.

Comando nuevo: `/estado` muestra fase, áreas y contadores en vivo — úsalo
mientras pruebas para ver la máquina transicionar.

Costo adicional: ~$0.08 por entrevista (25 llamadas al clasificador Haiku).
