import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone

import httpx

from app.config import settings
from app.schemas.twilio import TwilioInboundMessage
from app.services import ai_analyzer, transcription
from app.services.supabase_client import get_supabase

logger = logging.getLogger(__name__)


@dataclass
class VoiceProcessingResult:
    success: bool
    transcript: str = ""
    loan_data: dict | None = None
    voice_note_id: str = ""
    error: str = ""


async def process_voice_note(
    user: dict, conversation: dict, inbound: TwilioInboundMessage
) -> VoiceProcessingResult:
    """Full pipeline: download → store → transcribe → analyze → persist."""
    supabase = get_supabase()
    voice_note_id = None

    try:
        # STEP 1: Create voice_note record
        vn_result = supabase.table("voice_notes").insert({
            "message_id": _get_latest_message_id(supabase, conversation["id"]),
            "conversation_id": conversation["id"],
            "user_id": user["id"],
            "storage_path": "",  # will update
            "original_url": inbound.media_url,
            "mime_type": inbound.media_content_type or "audio/ogg",
            "processing_status": "downloading",
        }).execute()
        voice_note = vn_result.data[0]
        voice_note_id = voice_note["id"]

        # STEP 2: Download audio from Twilio
        logger.info(f"Downloading voice note from {inbound.media_url}")
        audio_bytes = await _download_audio(inbound.media_url)

        # STEP 3: Upload to Supabase Storage
        storage_path = f"{user['id']}/{voice_note_id}.ogg"
        supabase.storage.from_(settings.supabase_storage_bucket).upload(
            path=storage_path,
            file=audio_bytes,
            file_options={"content-type": inbound.media_content_type or "audio/ogg"},
        )
        supabase.table("voice_notes").update({
            "storage_path": storage_path,
            "file_size_bytes": len(audio_bytes),
            "processing_status": "transcribing",
        }).eq("id", voice_note_id).execute()
        logger.info(f"Uploaded voice note to storage: {storage_path}")

        # STEP 4: Transcribe
        transcript_result = await transcription.transcribe(
            audio_bytes,
            mime_type=inbound.media_content_type or "audio/ogg",
            language="es",
        )
        supabase.table("voice_notes").update({
            "transcription_text": transcript_result.text,
            "transcription_provider": transcript_result.provider,
            "transcription_confidence": transcript_result.confidence,
            "transcription_language": transcript_result.language,
            "duration_seconds": transcript_result.duration,
            "transcribed_at": datetime.now(timezone.utc).isoformat(),
            "processing_status": "analyzing",
        }).eq("id", voice_note_id).execute()
        logger.info(f"Transcribed: {len(transcript_result.text)} chars, {transcript_result.duration:.1f}s")

        # STEP 5: AI Analysis
        loan_data = await ai_analyzer.extract_loan_data(transcript_result.text)
        supabase.table("voice_notes").update({
            "processing_status": "completed",
        }).eq("id", voice_note_id).execute()

        # STEP 6: Create loan_application record
        loan_dict = loan_data.model_dump()
        supabase.table("loan_applications").insert({
            "user_id": user["id"],
            "conversation_id": conversation["id"],
            "voice_note_id": voice_note_id,
            "applicant_name": loan_dict.get("applicant_name"),
            "occupation": loan_dict.get("occupation"),
            "occupation_detail": loan_dict.get("occupation_detail"),
            "amount_requested": loan_dict.get("amount_requested"),
            "amount_currency": loan_dict.get("amount_currency", "MXN"),
            "loan_purpose": loan_dict.get("loan_purpose"),
            "loan_purpose_category": loan_dict.get("loan_purpose_category"),
            "repayment_plan": loan_dict.get("repayment_plan"),
            "repayment_period_days": loan_dict.get("repayment_period_days"),
            "monthly_income_estimate": loan_dict.get("monthly_income_estimate"),
            "ai_provider": settings.ai_analysis_provider,
            "ai_model": "gpt-4o" if settings.ai_analysis_provider == "openai" else "claude-sonnet-4-20250514",
            "ai_raw_response": loan_dict,
            "ai_confidence_score": loan_dict.get("confidence_score", 0),
            "ai_flags": loan_dict.get("flags", []),
            "missing_fields": loan_dict.get("missing_fields", []),
            "status": "info_incomplete" if loan_dict.get("missing_fields") else "pending_review",
        }).execute()
        logger.info(f"Loan application created for user {user['id']}")

        return VoiceProcessingResult(
            success=True,
            transcript=transcript_result.text,
            loan_data=loan_dict,
            voice_note_id=voice_note_id,
        )

    except Exception as e:
        logger.error(f"Voice processing failed: {e}", exc_info=True)
        if voice_note_id:
            supabase.table("voice_notes").update({
                "processing_status": "failed",
                "error_message": str(e),
            }).eq("id", voice_note_id).execute()
        return VoiceProcessingResult(success=False, error=str(e))


async def _download_audio(media_url: str) -> bytes:
    """Download audio file from Twilio's hosted URL."""
    async with httpx.AsyncClient(follow_redirects=True) as client:
        response = await client.get(
            media_url,
            auth=(settings.twilio_account_sid, settings.twilio_auth_token),
        )
        response.raise_for_status()
        return response.content


def _get_latest_message_id(supabase, conversation_id: str) -> str:
    """Get the most recent inbound message ID for this conversation."""
    result = (
        supabase.table("messages")
        .select("id")
        .eq("conversation_id", conversation_id)
        .eq("direction", "inbound")
        .order("timestamp", desc=True)
        .limit(1)
        .execute()
    )
    if result.data:
        return result.data[0]["id"]
    raise ValueError(f"No inbound message found for conversation {conversation_id}")
