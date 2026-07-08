"""Auto-discover available text-to-speech backends."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from openjarvis.core.config import JarvisConfig
    from openjarvis.speech.tts import TTSBackend

# Priority order: local first, then cloud
DISCOVERY_ORDER = [
    "supertonic",
    "kokoro",
    "cartesia",
    "openai_tts",
]


def _create_backend(
    key: str,
    config: "JarvisConfig",
) -> Optional["TTSBackend"]:
    """Try to instantiate a TTS backend by registry key."""
    from openjarvis.core.registry import TTSRegistry

    if not TTSRegistry.contains(key):
        return None

    try:
        backend_cls = TTSRegistry.get(key)

        if key == "supertonic":
            backend = backend_cls(
                base_url=config.speech.tts_url,
                voice=config.speech.tts_voice or "M3",
                speed=config.speech.tts_speed,
            )
            # Local daemon may simply not be running
            if not backend.health():
                return None
            return backend
        elif key == "cartesia":
            if not os.environ.get("CARTESIA_API_KEY", ""):
                return None
            return backend_cls()
        elif key == "openai_tts":
            if not os.environ.get("OPENAI_API_KEY", ""):
                return None
            return backend_cls()
        else:
            backend = backend_cls()
            if not backend.health():
                return None
            return backend
    except Exception:
        return None


def get_tts_backend(config: "JarvisConfig") -> Optional["TTSBackend"]:
    """Resolve the TTS backend from config.

    If ``config.speech.tts_backend`` is ``"auto"``, tries backends in
    priority order and returns the first healthy one.
    """
    # Trigger registration of built-in backends
    import openjarvis.speech  # noqa: F401

    backend_key = config.speech.tts_backend

    if backend_key != "auto":
        return _create_backend(backend_key, config)

    for key in DISCOVERY_ORDER:
        backend = _create_backend(key, config)
        if backend is not None:
            return backend

    return None
