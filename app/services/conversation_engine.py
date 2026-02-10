import logging
import random
from datetime import datetime, timezone

from app.conversation import handlers, scripts
from app.conversation.states import ConversationState
from app.schemas.twilio import TwilioInboundMessage
from app.services import twilio_service
from app.services.supabase_client import get_supabase
from app.utils.phone import clean_phone_number, get_country_code

logger = logging.getLogger(__name__)

# Map states to handler functions
STATE_HANDLERS = {
    ConversationState.GREETING: handlers.handle_greeting,
    ConversationState.GREETING_SENT: handlers.handle_greeting_reply,
    ConversationState.WAITING_VOICE_NOTE: handlers.handle_waiting_voice,
    ConversationState.IDLE_REMINDER: handlers.handle_idle_reply,
    ConversationState.COMPLETED: handlers.handle_completed,
}


async def handle_message(inbound: TwilioInboundMessage):
    """Main entry point: route an incoming message through the state machine."""
    supabase = get_supabase()
    phone = clean_phone_number(inbound.from_number)

    # 1. Get or create user
    user = await _get_or_create_user(supabase, inbound, phone)

    # 2. Get or create active conversation
    conversation = await _get_or_create_conversation(supabase, user["id"])

    # 3. Log inbound message
    message_type = "voice_note" if inbound.has_voice_note else "text"
    if inbound.has_media and not inbound.has_voice_note:
        message_type = "image"  # or document, simplified
    await _log_message(
        supabase, conversation["id"], inbound, direction="inbound", message_type=message_type
    )

    # 4. Route to state handler
    current_state = ConversationState(conversation["state"])
    handler = STATE_HANDLERS.get(current_state, handlers.handle_waiting_voice)
    new_state, replies = await handler(user, conversation, inbound)

    # 5. Handle voice note processing if needed
    if new_state == ConversationState.PROCESSING_VOICE:
        # Send acknowledgment immediately
        ack = random.choice(scripts.VOICE_RECEIVED_ACK)
        await twilio_service.send_message(phone, ack)
        await _log_outbound(supabase, conversation["id"], ack)

        # Process voice note
        from app.services.voice_processor import process_voice_note

        result = await process_voice_note(user, conversation, inbound)

        if result.success:
            from app.utils.phone import get_first_name

            name = get_first_name(user.get("profile_name", ""))
            replies = scripts.build_confirmation(name, result.loan_data or {})
            new_state = ConversationState.COMPLETED
        else:
            replies = [random.choice(scripts.PROCESSING_ERROR)]
            new_state = ConversationState.WAITING_VOICE_NOTE

    # 6. Send reply messages with typing delays
    if replies:
        await twilio_service.send_messages_with_delay(phone, replies)
        for reply in replies:
            await _log_outbound(supabase, conversation["id"], reply)

    # 7. Update conversation state
    await _update_state(supabase, conversation["id"], current_state, new_state)

    # 8. Update user last_active_at
    supabase.table("users").update(
        {"last_active_at": datetime.now(timezone.utc).isoformat()}
    ).eq("id", user["id"]).execute()


async def _get_or_create_user(supabase, inbound: TwilioInboundMessage, phone: str) -> dict:
    """Get existing user or create a new one."""
    result = supabase.table("users").select("*").eq("phone_number", phone).execute()

    if result.data:
        user = result.data[0]
        # Update ad attribution if this is from a new ad click
        if inbound.is_from_ad and not user.get("ctwa_click_id"):
            supabase.table("users").update({
                "ctwa_click_id": inbound.referral_ctwa_clid,
                "referral_ad_id": inbound.referral_source_id,
                "referral_headline": inbound.referral_headline,
                "campaign_source": "ctwa_ad",
            }).eq("id", user["id"]).execute()
        return user

    # Create new user
    new_user = {
        "phone_number": phone,
        "whatsapp_id": inbound.wa_id,
        "profile_name": inbound.profile_name,
        "country_code": get_country_code(phone),
        "campaign_source": "ctwa_ad" if inbound.is_from_ad else "organic",
        "ctwa_click_id": inbound.referral_ctwa_clid,
        "referral_ad_id": inbound.referral_source_id,
        "referral_headline": inbound.referral_headline,
    }
    result = supabase.table("users").insert(new_user).execute()
    return result.data[0]


async def _get_or_create_conversation(supabase, user_id: str) -> dict:
    """Get the active conversation or create a new one."""
    result = (
        supabase.table("conversations")
        .select("*")
        .eq("user_id", user_id)
        .eq("is_active", True)
        .execute()
    )

    if result.data:
        return result.data[0]

    # Create new conversation
    result = (
        supabase.table("conversations")
        .insert({"user_id": user_id, "state": ConversationState.GREETING.value})
        .execute()
    )
    return result.data[0]


async def _log_message(
    supabase, conversation_id: str, inbound: TwilioInboundMessage,
    direction: str, message_type: str
):
    """Log a message to the messages table."""
    supabase.table("messages").insert({
        "conversation_id": conversation_id,
        "direction": direction,
        "message_type": message_type,
        "body": inbound.body or None,
        "twilio_sid": inbound.message_sid,
        "media_url": inbound.media_url,
        "media_content_type": inbound.media_content_type,
        "profile_name": inbound.profile_name,
    }).execute()


async def _log_outbound(supabase, conversation_id: str, body: str):
    """Log an outbound message."""
    supabase.table("messages").insert({
        "conversation_id": conversation_id,
        "direction": "outbound",
        "message_type": "text",
        "body": body,
    }).execute()


async def _update_state(
    supabase, conversation_id: str,
    old_state: ConversationState, new_state: ConversationState
):
    """Update conversation state."""
    update = {
        "state": new_state.value,
        "previous_state": old_state.value,
    }
    if new_state in (ConversationState.COMPLETED, ConversationState.ABANDONED):
        update["is_active"] = False
        update["completed_at"] = datetime.now(timezone.utc).isoformat()

    supabase.table("conversations").update(update).eq("id", conversation_id).execute()
