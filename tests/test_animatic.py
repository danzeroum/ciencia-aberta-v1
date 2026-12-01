"""Testes do animatic: tempo das legendas bate com o storyboard; MP4 sai com a duração certa."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "media"))
import animatic  # noqa: E402

PILOT = ROOT / "content" / "consumo" / "lupa-rotulagem-frontal"


def _board():
    return json.loads((PILOT / "storyboard.json").read_text(encoding="utf-8"))


def test_chunks_cover_duration_and_respect_length():
    text = "Primeira frase curta. " + "palavra " * 40 + "fim."
    chunks = animatic.caption_chunks(text, 12.0)
    assert sum(d for _, d in chunks) == pytest.approx(12.0)
    assert all(len(t) <= animatic.MAX_CAPTION_CHARS for t, _ in chunks)
    assert " ".join(t for t, _ in chunks).split() == text.split()


def test_timeline_matches_storyboard_total():
    board = _board()
    cues = animatic.build_timeline(board)
    assert cues[0].start == 0
    assert cues[-1].end == pytest.approx(sum(s["duration_sec"] for s in board["scenes"]))
    assert all(a.end == pytest.approx(b.start) for a, b in zip(cues, cues[1:]))


def test_srt_format():
    srt = animatic.to_srt(animatic.build_timeline(_board()))
    assert srt.startswith("1\n00:00:00,000 --> ")


@pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None, reason="ffmpeg ausente")
def test_build_mp4(tmp_path):
    out = animatic.build(PILOT, tmp_path)
    mp4 = out / "animatic.mp4"
    assert mp4.exists() and (out / "legendas.srt").exists() and (out / "kit-producao.md").exists()
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)]))
    expected = sum(s["duration_sec"] for s in _board()["scenes"])
    assert dur == pytest.approx(expected, abs=0.5)


def test_long_sentence_is_balanced_no_orphan_word():
    sent = ("É regra da Anvisa, e em três segundos ela te conta o que a propaganda prefere esconder "
            "quando você está com pressa no mercado.")
    parts = animatic._balanced_split(sent, animatic.MAX_CAPTION_CHARS)
    assert len(parts) == 2
    assert min(len(p) for p in parts) > len(sent) / 4


def test_clip_marker_and_fit_map():
    assert animatic.clip_marker("[CLIPE 2 · 8s] Three channels") == (2, 8, "Three channels")
    assert animatic.clip_marker("Sem marcação") is None
    board = {"aspect_ratio": "9:16", "scenes": [
        {"scene_number": 1, "act": "macro_open", "duration_sec": 13, "narration": "Um, dois. Três.",
         "on_screen_text": "Cartela", "visual_type": "metaphor", "visual_prompt": "[CLIPE 1 · 8s] Pulses",
         "scientific_guardrail": "Sem ritmo perfeito."},
        {"scene_number": 2, "act": "micro_phenomenon", "duration_sec": 10, "narration": "Quatro cinco seis.",
         "visual_type": "metaphor", "visual_prompt": "Figuras por código",
         "scientific_guardrail": "Nada errado aqui.",
         "visual_spec": {"layers": [{"figure": "y_junction"}, {"figure": "ln_chip"}, {"figure": "ln_chip"}]}},
    ]}
    rows = animatic.fit_map(board)
    assert [(a, b, n) for a, b, n, _, _ in rows] == [(0, 8, 1), (8, 13, 1), (13, 23, 2)]
    assert rows[0][3].startswith("CLIPE 1") and rows[1][3] == "Cartela / B-roll"
    assert rows[2][4] == "visual_spec: y_junction, ln_chip"
    meta = {"title": "T", "review": {"status": "draft"}, "fact_check": []}
    kit = animatic.kit_markdown(meta, board, animatic.build_timeline(board))
    assert "## 1. Roteiro marcado para locução" in kit and "> Um, / dois. // Três. //" in kit
    assert "### Clipe 1 · 8s → Cena 1 (00:00–00:13)" in kit and "```text\nPulses\n```" in kit
    assert "| 00:08 | 00:13 | 1 | Cartela / B-roll | Cartela |" in kit
