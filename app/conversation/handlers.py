import logging
import random

from app.conversation import scripts
from app.conversation.states import ConversationState
from app.schemas.twilio import TwilioInboundMessage
from app.utils.phone import get_first_name

logger = logging.getLogger(__name__)


async def handle_greeting(
    user: dict, conversation: dict, inbound: TwilioInboundMessage
) -> tuple[ConversationState, list[str]]:
    """First contact. User just messaged us."""
    name = get_first_name(user.get("profile_name", ""))

    # If they already sent a voice note on first message (rare but possible)
    if inbound.has_voice_note:
        return ConversationState.PROCESSING_VOICE, []

    greeting = random.choice(scripts.GREETINGS).format(name=name)
    return ConversationState.GREETING_SENT, [greeting]


async def handle_greeting_reply(
    user: dict, conversation: dict, inbound: TwilioInboundMessage
) -> tuple[ConversationState, list[str]]:
    """User replied to our greeting. Pivot to voice note ask."""
    # If they sent a voice note already
    if inbound.has_voice_note:
        return ConversationState.PROCESSING_VOICE, []

    name = get_first_name(user.get("profile_name", ""))
    replies = scripts.build_intro_to_voice_prompt(name)
    return ConversationState.WAITING_VOICE_NOTE, replies


async def handle_waiting_voice(
    user: dict, conversation: dict, inbound: TwilioInboundMessage
) -> tuple[ConversationState, list[str]]:
    """We're waiting for a voice note. Handle what they actually sent."""

    # They sent a voice note
    if inbound.has_voice_note:
        return ConversationState.PROCESSING_VOICE, []

    # They sent non-audio media (image, document, etc.)
    if inbound.has_media and not inbound.has_voice_note:
        return ConversationState.WAITING_VOICE_NOTE, [random.choice(scripts.WRONG_MEDIA)]

    # They sent text — check if it's a question we can answer
    if inbound.body:
        faq_answer = scripts.find_faq_answer(inbound.body)
        if faq_answer:
            redirect = random.choice(scripts.REDIRECT_TO_VOICE)
            return ConversationState.WAITING_VOICE_NOTE, [faq_answer, redirect]

        # Not a recognized question — nudge toward voice note
        return ConversationState.WAITING_VOICE_NOTE, [random.choice(scripts.VOICE_ENCOURAGEMENT)]

    # Empty message or unknown — gentle nudge
    return ConversationState.WAITING_VOICE_NOTE, [random.choice(scripts.VOICE_ENCOURAGEMENT)]


async def handle_idle_reply(
    user: dict, conversation: dict, inbound: TwilioInboundMessage
) -> tuple[ConversationState, list[str]]:
    """User replied after an idle reminder."""
    if inbound.has_voice_note:
        return ConversationState.PROCESSING_VOICE, []

    # Treat like waiting_voice
    return await handle_waiting_voice(user, conversation, inbound)


async def handle_completed(
    user: dict, conversation: dict, inbound: TwilioInboundMessage
) -> tuple[ConversationState, list[str]]:
    """User messages after their application is complete."""
    name = get_first_name(user.get("profile_name", ""))
    return ConversationState.COMPLETED, [
        f"hey {name}! tu solicitud ya esta en proceso, en breve te contacta alguien del equipo 👍"
    ]
