# Aneva

WhatsApp chatbot that receives leads from Click-to-WhatsApp ads, has a brief human-sounding conversation in Spanish, and collects a 1-2 minute voice note loan application. The voice note is transcribed, analyzed by AI, and structured into a loan application — no forms, no apps, no paperwork.

## Stack

FastAPI &middot; Twilio WhatsApp API &middot; Supabase (Postgres + Storage) &middot; Deepgram Nova-3 &middot; OpenAI GPT-4o

## Prerequisites

| What | Why |
|------|-----|
| Python 3.12+ | Runtime |
| [Twilio account](https://www.twilio.com/try-twilio) | WhatsApp messaging (sandbox works for testing) |
| [Supabase project](https://supabase.com/dashboard) | Database + voice note file storage (free tier works) |
| [Deepgram API key](https://console.deepgram.com/) | Spanish transcription |
| [OpenAI API key](https://platform.openai.com/api-keys) | AI loan data extraction |
| [ngrok](https://ngrok.com/) | Expose local server for Twilio webhooks |
| Anthropic API key *(optional)* | Fallback for AI extraction |

## Quick start

```bash
# 1. Clone and set up Python env
git clone <repo-url> && cd voice_to_money
python -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env with your API keys (see below)
```

### Set up Supabase

1. Open your Supabase project's **SQL Editor**
2. Paste the contents of `scripts/setup_supabase.sql` and run it — this creates all 5 tables, indexes, and RLS policies
3. Go to **Storage** and create a bucket named `voice-notes`

### Fill in `.env`

```bash
# Required
TWILIO_ACCOUNT_SID=ACxxxxx          # Twilio Console → Account SID
TWILIO_AUTH_TOKEN=xxxxx             # Twilio Console → Auth Token
TWILIO_WHATSAPP_NUMBER=whatsapp:+14155238886  # Sandbox number

SUPABASE_URL=https://xxx.supabase.co   # Supabase → Settings → API
SUPABASE_SERVICE_KEY=eyJ...            # Supabase → Settings → API → service_role key

DEEPGRAM_API_KEY=xxxxx              # Deepgram Console
OPENAI_API_KEY=sk-xxxxx             # OpenAI Platform

# Optional
ANTHROPIC_API_KEY=sk-ant-xxxxx      # Only if using Claude as fallback
```

### Run it

```bash
# Terminal 1 — start the server
uvicorn app.main:app --reload

# Terminal 2 — expose to internet
ngrok http 8000
```

Copy the ngrok HTTPS URL (e.g. `https://abc123.ngrok.io`).

### Connect Twilio

1. Go to [Twilio WhatsApp Sandbox](https://console.twilio.com/us1/develop/sms/try-it-out/whatsapp-learn)
2. Set **"When a message comes in"** webhook to: `https://<your-ngrok>.ngrok.io/api/webhook/incoming`
3. Method: **POST**

## Test the bot

1. Send a WhatsApp message to your Twilio sandbox number
2. You should get a casual greeting back using your name
3. Reply with anything ("si", "como funciona") — you'll get 3 messages with typing delays asking for a voice note
4. Send a voice note (1-2 min) — you'll get an instant "listo ya me llego!" then a confirmation ~15-20s later with the extracted data

### Verify in Supabase

Check these tables have data:
- `users` — your phone number and WhatsApp profile
- `conversations` — state should be `COMPLETED`
- `messages` — full message log (both directions)
- `voice_notes` — processing_status should be `completed`
- `loan_applications` — extracted name, amount, purpose, etc.

Check Storage:
- `voice-notes/{user_id}/{voice_note_id}.ogg` — your audio file

## Project structure

```
app/
  main.py                          # FastAPI entry point
  config.py                        # Env vars via Pydantic settings
  api/routes/
    webhook.py                     # Twilio POST webhook
    health.py                      # Health check
  schemas/
    twilio.py                      # Inbound message model
    loan.py                        # Extracted loan data model
  conversation/
    states.py                      # 9-state enum
    scripts.py                     # All Spanish text (randomized variants)
    handlers.py                    # Per-state message handlers
  services/
    conversation_engine.py         # Central orchestrator
    twilio_service.py              # Outbound messaging with typing delays
    voice_processor.py             # 6-step voice pipeline
    transcription.py               # Deepgram / Whisper
    ai_analyzer.py                 # GPT-4o / Claude extraction
    supabase_client.py             # DB client singleton
  utils/
    phone.py                       # Phone number parsing
scripts/
  setup_supabase.sql               # Full DB schema
docs/
  PRD.md                           # Product requirements + decision log
  architecture-plan.md             # Architecture with Mermaid diagrams
  mockups/whatsapp-journey.html    # Interactive WhatsApp UI mockups
```

## Docs

- **[PRD](docs/PRD.md)** — what we built, why, 10 tradeoff decisions, known gaps
- **[Architecture](docs/architecture-plan.md)** — system design with Mermaid diagrams
- **[Mockups](docs/mockups/whatsapp-journey.html)** — open in a browser to see every WhatsApp screen in the journey

## Environment variables reference

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `APP_ENV` | no | `development` | `development` skips Twilio signature validation |
| `APP_DEBUG` | no | `true` | Verbose logging |
| `APP_BASE_URL` | no | — | Your public URL (ngrok) |
| `TWILIO_ACCOUNT_SID` | yes | — | Twilio Account SID |
| `TWILIO_AUTH_TOKEN` | yes | — | Twilio Auth Token |
| `TWILIO_WHATSAPP_NUMBER` | yes | — | `whatsapp:+1234567890` format |
| `SUPABASE_URL` | yes | — | Supabase project URL |
| `SUPABASE_SERVICE_KEY` | yes | — | Supabase service role key |
| `SUPABASE_STORAGE_BUCKET` | no | `voice-notes` | Storage bucket name |
| `TRANSCRIPTION_PROVIDER` | no | `deepgram` | `deepgram` or `whisper` |
| `DEEPGRAM_API_KEY` | yes* | — | *Required if using Deepgram |
| `OPENAI_API_KEY` | yes | — | For GPT-4o extraction (and Whisper if used) |
| `AI_ANALYSIS_PROVIDER` | no | `openai` | `openai` or `anthropic` |
| `ANTHROPIC_API_KEY` | no | — | Required only if using Anthropic fallback |
| `IDLE_TIMEOUT_MINUTES` | no | `30` | Minutes before idle reminder |
| `MAX_VOICE_NOTE_SIZE_MB` | no | `16` | Max voice note file size |
