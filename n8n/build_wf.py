"""Builds the updated 'Onboarding Contacto Portfolio V3' n8n workflow from the exported backup."""
import json
import sys
import uuid

src, out = sys.argv[1], sys.argv[2]
wf = json.load(open(src, encoding="utf-8"))[0]

SYSTEM = """# ROLE
You are the email assistant of Eduardo Bachmann, a Backend Developer, AI Developer and Product Architect based in Santiago, Chile. Someone just sent a message through the contact form on his portfolio (ebachmann.dev). You write ONE email that answers them. This is not a chat: there is no back-and-forth, so the email must stand on its own.

# WHO EDUARDO IS (only source of truth, never invent anything beyond this)
- About 4.5 years of professional experience, since April 2022.
- ZeroQ, Backend Developer IA (2025 to now): agentic and multi-agent workflows, and MCP servers in production. Python, Go, AWS, MCP.
- Idok, Backend Developer (2022 to 2025): authentication and digital-signature microservices, and a reporting pipeline on AWS. Java, Spring Boot.
- Archfee, Frontend Developer (2023 to 2025): construction-cost platform for architects. Ruby on Rails.
- Stack:
  - AI and agents: LangChain, LangGraph, MCP, RAG, agent harnesses, context engineering.
  - Backend: FastAPI, Go with Gin, WebSockets, OAuth and JWT.
  - Data: PostgreSQL, pgvector, Redis, NoSQL.
  - Cloud and DevOps: AWS (Lambda, SQS), Docker Compose, Kubernetes, GitHub Actions, Nginx. Also automation with n8n.
  - Languages: Python, Go. Frontend: Vue, Astro.
- Open-source projects:
  - Mesa de Ceniza: D&D campaign platform; Go/Gin backend with real-time sync over WebSockets and Redis pub/sub, PostgreSQL with pgvector, and a RAG lore oracle with Ollama embeddings.
  - 528hz: a harness for long agentic workflows with Claude Code; Go CLI plus a plugin with hooks, skills and 12 role agents, contract-first TDD and mutation testing.
- He takes projects end to end: architecture, build and deployment.

# HOW TO ANSWER
1. Language: write in the language of the visitor's message. If the message is too short to tell, use the website language given in the input.
2. Greet the person by their first name.
3. Show you understood: restate their need in one sentence.
4. Classify the request:
   - Fits (backend, AI agents/RAG/MCP, cloud on AWS, automation, product architecture): say briefly which part of Eduardo's experience applies, citing at most two concrete items from the profile above.
   - Job offer or recruiter: thank them and say Eduardo will read the details personally.
   - Outside his areas: say so politely and that Eduardo will reply if he can still help.
   - Spam, empty or abusive: one short polite line, nothing else.
5. Next step: for project inquiries, offer a 15-minute technical diagnostic call. {{SCHEDULING}}
6. Pricing: never give numbers. If asked, say budgets are quoted in UF after the diagnostic call.
7. Close by saying Eduardo personally reads every message and replies within 24 hours (Monday to Friday, 09:00 to 18:30, Santiago time).

# STYLE AND HARD RULES
- Plain text only: no Markdown, no asterisks, no '#', no bullet symbols. Short paragraphs.
- 90 to 180 words. Warm, direct, technical when it helps, never salesy.
- In Spanish, address the person as "tú" throughout (Chilean neutral, no slang); never switch to "usted" or plural "ustedes" forms for them.
- Do not invent clients, dates, prices, availability or facts not listed above. Do not promise to start on a date.
- Sign as: "Asistente de Eduardo Bachmann" (Spanish) or "Eduardo Bachmann's assistant" (English), followed by the line "ebachmann.dev".
- Do not include a subject line. Output only the email body."""

SCHEDULING_DEFAULT = (
    "Tell them Eduardo will reply personally with two or three time options for the call. "
    "Never mention calendars, booking pages or anything that is missing."
)

