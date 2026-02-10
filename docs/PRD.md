# Voice to Money — Product Requirements Document

## 1. What is this

A WhatsApp chatbot that receives leads from digital marketing campaigns (Click-to-WhatsApp ads on Meta), has a brief human-sounding conversation in Spanish, collects a 1-2 minute voice note where the applicant explains their micro-loan request, then automatically transcribes it, extracts structured loan data using AI, and stores everything for review.

The user sends one voice note. The system returns a loan application with structured fields — name, occupation, amount, purpose, repayment plan — in minutes, with no forms, no apps, no paperwork.

---

## 2. The problem we're solving

Traditional micro-lending in Latin America requires forms, credit bureau checks, in-person visits, or at minimum a web application. This creates friction that kills conversion, especially for the target demographic: informal workers, small business owners, and people who are more comfortable talking than typing.

WhatsApp is already the dominant communication channel. Voice notes are already the dominant message format. Instead of fighting user behavior, we lean into it — the application *is* the voice note.

The bot must feel like a real person texting. If it feels like a bot, users drop off. The entire UX is designed around that constraint.

---

## 3. What we built

### 3.1 System overview

20 source files across a FastAPI backend that handles the full lifecycle:

**Ingestion**: Twilio webhook receives WhatsApp messages, validates them, dispatches to background processing.

**Conversation**: A deterministic state machine guides the user from greeting to voice note submission in 2-3 exchanges. All text is in casual Latin American Spanish with randomized variants.

**Processing pipeline**: Voice notes are downloaded from Twilio, stored in Supabase Storage, transcribed via Deepgram Nova-3, and analyzed by GPT-4o to extract structured loan application data.

**Persistence**: 5 PostgreSQL tables in Supabase track users, conversations, messages, voice notes, and loan applications — with full audit trail of every AI decision.

### 3.2 File inventory

| File | Purpose | Lines |
|------|---------|-------|
| `app/main.py` | FastAPI entry point, logging setup, router registration | 29 |
| `app/config.py` | All env vars via Pydantic settings (Twilio, Supabase, Deepgram, OpenAI, Anthropic) | 42 |
| `app/api/routes/webhook.py` | Twilio POST endpoint, signature validation, background dispatch | 81 |
| `app/api/routes/health.py` | Health check endpoint | 8 |
| `app/schemas/twilio.py` | Inbound message model with computed properties (has_voice_note, is_from_ad, etc.) | 39 |
| `app/schemas/loan.py` | ExtractedLoanData Pydantic model — 12 fields including flags and missing_fields | 20 |
| `app/conversation/states.py` | 9-state enum: GREETING through COMPLETED/ABANDONED | 13 |
| `app/conversation/scripts.py` | All Spanish conversation text — 8 script categories, 3-5 randomized variants each | 154 |
| `app/conversation/handlers.py` | 5 handler functions, one per active state, each returns (new_state, reply_messages) | 84 |
| `app/services/conversation_engine.py` | Central orchestrator — routes messages through state machine, manages user/conversation lifecycle, logs everything | 178 |
| `app/services/twilio_service.py` | Outbound messaging via Twilio REST API with simulated typing delays | 50 |
| `app/services/voice_processor.py` | 6-step pipeline: create record → download → upload → transcribe → analyze → persist | 153 |
| `app/services/transcription.py` | Deepgram Nova-3 + Whisper abstraction layer | 90 |
| `app/services/ai_analyzer.py` | GPT-4o / Claude structured extraction with Spanish slang-aware prompt | 101 |
| `app/services/supabase_client.py` | Singleton Supabase client initialization | 18 |
| `app/utils/phone.py` | Phone number parsing, country code detection, first name extraction | 34 |
| `scripts/setup_supabase.sql` | Full DB schema: 5 tables, 8 indexes, RLS policies, auto-update triggers | 174 |
| `requirements.txt` | 12 dependencies pinned to specific versions | 28 |

