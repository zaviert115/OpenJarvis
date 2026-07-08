"""Tests for the ClaudeCodeAgent CLI bridge."""

from __future__ import annotations

import json
import subprocess
from unittest.mock import patch

from openjarvis.agents.claude_code import ClaudeCodeAgent


def _agent(**kwargs):
    return ClaudeCodeAgent(workspace="/tmp", **kwargs)


def _cli_json(**overrides):
    data = {
        "result": "done",
        "session_id": "sess-123",
        "num_turns": 2,
        "duration_ms": 1500,
        "is_error": False,
    }
    data.update(overrides)
    return json.dumps(data)


def _completed(stdout="", returncode=0, stderr=""):
    return subprocess.CompletedProcess(
        args=[], returncode=returncode, stdout=stdout, stderr=stderr
    )


class TestRun:
    @patch("openjarvis.agents.claude_code.shutil.which", return_value="/usr/bin/claude")
    @patch("openjarvis.agents.claude_code.subprocess.run")
    def test_success_parses_result(self, mock_run, _which):
        mock_run.return_value = _completed(stdout=_cli_json())
        result = _agent().run("do the thing")
        assert result.content == "done"
        assert result.metadata["session_id"] == "sess-123"
        assert result.metadata["num_turns"] == 2
        assert result.metadata["is_error"] is False

    @patch("openjarvis.agents.claude_code.shutil.which", return_value="/usr/bin/claude")
    @patch("openjarvis.agents.claude_code.subprocess.run")
    def test_command_shape_and_workspace(self, mock_run, _which):
        mock_run.return_value = _completed(stdout=_cli_json())
        _agent(permission_mode="plan").run("hello")
        cmd = mock_run.call_args.args[0]
        assert cmd[:3] == ["/usr/bin/claude", "-p", "hello"]
        assert "--output-format" in cmd and "json" in cmd
        assert "--permission-mode" in cmd and "plan" in cmd
        assert "--resume" not in cmd
        assert mock_run.call_args.kwargs["cwd"] == "/tmp"

    @patch("openjarvis.agents.claude_code.shutil.which", return_value="/usr/bin/claude")
    @patch("openjarvis.agents.claude_code.subprocess.run")
    def test_resume_flag(self, mock_run, _which):
        mock_run.return_value = _completed(stdout=_cli_json())
        _agent(resume_session_id="prev-42").run("continue")
        cmd = mock_run.call_args.args[0]
        assert "--resume" in cmd
        assert cmd[cmd.index("--resume") + 1] == "prev-42"

    @patch("openjarvis.agents.claude_code.shutil.which", return_value="/usr/bin/claude")
    @patch("openjarvis.agents.claude_code.subprocess.run")
    def test_api_key_stripped_from_env(self, mock_run, _which):
        mock_run.return_value = _completed(stdout=_cli_json())
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "sk-live"}):
            _agent().run("hello")
        env = mock_run.call_args.kwargs["env"]
        assert "ANTHROPIC_API_KEY" not in env

    @patch("openjarvis.agents.claude_code.shutil.which", return_value=None)
    def test_cli_not_found(self, _which):
        result = _agent().run("hello")
        assert result.metadata["error_type"] == "cli_not_found"
        assert "claude login" in result.content

    @patch("openjarvis.agents.claude_code.shutil.which", return_value="/usr/bin/claude")
    @patch("openjarvis.agents.claude_code.subprocess.run")
    def test_timeout(self, mock_run, _which):
        mock_run.side_effect = subprocess.TimeoutExpired(cmd="claude", timeout=5)
        result = _agent(timeout=5).run("hello")
        assert result.metadata["error_type"] == "timeout"

    @patch("openjarvis.agents.claude_code.shutil.which", return_value="/usr/bin/claude")
    @patch("openjarvis.agents.claude_code.subprocess.run")
    def test_nonzero_exit(self, mock_run, _which):
        mock_run.return_value = _completed(returncode=1, stderr="not logged in")
        result = _agent().run("hello")
        assert result.metadata["error"] is True
        assert "not logged in" in result.content

    @patch("openjarvis.agents.claude_code.shutil.which", return_value="/usr/bin/claude")
    @patch("openjarvis.agents.claude_code.subprocess.run")
    def test_unparseable_stdout_returned_raw(self, mock_run, _which):
        mock_run.return_value = _completed(stdout="plain text output")
        result = _agent().run("hello")
        assert result.content == "plain text output"
        assert result.metadata.get("parse_error") is True

    @patch("openjarvis.agents.claude_code.shutil.which", return_value="/usr/bin/claude")
    @patch("openjarvis.agents.claude_code.subprocess.run")
    def test_is_error_propagated(self, mock_run, _which):
        mock_run.return_value = _completed(stdout=_cli_json(is_error=True))
        result = _agent().run("hello")
        assert result.metadata["is_error"] is True