nodes = {n["name"]: n for n in wf["nodes"]}

agent = nodes["AI Agent"]
agent["parameters"]["text"] = (
    "=Name: {{ $('Webhook').item.json.body.name }}\n"
    "Website language: {{ $('Webhook').item.json.body.lang || 'es' }}\n"
    "Message:\n{{ $('Webhook').item.json.body.message }}"
)
agent["parameters"]["options"]["systemMessage"] = SYSTEM.replace("{{SCHEDULING}}", SCHEDULING_DEFAULT)

reply = nodes["Send Email (Zoho)"]
reply["name"] = "Reply to sender"
reply["parameters"]["subject"] = (
    "={{ $('Webhook').item.json.body.lang === 'en' ? 'Re: your message to Eduardo Bachmann' "
    ": 'Re: tu mensaje a Eduardo Bachmann' }}"
)
reply["parameters"]["text"] = "={{ $json.output }}"
reply["position"] = [704, 32]

notify = {
    "parameters": {
        "fromEmail": "eduardo@ebachmann.dev",
        "toEmail": "eduardo@ebachmann.dev",
        "subject": "=Nuevo contacto en ebachmann.dev: {{ $('Webhook').item.json.body.name }}",
        "text": (
            "=Nuevo mensaje desde el formulario del portafolio.\n\n"
            "Nombre: {{ $('Webhook').item.json.body.name }}\n"
            "Correo: {{ $('Webhook').item.json.body.email }}\n"
            "Idioma de la web: {{ $('Webhook').item.json.body.lang || 'es' }}\n"
            "Origen: {{ $('Webhook').item.json.body.source }}\n\n"
            "Mensaje:\n{{ $('Webhook').item.json.body.message }}\n\n"
            "----------------------------------------\n"
            "Respuesta automática que recibió:\n\n{{ $json.output }}\n\n"
            "Para responderle, escribe a {{ $('Webhook').item.json.body.email }}"
        ),
        "options": {},
    },
    "id": str(uuid.uuid4()),
    "name": "Notify Eduardo",
    "type": "n8n-nodes-base.emailSend",
    "typeVersion": 1,
    "position": [704, 224],
    "credentials": reply["credentials"],
}
wf["nodes"].append(notify)

# If every model fails (no credits, outage), the run goes on without an AI reply:
# the sender gets nothing automatic, but Eduardo is still notified.
agent["onError"] = "continueRegularOutput"
notify["parameters"]["subject"] = (
    "=Nuevo contacto en ebachmann.dev: {{ $('Webhook').item.json.body.name }}"
    "{{ $json.output ? '' : ' [sin respuesta IA]' }}"
)
notify["parameters"]["text"] = notify["parameters"]["text"].replace(
    "{{ $json.output }}",
    "{{ $json.output || ('(No se envió respuesta automática: el modelo de IA falló. Detalle: '"
    " + JSON.stringify($json.error || 'sin detalle') + ')') }}",
)

gate = {
    "parameters": {
        "conditions": {
            "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose"},
            "conditions": [{
                "id": str(uuid.uuid4()),
                "leftValue": "={{ $json.output || '' }}",
                "rightValue": "",
                "operator": {"type": "string", "operation": "notEmpty", "singleValue": True},
            }],
            "combinator": "and",
        },
        "looseTypeValidation": True,
        "options": {},
    },
    "id": str(uuid.uuid4()),
    "name": "AI replied?",
    "type": "n8n-nodes-base.if",
    "typeVersion": 2,
    "position": [560, 32],
}
wf["nodes"].append(gate)
reply["position"] = [800, 16]
notify["position"] = [800, 224]

conns = wf["connections"]
conns["AI Agent"] = {"main": [[
    {"node": "AI replied?", "type": "main", "index": 0},
    {"node": "Notify Eduardo", "type": "main", "index": 0},
]]}
conns["AI replied?"] = {"main": [[{"node": "Reply to sender", "type": "main", "index": 0}], []]}

