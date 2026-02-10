import json
import logging

from app.config import settings
from app.schemas.loan import ExtractedLoanData

logger = logging.getLogger(__name__)

EXTRACTION_PROMPT = """Eres un analista de microcreditos. Analiza la siguiente transcripcion de una nota de voz de WhatsApp donde una persona solicita un microcredito.

Extrae la siguiente informacion estructurada. Si algun dato no esta presente, dejalo como null. No inventes datos.

Transcripcion:
---
{transcript}
---

Responde UNICAMENTE con un JSON valido con estos campos:
{{
    "applicant_name": "nombre completo o null",
    "occupation": "ocupacion principal o null",
    "occupation_detail": "detalle adicional sobre su trabajo o null",
    "amount_requested": numero_decimal_o_null,
    "loan_purpose": "para que quiere el dinero o null",
    "loan_purpose_category": "negocio|emergencia|personal|educacion|salud|otro o null",
    "repayment_plan": "como piensa pagar o null",
    "repayment_period_days": numero_entero_o_null,
    "monthly_income_estimate": numero_decimal_o_null,
    "confidence_score": 0.0_a_1.0,
    "flags": ["lista de preocupaciones si las hay"],
    "missing_fields": ["campos que no se pudieron extraer"]
}}

Notas importantes:
- Los montos en Mexico son en pesos mexicanos (MXN) a menos que se indique otra moneda
- "Luca" = 1,000 MXN, "vara" = 1,000 MXN en algunos paises
- Si dicen "quinientos" sin especificar, asume que son pesos
- Pon atencion a coloquialismos mexicanos y latinoamericanos
- Si la persona habla de manera confusa o contradictoria, ponlo en flags
- Si no mencionan algo, ponlo en missing_fields"""


async def extract_loan_data(transcript: str) -> ExtractedLoanData:
    """Extract structured loan application data from a voice note transcript."""
    if settings.ai_analysis_provider == "openai":
        return await _extract_openai(transcript)
    return await _extract_anthropic(transcript)


async def _extract_openai(transcript: str) -> ExtractedLoanData:
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": "Eres un analista financiero experto en microcreditos en America Latina. Siempre respondes en JSON valido.",
            },
            {
                "role": "user",
                "content": EXTRACTION_PROMPT.format(transcript=transcript),
            },
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )

    raw_text = response.choices[0].message.content
    raw = json.loads(raw_text)

    logger.info(f"OpenAI extraction: confidence={raw.get('confidence_score', 0)}")

    return ExtractedLoanData(**raw)


async def _extract_anthropic(transcript: str) -> ExtractedLoanData:
    import anthropic

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        system="Eres un analista financiero experto en microcreditos en America Latina. Siempre respondes en JSON valido.",
        messages=[
            {
                "role": "user",
                "content": EXTRACTION_PROMPT.format(transcript=transcript),
            },
        ],
    )

    raw_text = response.content[0].text
    raw = json.loads(raw_text)

    logger.info(f"Anthropic extraction: confidence={raw.get('confidence_score', 0)}")

    return ExtractedLoanData(**raw)
