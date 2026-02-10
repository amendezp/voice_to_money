import logging
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Request
from fastapi.responses import Response
from twilio.request_validator import RequestValidator
from twilio.twiml.messaging_response import MessagingResponse

from app.config import settings
from app.schemas.twilio import TwilioInboundMessage
from app.services.conversation_engine import handle_message

logger = logging.getLogger(__name__)

router = APIRouter()


def _validate_twilio_signature(url: str, params: dict, signature: str) -> bool:
    """Validate that the request genuinely comes from Twilio."""
    if settings.app_env == "development":
        return True  # Skip validation in dev
    validator = RequestValidator(settings.twilio_auth_token)
    return validator.validate(url, params, signature)


@router.post("/webhook/incoming")
async def handle_incoming_message(
    background_tasks: BackgroundTasks,
    request: Request,
    MessageSid: str = Form(...),
    From: str = Form(...),
    To: str = Form(...),
    Body: str = Form(default=""),
    NumMedia: int = Form(default=0),
    ProfileName: str = Form(default=""),
    WaId: str = Form(default=""),
    # Media fields
    MediaUrl0: Optional[str] = Form(default=None),
    MediaContentType0: Optional[str] = Form(default=None),
    # Click-to-WhatsApp referral fields
    ReferralCtwaClid: Optional[str] = Form(default=None),
    ReferralSourceId: Optional[str] = Form(default=None),
    ReferralHeadline: Optional[str] = Form(default=None),
    ReferralBody: Optional[str] = Form(default=None),
):
    """
    Twilio webhook for incoming WhatsApp messages.
    Returns empty TwiML immediately, processes in background.
    """
    # Validate Twilio signature
    form_data = await request.form()
    signature = request.headers.get("X-Twilio-Signature", "")
    if not _validate_twilio_signature(str(request.url), dict(form_data), signature):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")

    inbound = TwilioInboundMessage(
        message_sid=MessageSid,
        from_number=From,
        to_number=To,
        body=Body.strip(),
        num_media=NumMedia,
        profile_name=ProfileName,
        wa_id=WaId,
        media_url=MediaUrl0,
        media_content_type=MediaContentType0,
        referral_ctwa_clid=ReferralCtwaClid,
        referral_source_id=ReferralSourceId,
        referral_headline=ReferralHeadline,
        referral_body=ReferralBody,
    )

    logger.info(
        f"Incoming message from {inbound.phone_number}: "
        f"type={'voice' if inbound.has_voice_note else 'text'}, "
        f"body='{inbound.body[:50]}'"
    )

    # Process in background to return 200 to Twilio quickly
    background_tasks.add_task(handle_message, inbound)

    return Response(content=str(MessagingResponse()), media_type="application/xml")
