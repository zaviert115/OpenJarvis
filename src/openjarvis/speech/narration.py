"""Shape agent replies into text that sounds natural when spoken aloud."""

from __future__ import annotations

import re

_TRAILER = " More details are in the chat."


def shape_for_speech(text: str, max_chars: int = 600) -> str:
    """Convert a markdown-ish agent reply into speakable text.

    Drops code blocks, strips markdown syntax, reduces file paths to their
    basenames, and caps length on a sentence boundary.
    """
    if not text:
        return ""

    out = text

    # Fenced code blocks -> short placeholder
    out = re.sub(r"```.*?```", " code omitted. ", out, flags=re.DOTALL)
    # Inline code: keep the contents, drop the backticks
    out = re.sub(r"`([^`]*)`", r"\1", out)
    # Markdown links: keep the link text
    out = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", out)
    # Headers, blockquotes, list markers at line start
    out = re.sub(r"^[ \t]*(#{1,6}|>+|[-*+]|\d+[.)])\s+", "", out, flags=re.MULTILINE)
    # Bold/italic markers
    out = re.sub(r"(\*{1,3}|_{1,3})(\S(?:.*?\S)?)\1", r"\2", out)
    # Tables: drop separator rows, turn pipes into commas
    out = re.sub(r"^[ \t]*\|?[-:| ]+\|[-:| ]*$", "", out, flags=re.MULTILINE)
    out = re.sub(r"\s*\|\s*", ", ", out)
    # File paths -> basename (require a slash and an extension-ish tail)
    out = re.sub(
        r"(?:~|\.{1,2})?/(?:[\w.@-]+/)*([\w.@-]+)",
        r"\1",
        out,
    )
    # Collapse whitespace
    out = re.sub(r"[ \t]+", " ", out)
    out = re.sub(r"\s*\n+\s*", " ", out).strip()

    if len(out) <= max_chars:
        return out

    # Cut on a sentence boundary within the cap
    cut = out[:max_chars]
    boundary = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if boundary > max_chars // 3:
        cut = cut[: boundary + 1]
    else:
        cut = cut.rstrip() + "."
    return cut + _TRAILER


__all__ = ["shape_for_speech"]