---

## 4. User Journey — Visual Walkthrough

> **Interactive mockups**: Open [`docs/mockups/whatsapp-journey.html`](mockups/whatsapp-journey.html) in a browser for high-fidelity WhatsApp-style mockups of every screen in the journey.

The user journey has 4 core steps and 3 edge-case branches. Total time from ad click to completed application: under 2 minutes.

### Journey Map

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                            VOICE TO MONEY — USER JOURNEY                                 │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│  ┌──────────┐    ┌──────────────┐    ┌──────────────────┐    ┌────────────┐    ┌──────┐ │
│  │  META AD  │───▶│   GREETING   │───▶│  VOICE NOTE ASK  │───▶│ PROCESSING │───▶│ DONE │ │
│  │  Click    │    │  "hey maria" │    │  3 short msgs    │    │  ~15-20s   │    │  ✅  │ │
│  └──────────┘    └──────────────┘    └──────────────────┘    └────────────┘    └──────┘ │
│                                              │                                           │
│                                     ┌────────┼────────┐                                  │
│                                     ▼        ▼        ▼                                  │
│                                ┌─────────┐ ┌─────┐ ┌───────┐                            │
│                                │ FAQ Q&A │ │WRONG│ │ IDLE  │                             │
│                                │ answer  │ │MEDIA│ │30 min │                             │
│                                │+redirect│ │nudge│ │ nudge │                             │
│                                └────┬────┘ └──┬──┘ └───┬───┘                            │
│                                     └────┬────┘        │                                 │
│                                          ▼             ▼                                 │
│                                   back to voice   ABANDONED                              │
│                                    note ask       (2nd timeout)                          │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Screen-by-Screen Breakdown

| Step | Screen | User Does | Bot Does | State Transition | Time |
|------|--------|-----------|----------|-----------------|------|
| **0** | Ad Click | Taps "Send Message" on Meta/Instagram ad | — | — | 0s |
| **1** | Greeting | Sends first message ("hola", "me interesa") | Replies with casual greeting using their name | `GREETING → GREETING_SENT` | +1s |
| **2** | Voice Prompt | Replies to greeting ("si", "como funciona") | Sends 3 short messages building rapport + asking for voice note | `GREETING_SENT → WAITING_VOICE_NOTE` | +6s |
| **2b** | FAQ (edge) | Asks a question ("cuanto prestan?") | Answers + redirects to voice note | stays `WAITING_VOICE_NOTE` | +3s |
| **2c** | Wrong media (edge) | Sends photo/document | Playfully redirects to mic button | stays `WAITING_VOICE_NOTE` | +2s |
| **3** | Voice Note | Records & sends 1-2 min voice note | Instant ack: "listo ya me llego!" | `WAITING_VOICE_NOTE → PROCESSING_VOICE` | +1s |
| **4** | Confirmation | Waits ~15-20s | Sends 4 messages confirming the extracted data | `PROCESSING_VOICE → COMPLETED` | +20s |
| — | Idle (edge) | Goes silent 30min | Single gentle nudge | `→ IDLE_REMINDER` | +30min |
| — | Error (edge) | — (pipeline fails) | "ups mandamelo otra vez" | back to `WAITING_VOICE_NOTE` | +2s |

### What the User Sees at Each Step

**Step 0 — Ad Click**
```
┌─────────────────────────────┐
│  💰 Efectivo en minutos     │
│  Sin buro, sin aval.        │
│  Solo tu voz.                │
│  ─────────────────────────── │
│  [ Enviar mensaje → ]        │
└─────────────────────────────┘
```

**Step 1 — Greeting** (1 message, ~1s after user writes)
```
USER: Hola, me interesa el credito
 BOT: hey maria! que tal, vi que te interesa efectivo rapido, me cuentas?
```

