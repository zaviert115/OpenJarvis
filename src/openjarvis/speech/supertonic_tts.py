"""Supertonic text-to-speech backend.

Talks to a locally running Supertonic HTTP daemon (default port 8765)
for fast on-device synthesis. No API key required.
"""

from __future__ import annotations

import os
from typing import List

import httpx

from openjarvis.core.registry import TTSRegistry
from openjarvis.speech.tts import TTSBackend, TTSResult

_DEFAULT_BASE_URL = "http://127.0.0.1:8765"
_VOICES = ["M1", "M2", "M3", "M4", "M5", "F1", "F2", "F3", "F4", "F5"]


@TTSRegistry.register("supertonic")
class SupertonicTTSBackend(TTSBackend):
    """Supertonic TTS backend — local daemon, sub-second latency."""

    backend_id = "supertonic"

    def __init__(
        self,
        *,
        base_url: str = "",
        voice: str = "M3",
        speed: float = 1.0,
    ) -> None:
        self._base_url = (
            base_url
            or os.environ.get("SUPERTONIC_URL", "")
            or _DEFAULT_BASE_URL
        ).rstrip("/")
        self._voice = voice
        self._speed = speed

    def synthesize(
        self,
        text: str,
        *,
        voice_id: str = "",
        speed: float = 1.0,
        output_format: str = "wav",
    ) -> TTSResult:
        voice = voice_id or self._voice
        resp = httpx.post(
            f"{self._base_url}/speak",
            json={
                "text": text,
                "voice": voice,
                "speed": speed if speed != 1.0 else self._speed,
            },
            timeout=60.0,
        )
        resp.raise_for_status()
        return TTSResult(
            audio=resp.content,
            format="wav",
            voice_id=voice,
            metadata={"backend": "supertonic", "url": self._base_url},
        )

    def available_voices(self) -> List[str]:
        return list(_VOICES)

    def health(self) -> bool:
        try:
            resp = httpx.get(f"{self._base_url}/ping", timeout=1.0)
            return resp.status_code == 200
        except Exception:
            return False
