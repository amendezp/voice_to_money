import io
import logging
from dataclasses import dataclass

from app.config import settings

logger = logging.getLogger(__name__)


@dataclass
class TranscriptResult:
    text: str
    provider: str
    confidence: float
    language: str
    duration: float  # seconds


async def transcribe(
    audio_bytes: bytes, mime_type: str = "audio/ogg", language: str = "es"
) -> TranscriptResult:
    """Transcribe audio bytes. Routes to Deepgram or Whisper based on config."""
    if settings.transcription_provider == "deepgram":
        return await _transcribe_deepgram(audio_bytes, mime_type, language)
    return await _transcribe_whisper(audio_bytes, mime_type, language)


async def _transcribe_deepgram(
    audio_bytes: bytes, mime_type: str, language: str
) -> TranscriptResult:
    from deepgram import DeepgramClient, PrerecordedOptions

    client = DeepgramClient(settings.deepgram_api_key)
    options = PrerecordedOptions(
        model="nova-3",
        language=language,
        smart_format=True,
        punctuate=True,
    )
    source = {"buffer": audio_bytes, "mimetype": mime_type}
    response = client.listen.rest.v("1").transcribe_file(source, options)

    channel = response.results.channels[0]
    alternative = channel.alternatives[0]

    logger.info(
        f"Deepgram transcription: {len(alternative.transcript)} chars, "
        f"confidence={alternative.confidence:.2f}, "
        f"duration={response.metadata.duration:.1f}s"
    )

    return TranscriptResult(
        text=alternative.transcript,
        provider="deepgram",
        confidence=alternative.confidence,
        language=language,
        duration=response.metadata.duration,
    )


async def _transcribe_whisper(
    audio_bytes: bytes, mime_type: str, language: str
) -> TranscriptResult:
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)

    ext = "ogg" if "ogg" in mime_type else "mp3"
    audio_file = io.BytesIO(audio_bytes)
    audio_file.name = f"voice_note.{ext}"

    response = client.audio.transcriptions.create(
        model="whisper-1",
        file=audio_file,
        language="es",
        response_format="verbose_json",
    )

    logger.info(
        f"Whisper transcription: {len(response.text)} chars, "
        f"duration={response.duration:.1f}s"
    )

    return TranscriptResult(
        text=response.text,
        provider="whisper",
        confidence=0.0,
        language=response.language,
        duration=response.duration,
    )