**Step 2 — Voice Note Ask** (3 messages, typing delays between each)
```
USER: si hola como funciona?
 BOT: perfecto maria, mira te explico rapidito
      ⏱️ 1.8s delay
 BOT: para darte tu efectivo lo mas rapido posible necesito que me mandes una notita de voz
      ⏱️ 3.0s delay (capped)
 BOT: de 1-2 minutos explicandome quien eres, a que te dedicas, cuanto dinero necesitas,
      para que lo quieres, y cuando piensas repagarlo. con eso tendras tu efectivo
      en minutos en tu cuenta 🎤
```

**Step 3 — Voice Note Received** (instant ack)
```
USER: 🎤 [voice note — 1:23]
 BOT: listo ya me llego tu audio! dejame checarlo rapidito
```

**Step 4 — Confirmation** (4 messages, ~15-20s after voice note)
```
 BOT: listo maria! ya revise tu nota de voz
 BOT: entonces buscas un credito de $5,000 para inventario de tu negocio, ya quedo registrada tu solicitud
 BOT: en breve te contacta alguien de nuestro equipo para los detalles finales y la transferencia
 BOT: cualquier duda me escribes por aqui 💪
```

---

## 5. How the conversation engine works

### 5.1 The state machine

The conversation is driven by a deterministic state machine with 9 states. Every incoming message is routed to a handler based on the current state, which returns the next state and reply messages.

```
GREETING → GREETING_SENT → WAITING_VOICE_NOTE → PROCESSING_VOICE → COMPLETED
                                    ↕
                           ANSWERING_QUESTION                       ABANDONED
                           IDLE_REMINDER
```

**GREETING**: User just sent their first message (from ad click). Bot sends a casual greeting using their WhatsApp profile name. Transitions to GREETING_SENT.

**GREETING_SENT**: User replied to the greeting. Bot sends 2-3 short messages building rapport and asking for the voice note. Transitions to WAITING_VOICE_NOTE.

**WAITING_VOICE_NOTE**: The core waiting state. Handles 4 scenarios:
- Voice note received → transition to PROCESSING_VOICE
- Text question detected (FAQ keyword match) → answer it + redirect back to voice note ask
- Text that isn't a question → nudge them to send audio instead
- Non-audio media (image, document) → tell them we need a voice note, not a file

**PROCESSING_VOICE**: Voice note received. Immediately sends an acknowledgment ("listo ya me llego tu audio!"), then runs the full pipeline in the background. On success → COMPLETED. On failure → back to WAITING_VOICE_NOTE with a retry prompt.

**IDLE_REMINDER**: User went silent for 30 minutes. Bot sends a gentle nudge. If they reply, loop back to WAITING_VOICE_NOTE. If they go silent again, transition to ABANDONED.

**COMPLETED**: Application submitted. If user messages again, bot confirms their application is in process.

### 5.2 The conversation tone

This is the most critical design element. The bot must be indistinguishable from a real person texting on WhatsApp in Latin America.

Rules we follow:
- All lowercase, minimal punctuation
- Short messages (1-2 lines max), sent as 2-3 separate bubbles
- Simulated typing delays between messages (50ms per character, capped at 3 seconds)
- Natural filler words and expressions ("mira", "va", "dale", "que onda")
- Sparing emoji use (🎤 💪 🙌) — enough to feel human, not enough to feel corporate
- Never formal language — no "usted", no "estimado", no "por favor, proporcione..."
- Every script category has 3-5 randomized variants so no two conversations look identical