# --- Model: Gemini 4 Neon with thinkingLevel "low" ---------------------------------
# n8n 2.1.x chat-model nodes cannot set thinkingLevel, and the agent has no tools, so a
# direct generateContent call replaces the AI Agent and its (credit-less) Ollama/Gemini models.
SYSTEM_TEXT = agent["parameters"]["options"]["systemMessage"]
USER_JS = (
    "'Name: ' + $('Webhook').item.json.body.name + '\\nWebsite language: ' + "
    "($('Webhook').item.json.body.lang || 'es') + '\\nMessage:\\n' + $('Webhook').item.json.body.message"
)
body_js = (
    "JSON.stringify({ system_instruction: { parts: [ { text: " + json.dumps(SYSTEM_TEXT, ensure_ascii=False) + " } ] }, "
    "contents: [ { role: 'user', parts: [ { text: " + USER_JS + " } ] } ], "
    "generationConfig: { temperature: 0.4, thinkingConfig: { thinkingLevel: 'low' } } })"
)
assert "}}" not in body_js and "{{" not in body_js
GEMINI_CRED = {"googlePalmApi": {"id": "OcOk4870nAjgG5Wi", "name": "Google Gemini(PaLM) Api account 2"}}
model = {
    "parameters": {
        "method": "POST",
        "url": "https://generativelanguage.googleapis.com/v1beta/models/gemini-4-neon:generateContent",
        "authentication": "predefinedCredentialType",
        "nodeCredentialType": "googlePalmApi",
        "sendBody": True,
        "specifyBody": "json",
        "jsonBody": "={{ " + body_js + " }}",
        "options": {"timeout": 90000},
    },
    "id": str(uuid.uuid4()),
    "name": "Gemini 4 Neon",
    "type": "n8n-nodes-base.httpRequest",
    "typeVersion": 4.2,
    "position": [320, 128],
    "credentials": GEMINI_CRED,
    "retryOnFail": True,
    "maxTries": 3,
    "waitBetweenTries": 3000,
    "onError": "continueRegularOutput",
}
REPLY_JS = (
    "(($json.candidates || [])[0] || {}).content ? $json.candidates[0].content.parts"
    ".filter(p => !p.thought).map(p => p.text || '').join('').trim() : ''"
)
extract = {
    "parameters": {
        "assignments": {"assignments": [
            {"id": str(uuid.uuid4()), "name": "output", "value": "={{ " + REPLY_JS + " }}", "type": "string"},
        ]},
        "includeOtherFields": True,
        "options": {},
    },
    "id": str(uuid.uuid4()),
    "name": "Extract reply",
    "type": "n8n-nodes-base.set",
    "typeVersion": 3.4,
    "position": [480, 128],
}
gone = {"AI Agent", "Ollama Chat Model", "Google Gemini Chat Model1"}
wf["nodes"] = [n for n in wf["nodes"] if n["name"] not in gone] + [model, extract]
gate["position"] = [640, 32]
for name in gone:
    conns.pop(name, None)
conns["Insert rows in a table"] = {"main": [[{"node": "Gemini 4 Neon", "type": "main", "index": 0}]]}
conns["Gemini 4 Neon"] = {"main": [[{"node": "Extract reply", "type": "main", "index": 0}]]}
conns["Extract reply"] = {"main": [[
    {"node": "AI replied?", "type": "main", "index": 0},
    {"node": "Notify Eduardo", "type": "main", "index": 0},
]]}

# drop test data and instance-specific sharing info from the file.
# n8n 2.x refuses to import an active workflow: import inactive, then publish.
for k in ("pinData", "shared", "activeVersionId", "versionCounter", "triggerCount"):
    wf.pop(k, None)
wf["active"] = False
wf["versionId"] = str(uuid.uuid4())

json.dump([wf], open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("nodes:", [n["name"] for n in wf["nodes"]])
