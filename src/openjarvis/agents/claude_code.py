"""ClaudeCodeAgent -- bridges to the installed ``claude`` CLI in headless mode.

Runs ``claude -p <prompt> --output-format json`` as a subprocess in the
configured workspace. Multi-turn continuity uses ``--resume <session_id>``
(sessions are stored per working directory by the CLI, so resume must run
from the same workspace).

ANTHROPIC_API_KEY is stripped from the subprocess environment so the CLI
authenticates with its stored login credentials (subscription) rather than
metered API billing.

The engine parameter is accepted for interface conformance with BaseAgent but
is not used -- inference is handled entirely by the Claude Code CLI.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from typing import Any, List, Optional

from openjarvis.agents._stubs import AgentContext, AgentResult, BaseAgent
from openjarvis.core.events import EventBus
from openjarvis.core.registry import AgentRegistry
from openjarvis.engine._stubs import InferenceEngine

logger = logging.getLogger(__name__)


@AgentRegistry.register("claude_code")
class ClaudeCodeAgent(BaseAgent):
    """Agent that wraps the ``claude`` CLI in headless (``-p``) mode."""

    agent_id = "claude_code"
    accepts_tools = False
    _default_temperature = 0.7
    _default_max_tokens = 1024

    def __init__(
        self,
        engine: Optional[InferenceEngine] = None,
        model: str = "",
        *,
        bus: Optional[EventBus] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        workspace: str = "",
        resume_session_id: str = "",
        permission_mode: str = "acceptEdits",
        allowed_tools: Optional[List[str]] = None,
        system_prompt: str = "",
        timeout: int = 600,
        cli_path: str = "claude",
    ) -> None:
        super().__init__(
            engine,
            model,
            bus=bus,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        self._workspace = workspace or os.getcwd()
        self._resume_session_id = resume_session_id
        self._permission_mode = permission_mode
        self._allowed_tools = allowed_tools
        self._system_prompt = system_prompt
        self._timeout = timeout
        self._cli_path = cli_path or "claude"

    def run(
        self,
        input: str,
        context: Optional[AgentContext] = None,
        **kwargs: Any,
    ) -> AgentResult:
        """Execute a prompt via ``claude -p`` and return the final result."""
        self._emit_turn_start(input)

        cli = shutil.which(self._cli_path)
        if cli is None:
            self._emit_turn_end(turns=1, error=True)
            return AgentResult(
                content=(
                    f"Claude Code CLI not found ({self._cli_path!r}). "
                    "Install it and run `claude login` first."
                ),
                turns=1,
                metadata={"error": True, "error_type": "cli_not_found"},
            )

        cmd = [
            cli,
            "-p",
            input,
            "--output-format",
            "json",
            "--permission-mode",
            self._permission_mode,
        ]
        if self._resume_session_id:
            cmd += ["--resume", self._resume_session_id]
        if self._allowed_tools:
            cmd += ["--allowedTools", *self._allowed_tools]
        if self._system_prompt:
            cmd += ["--append-system-prompt", self._system_prompt]

        # Strip API key so the CLI uses its stored (subscription) login.
        env = {**os.environ}
        env.pop("ANTHROPIC_API_KEY", None)

        try:
            proc = subprocess.run(
                cmd,
                cwd=self._workspace,
                env=env,
                capture_output=True,
                text=True,
                timeout=self._timeout,
            )
        except subprocess.TimeoutExpired:
            self._emit_turn_end(turns=1, error=True)
            return AgentResult(
                content=f"Claude Code timed out after {self._timeout}s.",
                turns=1,
                metadata={"error": True, "error_type": "timeout"},
            )

        if proc.returncode != 0:
            stderr = (proc.stderr or proc.stdout or "Unknown error").strip()
            logger.error(
                "claude CLI exited with code %d: %s", proc.returncode, stderr
            )
            self._emit_turn_end(turns=1, error=True)
            return AgentResult(
                content=f"Claude Code failed: {stderr}",
                turns=1,
                metadata={"error": True, "returncode": proc.returncode},
            )

        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            # Unparseable but successful -- return raw stdout
            self._emit_turn_end(turns=1)
            return AgentResult(
                content=proc.stdout.strip(),
                turns=1,
                metadata={"parse_error": True},
            )

        is_error = bool(data.get("is_error", False))
        self._emit_turn_end(turns=1, error=is_error)
        return AgentResult(
            content=str(data.get("result", "")),
            turns=1,
            metadata={
                "session_id": data.get("session_id", ""),
                "num_turns": data.get("num_turns"),
                "duration_ms": data.get("duration_ms"),
                "is_error": is_error,
                "workspace": self._workspace,
            },
        )


__all__ = ["ClaudeCodeAgent"]