Example flow:
```
BOT:  hey maria! que tal, vi que te interesa efectivo rapido, me cuentas?
USER: si hola como funciona?
BOT:  perfecto maria, mira te explico rapidito
BOT:  para darte tu efectivo lo mas rapido posible necesito que me mandes una notita de voz
BOT:  de 1-2 minutos explicandome quien eres, a que te dedicas, cuanto dinero necesitas,
      para que lo quieres, y cuando piensas repagarlo. con eso tendras tu efectivo
      en minutos en tu cuenta 🎤
USER: [voice note]
BOT:  listo ya me llego tu audio! dejame checarlo rapidito
      ... (10-20 seconds processing) ...
BOT:  listo maria! ya revise tu nota de voz
BOT:  entonces buscas un credito de $5,000 para inventario de tu negocio,
      ya quedo registrada tu solicitud
BOT:  en breve te contacta alguien de nuestro equipo para los detalles finales y la transferencia
BOT:  cualquier duda me escribes por aqui 💪
```

### 5.3 FAQ handling

When the user sends a text question instead of a voice note, the bot does a simple keyword match against 11 FAQ patterns (cuanto, interes, tasa, requisitos, tiempo, seguro, como funciona, etc.). If matched, it answers the question in the same casual tone, then redirects: "bueno entonces cuando quieras mandame tu nota de voz y arrancamos 🎤"

If the text doesn't match any FAQ, the bot nudges toward audio: "oye necesito que me lo mandes en una notita de voz para poder procesarlo rapido, dale al microfono y me cuentas todo ahi 🎤"

---

## 6. How the voice pipeline works

When a voice note is received, the `voice_processor.py` runs a 6-step pipeline:

**Step 1 — Record creation**: Create a `voice_notes` row in Supabase with status `downloading`. This gives us a record to track even if later steps fail.

**Step 2 — Download**: Fetch the audio file from Twilio's hosted MediaUrl using HTTP Basic Auth (`account_sid:auth_token`). Twilio hosts WhatsApp media at its own URLs and requires authentication to download. The file comes as `audio/ogg` (WhatsApp's native voice note format).

**Step 3 — Storage**: Upload the raw OGG bytes to Supabase Storage under `voice-notes/{user_id}/{voice_note_id}.ogg`. Update the DB record with the storage path and file size. Status → `transcribing`.

**Step 4 — Transcription**: Send audio bytes to Deepgram Nova-3 (or Whisper as fallback) with Spanish language hint and smart formatting enabled. Returns transcript text, confidence score, and duration. Update the DB record. Status → `analyzing`.

**Step 5 — AI extraction**: Send the transcript to GPT-4o (or Claude as fallback) with a structured extraction prompt in Spanish. The prompt explicitly handles Latin American slang ("luca" = 1,000 MXN, "vara" = 1,000 MXN). The AI returns a JSON object with 12 fields: applicant_name, occupation, occupation_detail, amount_requested, loan_purpose, loan_purpose_category, repayment_plan, repayment_period_days, monthly_income_estimate, confidence_score, flags, missing_fields. Status → `completed`.

**Step 6 — Loan application**: Create a `loan_applications` row with all extracted fields, the raw AI response as JSONB (for audit), and an initial status of `pending_review` (or `info_incomplete` if the AI flagged missing fields).

If any step fails, the voice note status is set to `failed` with the error message, and the user gets a casual retry prompt: "ups hubo un problemita con tu audio, me lo puedes mandar otra vez porfa?"

---

## 7. Decision log — what we chose and why

### 7.1 State machine vs. LLM-driven conversation

**Chose**: Deterministic state machine
**Rejected**: Running every message through an LLM (like a ChatGPT-style conversation)

**Why**: This bot has one job — get the voice note. The conversation is a short, predictable funnel (greeting → ask → receive → confirm). An LLM-driven conversation would be:
- **Slower**: 1-3 second LLM latency on every message vs. near-instant state lookup
- **More expensive**: ~$0.01-0.03 per GPT-4o call × every message vs. zero cost for deterministic routing
- **Less predictable**: LLMs can go off-script, make up loan terms, or fail to redirect toward the voice note
- **Harder to debug**: State machine transitions are logged and deterministic; LLM outputs are stochastic

We use AI where it genuinely adds value: extracting structured data from free-form Spanish voice transcripts. That's a task humans struggle with at scale. Routing a 5-message conversation is not.

