import random


# -------------------------------------------------------------------
# GREETINGS (first message when user arrives from ad)
# -------------------------------------------------------------------
GREETINGS = [
    "hey {name}! que tal, vi que te interesa un microcredito rapido, me cuentas?",
    "hola {name}! que onda, te interesa info sobre un microcredito? yo te ayudo",
    "que tal {name}! vi tu mensaje, estoy aqui para ayudarte con tu microcredito",
    "hey {name} que onda! me llego tu mensaje, cuentame que necesitas",
    "hola {name}! buena onda que escribiste, cuentame en que te puedo ayudar",
]


# -------------------------------------------------------------------
# INTRO TO VOICE NOTE PROMPT
# Sent as 2-3 separate short messages to feel like real texting
# -------------------------------------------------------------------
def build_intro_to_voice_prompt(name: str) -> list[str]:
    flows = [
        [
            "perfecto {name}, mira te explico rapidito",
            "para darte tu microcredito lo mas rapido posible necesito que me mandes una notita de voz",
            "de 1-2 minutos explicandome quien eres, a que te dedicas, cuanto dinero necesitas, para que lo quieres, y cuando piensas repagarlo. con eso tendras tu microcredito en minutos en tu cuenta 🎤",
        ],
        [
            "va perfecto, mira es super sencillo",
            "mandame una nota de voz de 1-2 min contandome: quien eres, a que te dedicas, cuanto necesitas, para que, y en cuanto lo devuelves",
            "con eso es todo y te resolvemos rapido 🎤",
        ],
        [
            "genial {name}, el proceso es bien facil",
            "solo necesito que me mandes un audio de 1-2 minutos explicandome: tu nombre, a que te dedicas, cuanto necesitas, para que lo usarias y en cuanto piensas pagarlo",
            "y listo con eso te damos tu credito super rapido 💪",
        ],
    ]
    chosen = random.choice(flows)
    return [msg.format(name=name) for msg in chosen]


# -------------------------------------------------------------------
# VOICE NOTE RECEIVED ACKNOWLEDGMENT
# -------------------------------------------------------------------
VOICE_RECEIVED_ACK = [
    "perfecto ya lo recibi! dame un momento que lo reviso",
    "listo ya me llego tu audio! dejame checarlo rapidito",
    "va recibido! ya lo estoy revisando, un momentito",
    "ahi va perfecto, ya tengo tu nota de voz, la estoy procesando",
]


# -------------------------------------------------------------------
# ENCOURAGEMENT TO SEND VOICE (when they send text instead)
# -------------------------------------------------------------------
VOICE_ENCOURAGEMENT = [
    "oye necesito que me lo mandes en una notita de voz para poder procesarlo rapido, dale al microfono y me cuentas todo ahi 🎤",
    "va mira mandamelo mejor en audio, es mucho mas facil y rapido para los dos, solo dale al mic",
    "te entiendo pero necesito un audio tuyo para avanzar, es el requisito, mandame una nota de voz porfa 🎤",
]


# -------------------------------------------------------------------
# REDIRECT TO VOICE NOTE (after answering a question)
# -------------------------------------------------------------------
REDIRECT_TO_VOICE = [
    "bueno entonces cuando quieras mandame tu nota de voz y arrancamos 🎤",
    "listo, cuando puedas me mandas el audio y procesamos tu solicitud",
    "va pues nada mas falta tu notita de voz y empezamos",
]


# -------------------------------------------------------------------
# FAQ RESPONSES
# -------------------------------------------------------------------
FAQ_RESPONSES = {
    "cuanto": "los montos van desde $500 hasta $50,000 pesos, dependiendo de tu perfil",
    "interes": "la tasa depende del monto y plazo, pero somos super competitivos, te lo detallo cuando procesemos tu solicitud",
    "tasa": "la tasa depende del monto y plazo, pero somos super competitivos, te lo detallo cuando procesemos tu solicitud",
    "requisitos": "solo necesito tu nota de voz explicandome quien eres y que necesitas, no pedimos buro ni aval",
    "requisito": "solo necesito tu nota de voz explicandome quien eres y que necesitas, no pedimos buro ni aval",
    "tiempo": "si me mandas la nota de voz ahorita, en minutos ya tienes respuesta",
    "rapido": "si me mandas la nota de voz ahorita, en minutos ya tienes respuesta",
    "seguro": "claro, somos una empresa regulada, tus datos estan protegidos",
    "confiable": "claro, somos una empresa regulada, tus datos estan protegidos",
    "como funciona": "es facil: me mandas un audio contandome sobre ti y lo que necesitas, lo analizamos, y si todo sale bien en minutos tienes tu lana en tu cuenta",
    "funciona": "es facil: me mandas un audio contandome sobre ti y lo que necesitas, lo analizamos, y si todo sale bien en minutos tienes tu lana en tu cuenta",
}


def find_faq_answer(text: str) -> str | None:
    """Try to match user text to an FAQ. Returns the answer or None."""
    text_lower = text.lower()
    for keyword, answer in FAQ_RESPONSES.items():
        if keyword in text_lower:
            return answer
    return None


# -------------------------------------------------------------------
# CONFIRMATION (after voice note processed)
# -------------------------------------------------------------------
def build_confirmation(name: str, loan_data: dict) -> list[str]:
    amount = loan_data.get("amount_requested")
    purpose = loan_data.get("loan_purpose")

    amount_str = f" de ${amount:,.0f}" if amount else ""
    purpose_str = f" para {purpose}" if purpose else ""

    confirmations = [
        [
            f"listo {name}! ya revise tu nota de voz",
            f"entonces buscas un credito{amount_str}{purpose_str}, ya quedo registrada tu solicitud",
            "en breve te contacta alguien de nuestro equipo para los detalles finales y la transferencia",
            "cualquier duda me escribes por aqui 💪",
        ],
        [
            f"perfecto {name} ya quedo todo",
            f"tu solicitud{amount_str} esta en proceso",
            "alguien del equipo te va a contactar en un ratito para cerrar los detalles",
            "gracias por la confianza! 🙌",
        ],
    ]
    return random.choice(confirmations)


# -------------------------------------------------------------------
# PROCESSING ERRORS
# -------------------------------------------------------------------
PROCESSING_ERROR = [
    "ups hubo un problemita con tu audio, me lo puedes mandar otra vez porfa?",
    "no se escucho bien tu nota de voz, me la mandas de nuevo?",
    "mmm no pude procesar bien el audio, intentalo otra vez porfa 🙏",
]


# -------------------------------------------------------------------
# IDLE REMINDERS
# -------------------------------------------------------------------
IDLE_REMINDERS = [
    "hey todo bien? si todavia te interesa el microcredito solo mandame la nota de voz y listo",
    "oye {name} por aqui sigo, cuando puedas mandame tu audio y arrancamos",
    "hola! se que luego uno se distrae, si quieres seguir con tu solicitud solo mandame un audio y ya 🎤",
]


# -------------------------------------------------------------------
# NON-AUDIO MEDIA (user sends image/document instead of voice)
# -------------------------------------------------------------------
WRONG_MEDIA = [
    "ey gracias pero necesito que sea una nota de voz, no foto ni documento, dale al microfono 🎤",
    "jaja no ese no es el formato, mandame un audio de voz porfa, dale al mic y cuentame todo ahi",
    "necesito un audio tuyo, no imagen ni archivo, presiona el microfono y me cuentas en 1-2 minutos",
]
