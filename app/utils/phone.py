def clean_phone_number(raw: str) -> str:
    """Extract clean E.164 phone number from Twilio's 'whatsapp:+5215512345678' format."""
    return raw.replace("whatsapp:", "").strip()


def get_country_code(phone: str) -> str:
    """Extract country code from E.164 phone number. Basic heuristic."""
    phone = phone.lstrip("+")
    # Mexico
    if phone.startswith("52"):
        return "MX"
    # Colombia
    if phone.startswith("57"):
        return "CO"
    # Argentina
    if phone.startswith("54"):
        return "AR"
    # Peru
    if phone.startswith("51"):
        return "PE"
    # Chile
    if phone.startswith("56"):
        return "CL"
    # US/Canada
    if phone.startswith("1"):
        return "US"
    return "XX"


def get_first_name(profile_name: str) -> str:
    """Extract first name from WhatsApp profile name."""
    if not profile_name:
        return ""
    return profile_name.strip().split()[0]
