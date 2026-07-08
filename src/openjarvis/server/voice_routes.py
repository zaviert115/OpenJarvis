"""Voice-loop routes: run Claude Code turns and manage the voice session."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from openjarvis.speech.narration import shape_for_speech

logger = logging.getLogger(__name__)

voice_router = APIRouter(prefix="/v1/claude", tags=["claude-voice"])


class ClaudeTurnRequest(BaseModel):
    text: str
    workspace: str | None = None
    new_session: bool = False


def _session_state(request: Request) -> dict:
    state = getattr(request.app.state, "claude_voice_session", None)
    if state is None:
        state = {"session_id": "", "workspace": "", "busy": False}
        request.app.state.claude_voice_session = state
        request.app.state.claude_voice_lock = asyncio.Lock()
    return state


@voice_router.post("/turn")
async def claude_turn(body: ClaudeTurnRequest, request: Request):
    """Run one Claude Code turn and return the reply plus speakable text."""
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="Missing 'text'")

    from openjarvis.agents.claude_code import ClaudeCodeAgent

    state = _session_state(request)
    lock: asyncio.Lock = request.app.state.claude_voice_lock
    if lock.locked():
        raise HTTPException(status_code=409, detail="A turn is already running")

    config = getattr(request.app.state, "config", None)
    cc = getattr(config, "claude_code", None)

    async with lock:
        state["busy"] = True
        try:
            workspace = (
                body.workspace
                or state["workspace"]
                or (cc.workspace if cc else "")
            )
            # New session requested, or workspace changed mid-session
            if body.new_session or (
                state["workspace"] and workspace != state["workspace"]
            ):
                state["session_id"] = ""
            state["workspace"] = workspace

            agent = ClaudeCodeAgent(
                workspace=workspace,
                resume_session_id=state["session_id"],
                permission_mode=cc.permission_mode if cc else "acceptEdits",
                allowed_tools=(cc.allowed_tools.split() if cc and cc.allowed_tools else None),
                timeout=cc.timeout if cc else 600,
                cli_path=cc.cli_path if cc else "claude",
            )
            result = await asyncio.to_thread(agent.run, body.text)

            meta = result.metadata or {}
            is_error = bool(meta.get("error") or meta.get("is_error"))
            new_id = meta.get("session_id", "")
            if new_id:
                state["session_id"] = new_id
            elif is_error and meta.get("error_type") != "timeout":
                # Resume target may be gone -- start fresh next turn
                state["session_id"] = ""

            return {
                "reply": result.content,
                "speech_text": shape_for_speech(result.content),
                "session_id": state["session_id"],
                "num_turns": meta.get("num_turns"),
                "duration_ms": meta.get("duration_ms"),
                "is_error": is_error,
            }
        finally:
            state["busy"] = False


@voice_router.get("/session")
async def claude_session(request: Request):
    """Current voice session state."""
    state = _session_state(request)
    lock: asyncio.Lock = request.app.state.claude_voice_lock
    return {
        "session_id": state["session_id"],
        "workspace": state["workspace"],
        "busy": lock.locked(),
    }


@voice_router.post("/session/reset")
async def claude_session_reset(request: Request):
    """Forget the current session; the next turn starts fresh."""
    state = _session_state(request)
    state["session_id"] = ""
    return {"ok": True}


__all__ = ["voice_router"]
