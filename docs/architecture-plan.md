# Voice to Money — Architecture & Implementation Plan

## Overview

WhatsApp chatbot that receives users from digital marketing campaigns (Click-to-WhatsApp ads), engages them in ultra-natural Spanish conversation, guides them to send a 1-2 minute voice note applying for a micro-loan, then processes it automatically.

**Stack**: Python (FastAPI) · Twilio WhatsApp · Supabase (PostgreSQL + Storage) · Deepgram Nova-3 · OpenAI GPT-4o

---

## Architecture Diagram

```mermaid
flowchart TB
    subgraph META["Meta Ads Platform"]
        AD["Click-to-WhatsApp Ad"]
    end

    subgraph USER["User (WhatsApp)"]
        WA["WhatsApp Client"]
    end

    subgraph TWILIO["Twilio"]
        TW_IN["Incoming Webhook"]
        TW_OUT["REST API (Outbound)"]
    end

    subgraph APP["FastAPI Application"]
        WH["Webhook Endpoint\n/api/webhook/incoming"]
        CE["Conversation Engine\n(State Machine)"]
        HN["Handlers\n(per-state logic)"]
        SC["Scripts\n(Spanish, randomized)"]
        VP["Voice Processor"]
    end

    subgraph EXTERNAL["External AI Services"]
        DG["Deepgram Nova-3\n(Transcription)"]
        GPT["OpenAI GPT-4o\n(Loan Data Extraction)"]
    end

    subgraph SUPA["Supabase"]
        DB["PostgreSQL\n- users\n- conversations\n- messages\n- voice_notes\n- loan_applications"]
        ST["Storage\n(voice-notes bucket)"]
    end

    AD -->|"user clicks ad"| WA
    WA -->|"sends message"| TW_IN
    TW_IN -->|"POST webhook"| WH
    WH -->|"parse & route"| CE
    CE -->|"determine state"| HN
    HN -->|"get reply text"| SC
    HN -->|"voice note received"| VP
    CE -->|"send replies"| TW_OUT
    TW_OUT -->|"WhatsApp message"| WA

    VP -->|"1. download audio"| TW_IN
    VP -->|"2. store audio"| ST
    VP -->|"3. transcribe"| DG
    VP -->|"4. extract data"| GPT
    VP -->|"5. save results"| DB

    CE -->|"read/write state"| DB
    HN -->|"log messages"| DB

    style META fill:#1877F2,color:#fff
    style TWILIO fill:#F22F46,color:#fff
    style APP fill:#009688,color:#fff
    style EXTERNAL fill:#FF9800,color:#fff
    style SUPA fill:#3ECF8E,color:#fff
```

---

## Conversation Flow

```mermaid
stateDiagram-v2
    [*] --> GREETING: User arrives from ad

    GREETING --> GREETING_SENT: Bot sends casual greeting

    GREETING_SENT --> WAITING_VOICE_NOTE: User replies, bot sends\nrapport + voice note prompt

    WAITING_VOICE_NOTE --> PROCESSING_VOICE: User sends voice note
    WAITING_VOICE_NOTE --> WAITING_VOICE_NOTE: User sends text\n(nudge to send audio)
    WAITING_VOICE_NOTE --> ANSWERING_QUESTION: User asks a question
    WAITING_VOICE_NOTE --> IDLE_REMINDER: 30min no response

    ANSWERING_QUESTION --> WAITING_VOICE_NOTE: Answer + redirect to voice

    IDLE_REMINDER --> WAITING_VOICE_NOTE: User replies
    IDLE_REMINDER --> ABANDONED: Another 30min silence

    PROCESSING_VOICE --> CONFIRMATION: Pipeline succeeds
    PROCESSING_VOICE --> WAITING_VOICE_NOTE: Pipeline fails\n(ask to resend)

    CONFIRMATION --> COMPLETED: Done

    COMPLETED --> [*]
    ABANDONED --> [*]
```