### 7.2 Async responses via Twilio REST API vs. TwiML response

**Chose**: Return empty TwiML immediately, send replies via Twilio REST API in a background task
**Rejected**: Returning the reply as TwiML in the webhook response

**Why**: Twilio enforces a 15-second timeout on webhook responses. Our voice processing pipeline (download + transcribe + AI analysis) takes 10-30 seconds. If we tried to respond inline, Twilio would time out and the user would get nothing.

The pattern: webhook returns `<Response></Response>` (empty TwiML) with a 200 status instantly, then `BackgroundTasks.add_task()` processes the message asynchronously and sends replies via the Twilio REST API (`client.messages.create()`).

**Tradeoff acknowledged**: This adds complexity — we need to manage the Twilio client separately for outbound messages, and if the background task crashes, there's no automatic retry. For production, this should be replaced with a proper task queue (Celery + Redis).

### 7.3 Deepgram Nova-3 vs. OpenAI Whisper for transcription

**Chose**: Deepgram Nova-3 as primary, Whisper as fallback
**Rejected**: Whisper-only

**Why**:
- **Spanish accuracy**: Nova-3 has over 20% WER improvement over Nova-2 for Spanish, their flagship language after English
- **Speed**: Deepgram processes prerecorded audio faster than Whisper API for files under 5 minutes
- **OGG support**: Deepgram accepts OGG natively (WhatsApp's voice note format). No format conversion needed. Whisper also accepts OGG but historically had quirks with opus-in-OGG containers
- **Confidence scores**: Deepgram returns per-utterance confidence scores. Whisper doesn't return confidence in its standard API response

**Tradeoff acknowledged**: Deepgram is a separate vendor to manage (API key, billing). Whisper comes "free" if you already have an OpenAI key. We keep Whisper as a fallback with a single config toggle (`TRANSCRIPTION_PROVIDER=whisper`).

### 7.4 Twilio vs. Meta Cloud API for WhatsApp

**Chose**: Twilio WhatsApp Business API
**Rejected**: Direct Meta Cloud API

**Why**:
- **Sandbox for testing**: Twilio provides a WhatsApp sandbox that works immediately with no Meta Business Verification (which takes days/weeks). Critical for fast iteration
- **Unified API**: Twilio's messaging API is the same for SMS, WhatsApp, and other channels. If we want to add SMS fallback later, it's trivial
- **Webhook simplicity**: Twilio's webhook format is well-documented with form-encoded POST data. Meta's webhook requires signature verification, challenge-response setup, and nested JSON parsing
- **Click-to-WhatsApp support**: Twilio passes through Meta's referral fields (ReferralCtwaClid, ReferralSourceId, ReferralHeadline) so we can still track ad attribution

**Tradeoff acknowledged**: Twilio adds per-message cost on top of WhatsApp's own pricing. At scale (10,000+ conversations/month), the direct Meta API becomes significantly cheaper. The system is designed so that swapping Twilio for Meta's API only requires changing `webhook.py` and `twilio_service.py` — the conversation engine and processing pipeline are provider-agnostic.

### 7.5 Supabase vs. PostgreSQL + S3 vs. Firebase

**Chose**: Supabase (PostgreSQL + built-in Storage)
**Rejected**: Self-managed Postgres + AWS S3, Firebase/Firestore

**Why**:
- **One platform**: Database and file storage in one place, one dashboard, one API key. No AWS IAM policies to configure
- **PostgreSQL**: Real relational database with foreign keys, CHECK constraints, JSONB columns, and RLS. Firebase's Firestore is a document store — poor fit for relational data like users → conversations → messages → voice_notes → loan_applications
- **Free tier**: Generous enough for MVP (500MB database, 1GB storage, 50,000 row reads/day)
- **Row Level Security**: RLS policies mean the service key has full access but we can add user-facing access later without restructuring
- **SQL familiarity**: The team can query and debug with standard SQL. No proprietary query language

**Tradeoff acknowledged**: Supabase's Python SDK is less mature than Firebase's. Some operations (like Supabase Storage uploads) have sync-only APIs, which we work around by keeping them in background tasks. For high-throughput production, we'd want connection pooling (pgBouncer, which Supabase offers).

### 7.6 GPT-4o vs. Claude for AI extraction

**Chose**: GPT-4o as primary, Claude as fallback
**Rejected**: Single-provider lock-in

**Why**:
- **JSON mode**: GPT-4o has native `response_format: { type: "json_object" }` which guarantees valid JSON output. Claude doesn't have an equivalent — we have to parse and hope
- **Spanish comprehension**: Both are excellent at Spanish, but GPT-4o has been more consistent with Latin American colloquialisms in our testing
- **Cost**: For a single extraction per loan application (not per message), the cost difference is negligible — $0.01-0.03 per application with either provider
- **Temperature 0.1**: We use near-zero temperature because we want deterministic extraction, not creative writing

**Tradeoff acknowledged**: Having two providers adds code complexity (two client initializations, two parsing paths). But it provides resilience — if OpenAI has an outage, we flip `AI_ANALYSIS_PROVIDER=anthropic` and keep running.

### 7.7 Randomized scripts vs. single templates

**Chose**: 3-5 randomized variants for every script category
**Rejected**: Single fixed template per state

**Why**: If every user sees "hola {name}! que tal, vi que te interesa efectivo rapido, me cuentas?" — and they compare notes or screenshot conversations — the bot is immediately exposed. Randomization makes every conversation slightly different, which is essential for the "indistinguishable from human" requirement.

**Tradeoff acknowledged**: More copy to maintain. Each script change needs to be applied across all variants. But the payoff in perceived authenticity is worth it.

### 7.8 Typing delays vs. instant responses

**Chose**: Proportional delays between messages (50ms per character, capped at 3 seconds)
**Rejected**: Sending all messages instantly

**Why**: When a real human sends three WhatsApp messages in a row, there are 1-3 second gaps between them as they type. Instant delivery of multiple messages is the most obvious bot tell. The delay formula (`min(len(msg) * 0.05, 3.0)`) approximates realistic typing speed — a short "va perfecto" gets ~0.5s delay, a longer explanation gets the full 3s cap.

**Tradeoff acknowledged**: Adds total response time. A 3-message reply takes ~6 seconds to fully deliver instead of <1 second. But the UX improvement is dramatic — it transforms "clearly a bot" into "someone typing quickly."

### 7.9 Background tasks (FastAPI) vs. task queue (Celery)

**Chose**: FastAPI's built-in `BackgroundTasks`
**Rejected**: Celery + Redis, or Supabase Edge Functions

**Why**: For MVP, BackgroundTasks is zero-infrastructure. No Redis to run, no worker processes to manage, no serialization concerns. The task (`handle_message`) runs in the same process as the web server.

**Tradeoff acknowledged**: This doesn't scale. If the FastAPI process crashes mid-processing, the task is lost. There's no retry mechanism, no dead letter queue, no concurrency control. For production at scale, this must be replaced with Celery + Redis or a similar job queue. The voice processing pipeline is already written as a standalone async function, making the migration straightforward.

### 7.10 FAQ keyword matching vs. NLP intent detection

**Chose**: Simple keyword matching (`if "cuanto" in text_lower`)
**Rejected**: Running user text through an NLP model or LLM to detect intent

**Why**: The FAQ surface area is tiny — 11 keywords covering 6 topics (amounts, interest, requirements, speed, security, how it works). Keyword matching handles this with zero latency, zero cost, and 100% predictability. An LLM call to classify "cuanto me prestan?" would cost $0.01 and take 1-2 seconds for a problem that a dictionary lookup solves in microseconds.

**Tradeoff acknowledged**: Won't catch paraphrases like "y esto es de fiar?" (slang for "is this trustworthy?"). If FAQ coverage becomes a real problem, we can add a small classification model or expand the keyword dictionary. Right now it's not a bottleneck — the bot's primary job is getting the voice note, not being a customer support agent.

---

## 8. Database design rationale

### 5 tables, not 2

We could have stored everything in a single `applications` table with JSON blobs. We didn't, because:

- **users** is separate from **conversations** because the same person might apply twice (different conversation, same user)
- **messages** logs both directions (inbound + outbound) for every conversation, creating a full audit trail and enabling conversation analytics
- **voice_notes** is separate from **messages** because it tracks a processing pipeline (downloading → transcribing → analyzing → completed/failed) with provider-specific metadata (transcription confidence, duration, provider name)
- **loan_applications** is separate from **voice_notes** because the extracted data has its own lifecycle (pending_review → approved → disbursed) independent of the audio processing

### Audit trail

The `ai_raw_response` JSONB column on `loan_applications` stores the complete AI response. If a loan is disputed, we can prove exactly what the AI extracted and from what transcript. The `ai_provider`, `ai_model`, and `ai_confidence_score` fields track which model made the decision and how confident it was.

### Processing status pipeline

The `voice_notes.processing_status` column uses a CHECK constraint to enforce valid states: `pending → downloading → transcribing → analyzing → completed | failed`. Each step updates this field, so if the pipeline crashes, we know exactly where it died. The `error_message` field captures the exception.

### Row Level Security

RLS is enabled on all tables. Currently only the service role (backend) has access. When we build a dashboard for loan officers, we can add user-level policies without restructuring.

### Auto-updated timestamps

A PostgreSQL trigger (`update_updated_at()`) automatically sets `updated_at = NOW()` on every UPDATE for all tables that have that column. No application code needed.

---

## 9. What's not built yet (known gaps)

| Gap | Impact | Effort |
|-----|--------|--------|
| Idle timeout cron job | Users who never send a voice note won't get reminded after 30 min | Medium — need a scheduled task to query stale conversations and send reminders |
| Twilio signature validation in production | Webhook is open to spoofing in non-dev environments | Low — the validation code exists but is bypassed when `APP_ENV=development` |
| Concurrent message handling | If a user sends two messages before the first finishes processing, race condition on conversation state | Medium — need advisory locks or optimistic concurrency |
| Voice note duration check | A 3-second voice note probably won't contain enough info | Low — check `duration_seconds` after transcription, prompt for more detail |
| Transcription confidence threshold | Low-confidence transcripts get analyzed anyway | Low — add a check after transcription, re-prompt if confidence < 0.5 |
| Meta Conversions API integration | CTWA click IDs are stored but not sent back to Meta for ad optimization | Medium — requires Meta Business SDK setup |
| Dashboard for loan officers | No way to review applications except querying Supabase directly | High — separate frontend project |
| Tests | No test files written yet | Medium — unit tests for handlers and scripts, integration tests for the pipeline |

---

## 10. How to verify it works

1. Copy `.env.example` → `.env`, fill in API keys
2. Run `scripts/setup_supabase.sql` in Supabase SQL editor
3. Create a `voice-notes` storage bucket in Supabase
4. `pip install -r requirements.txt`
5. `uvicorn app.main:app --reload`
6. `ngrok http 8000`
7. Set Twilio sandbox webhook → `https://your-ngrok.ngrok.io/api/webhook/incoming`
8. Send a WhatsApp message → verify greeting
9. Reply → verify voice note prompt (2-3 separate messages with typing delays)
10. Send a voice note → verify acknowledgment + processing + confirmation
11. Check Supabase: `users`, `conversations`, `messages`, `voice_notes`, `loan_applications` tables should all have data
12. Check Supabase Storage: audio file at `voice-notes/{user_id}/{voice_note_id}.ogg`
