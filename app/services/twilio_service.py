import asyncio
import logging

from twilio.rest import Client

from app.config import settings

logger = logging.getLogger(__name__)

_client: Client | None = None


def _get_client() -> Client:
    global _client
    if _client is None:
        _client = Client(settings.twilio_account_sid, settings.twilio_auth_token)
    return _client


async def send_message(to_phone: str, body: str) -> str | None:
    """Send a WhatsApp message via Twilio REST API. Returns the message SID."""
    try:
        client = _get_client()
        message = client.messages.create(
            body=body,
            from_=settings.twilio_whatsapp_number,
            to=f"whatsapp:{to_phone}",
        )
        logger.info(f"Sent message to {to_phone}: {message.sid}")
        return message.sid
    except Exception as e:
        logger.error(f"Failed to send message to {to_phone}: {e}")
        return None


async def send_messages_with_delay(to_phone: str, messages: list[str]) -> list[str]:
    """
    Send multiple messages with small delays to simulate typing.
    Returns list of message SIDs.
    """
    sids = []
    for i, msg in enumerate(messages):
        if i > 0:
            # Simulate typing: ~50ms per char, capped at 3 seconds
            delay = min(len(msg) * 0.05, 3.0)
            await asyncio.sleep(delay)
        sid = await send_message(to_phone, msg)
        if sid:
            sids.append(sid)
    return sids