---

## Voice Note Processing Pipeline

```mermaid
sequenceDiagram
    participant U as User (WhatsApp)
    participant T as Twilio
    participant A as FastAPI
    participant S as Supabase Storage
    participant D as Deepgram
    participant G as GPT-4o
    participant DB as Supabase DB

    U->>T: Sends voice note
    T->>A: POST /api/webhook/incoming<br/>(with MediaUrl)
    A->>T: 200 OK (empty TwiML)
    A->>U: "listo ya me llego! dejame checarlo"

    Note over A: Background processing starts

    A->>T: Download audio from MediaUrl
    T-->>A: Audio bytes (OGG)

    A->>S: Upload to voice-notes/{user_id}/{id}.ogg
    S-->>A: Storage path confirmed

    A->>D: Transcribe (Spanish, Nova-3)
    D-->>A: Transcript + confidence + duration

    A->>G: Extract loan data from transcript
    G-->>A: Structured JSON (name, amount, purpose, etc.)

    A->>DB: Save voice_note + loan_application records
    DB-->>A: Saved

    A->>U: "listo! tu solicitud por $X quedo registrada"
```

---

## Database Schema

### Tables

| Table | Key Fields | Purpose |
|-------|-----------|---------|
| `users` | phone_number, profile_name, ctwa_click_id, campaign_source | Track users + ad attribution |
| `conversations` | user_id, state, is_active | State machine state per conversation |
| `messages` | conversation_id, direction, message_type, body, media_url | Full message log |
| `voice_notes` | message_id, storage_path, transcription_text, processing_status | Voice note pipeline tracking |
| `loan_applications` | user_id, voice_note_id, applicant_name, occupation, amount_requested, loan_purpose, repayment_plan, ai_raw_response, status | Extracted loan data + AI audit trail |

### Entity Relationship

```mermaid
erDiagram
    users ||--o{ conversations : has
    conversations ||--o{ messages : contains
    messages ||--o| voice_notes : has
    conversations ||--o| loan_applications : produces
    voice_notes ||--o| loan_applications : feeds
    users ||--o{ loan_applications : applies

    users {
        uuid id PK
        varchar phone_number UK
        varchar profile_name
        varchar ctwa_click_id
        varchar campaign_source
    }

    conversations {
        uuid id PK
        uuid user_id FK
        varchar state
        boolean is_active
    }

    messages {
        uuid id PK
        uuid conversation_id FK
        varchar direction
        varchar message_type
        text body
        text media_url
    }

    voice_notes {
        uuid id PK
        uuid message_id FK
        uuid user_id FK
        text storage_path
        text transcription_text
        varchar processing_status
        float duration_seconds
    }

    loan_applications {
        uuid id PK
        uuid user_id FK
        uuid voice_note_id FK
        varchar applicant_name
        varchar occupation
        decimal amount_requested
        text loan_purpose
        text repayment_plan
        jsonb ai_raw_response
        varchar status
    }
```

---

## Conversation Tone

The bot is **indistinguishable from a real person texting**. Casual Latin American Spanish, lowercase, minimal punctuation, short messages.

### Sample conversation:

```
BOT:  hey maria! que tal, vi que te interesa un microcredito rapido, me cuentas?
USER: si hola, como funciona?
BOT:  perfecto maria, mira te explico rapidito
BOT:  para darte tu microcredito lo mas rapido posible necesito que me mandes una
      notita de voz
BOT:  de 1-2 minutos explicandome quien eres, a que te dedicas, cuanto dinero
      necesitas, para que lo quieres, y cuando piensas repagarlo. con eso tendras
      tu microcredito en minutos en tu cuenta 🎤
USER: [sends voice note]
BOT:  listo ya me llego tu audio! dejame checarlo rapidito
      ...processing...
BOT:  listo maria! ya revise tu nota de voz
BOT:  entonces buscas un credito de $5,000 para inventario de tu negocio,
      ya quedo registrada tu solicitud
BOT:  en breve te contacta alguien de nuestro equipo para los detalles finales
      y la transferencia
BOT:  cualquier duda me escribes por aqui 💪
```

