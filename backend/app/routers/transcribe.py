"""Voice-answer transcription (TODO step 5).

Accepts a short audio recording from the browser MediaRecorder, sends it
to the configured provider (OpenAI Whisper / Gemini) via app.llm, and
returns the transcript. The audio is processed in memory only — it is
never stored. Typing answers remains fully available as the fallback,
including in mock mode (no API key), where this endpoint returns 503.
"""

from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from .. import llm
from ..models import User
from ..schemas import TranscribeResponse
from ..security import get_current_user

router = APIRouter(tags=["transcribe"])

MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB

# Extension -> canonical MIME type sent to the provider. Browsers record
# webm/opus (Chrome/Edge/Firefox) or mp4/aac (Safari); the rest cover
# uploaded clips and other recorders.
ALLOWED_AUDIO: dict[str, str] = {
    ".webm": "audio/webm",
    ".mp4": "audio/mp4",
    ".m4a": "audio/mp4",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
}
ALLOWED_CONTENT_TYPES = {
    "audio/webm",
    "audio/mp4",
    "audio/x-m4a",
    "audio/m4a",
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/mpeg",
    "audio/mp3",
    "audio/ogg",
    # Some browsers/OSes send a generic type for recorded blobs; the
    # extension check below still applies.
    "application/octet-stream",
}


@router.post("/transcribe", response_model=TranscribeResponse)
async def transcribe(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    filename = file.filename or "recording.webm"
    extension = Path(filename).suffix.lower()
    # MediaRecorder types look like "audio/webm;codecs=opus" — compare the
    # base type only.
    content_type = (file.content_type or "").split(";")[0].strip().lower()

    if extension not in ALLOWED_AUDIO or (
        content_type and content_type not in ALLOWED_CONTENT_TYPES
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Unsupported audio format. Please record in the browser or "
                "upload a webm, mp4/m4a, wav, mp3 or ogg file."
            ),
        )

    # Read at most one byte past the limit so oversize uploads are rejected
    # without loading an unbounded file into memory.
    content = await file.read(MAX_AUDIO_BYTES + 1)
    if len(content) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Audio recording must be 10 MB or smaller",
        )
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="That recording was empty — please record again.",
        )

    try:
        text = llm.transcribe_audio(
            content, filename=filename, mime_type=ALLOWED_AUDIO[extension]
        )
    except llm.TranscriptionUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        )
    except llm.TranscriptionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        )
    return TranscribeResponse(text=text)
