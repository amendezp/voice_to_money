from pydantic import BaseModel
from typing import Optional


class TwilioInboundMessage(BaseModel):
    message_sid: str
    from_number: str  # "whatsapp:+5215512345678"
    to_number: str
    body: str = ""
    num_media: int = 0
    profile_name: str = ""
    wa_id: str = ""
    media_url: Optional[str] = None
    media_content_type: Optional[str] = None
    # Click-to-WhatsApp referral fields
    referral_ctwa_clid: Optional[str] = None
    referral_source_id: Optional[str] = None
    referral_headline: Optional[str] = None
    referral_body: Optional[str] = None

    @property
    def phone_number(self) -> str:
        return self.from_number.replace("whatsapp:", "").strip()

    @property
    def has_media(self) -> bool:
        return self.num_media > 0 and self.media_url is not None

    @property
    def has_voice_note(self) -> bool:
        return (
            self.has_media
            and self.media_content_type is not None
            and self.media_content_type.startswith("audio/")
        )

    @property
    def is_from_ad(self) -> bool:
        return self.referral_ctwa_clid is not None