Key rules:
- **Randomized scripts** — every category has 3-5 variants to avoid patterns
- **Multiple short messages** with typing delays (50ms/char, max 3s) between them
- **No formal language** — no "usted", no "estimado", no punctuation-heavy sentences

---

## Project Structure

```
voice_to_money/
├── .env.example
├── .gitignore
├── requirements.txt
├── app/
│   ├── main.py                        # FastAPI entry point
│   ├── config.py                      # Pydantic settings
│   ├── api/routes/
│   │   ├── webhook.py                 # Twilio webhook
│   │   └── health.py                  # Health check
│   ├── models/                        # DB record models
│   ├── schemas/
│   │   ├── twilio.py                  # Inbound message schema
│   │   └── loan.py                    # Extraction result schema
│   ├── services/
│   │   ├── supabase_client.py         # DB + storage client
│   │   ├── twilio_service.py          # Outbound messaging with delays
│   │   ├── conversation_engine.py     # State machine orchestrator
│   │   ├── voice_processor.py         # Full voice pipeline
│   │   ├── transcription.py           # Deepgram / Whisper
│   │   └── ai_analyzer.py            # GPT-4o loan data extraction
│   ├── conversation/
│   │   ├── states.py                  # State enum
│   │   ├── handlers.py               # Per-state logic
│   │   └── scripts.py                # All conversation text (Spanish)
│   └── utils/
│       └── phone.py
├── scripts/
│   └── setup_supabase.sql            # Full DB schema
└── tests/
```

---

## Key Architecture Decisions

| Decision | Why |
|----------|-----|
| **Async replies via Twilio REST API** (not TwiML response) | Voice processing takes 10-30s, beyond Twilio's 15s webhook timeout |
| **State machine** (not LLM-driven conversation) | Predictable, cheap, fast. AI only for the valuable part: extracting structured data |
| **Deepgram Nova-3** default transcription | Strong Spanish support, accepts OGG natively, faster than Whisper |
| **Randomized scripts** with multiple variants | Critical for "indistinguishable from human" requirement |
| **Typing delays** between messages | Real humans don't send 3 messages with 0ms delay |
| **Background tasks** (FastAPI BackgroundTasks) | Simple for MVP; upgrade to Celery + Redis for production scale |

---

## Environment Variables

```
APP_ENV, APP_BASE_URL
TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_NUMBER
SUPABASE_URL, SUPABASE_SERVICE_KEY, SUPABASE_STORAGE_BUCKET
TRANSCRIPTION_PROVIDER (deepgram|whisper)
DEEPGRAM_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY
AI_ANALYSIS_PROVIDER (openai|anthropic)
IDLE_TIMEOUT_MINUTES, MAX_VOICE_NOTE_SIZE_MB
```

---

## Build Phases

### Phase 1: Skeleton
- Project structure, dependencies, config, FastAPI app, Supabase schema

### Phase 2: Webhook + State Machine
- Twilio webhook, conversation states, scripts, message sending with delays, conversation engine, handlers

### Phase 3: Voice Pipeline
- Transcription service, voice processor, AI analyzer, wire into handlers

### Phase 4: Polish
- Request validation, idle reminders, edge cases, tests, deployment

---

## Testing & Verification

1. Run locally: `uvicorn app.main:app --reload`
2. Expose via ngrok: `ngrok http 8000`
3. Configure Twilio webhook → ngrok URL + `/api/webhook/incoming`
4. Send WhatsApp message to Twilio sandbox → verify greeting
5. Reply with text → verify state transitions
6. Send voice note → verify transcription + extraction
7. Check Supabase dashboard → verify all records + stored audio
8. Run `pytest tests/ -v`
