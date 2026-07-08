"""Tests for speech narration shaping."""

from openjarvis.speech.narration import shape_for_speech


def test_empty():
    assert shape_for_speech("") == ""


def test_plain_text_passthrough():
    assert shape_for_speech("Done. The file is ready.") == "Done. The file is ready."


def test_code_blocks_dropped():
    text = "Here you go:\n```python\nprint('hi')\n```\nAll done."
    out = shape_for_speech(text)
    assert "print" not in out
    assert "code omitted" in out
    assert "All done." in out


def test_inline_code_and_markdown_stripped():
    text = "# Result\nUse `npm install` — see **notes** and [docs](https://x.dev)."
    out = shape_for_speech(text)
    assert "#" not in out
    assert "`" not in out
    assert "**" not in out
    assert "npm install" in out
    assert "docs" in out
    assert "https" not in out


def test_paths_reduced_to_basename():
    out = shape_for_speech("I edited /Users/zavier/project/src/main.py for you.")
    assert "/Users" not in out
    assert "main.py" in out


def test_long_text_capped_on_sentence():
    text = "This is a sentence. " * 100
    out = shape_for_speech(text, max_chars=200)
    assert len(out) < 260
    assert out.endswith("More details are in the chat.")


def test_list_markers_stripped():
    out = shape_for_speech("- first thing\n- second thing\n1. third thing")
    assert "-" not in out.split()[0]
    assert "first thing" in out and "third thing" in out
