"""Testes do motor de vídeo: figuras, âncoras de tempo, legendas e renderização sem voz."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src" / "media"), str(ROOT / "src" / "review")]
import figures as F  # noqa: E402
import tts  # noqa: E402
import video  # noqa: E402

REQUIRED = {"text": {"text": "Teste"}, "chip": {"text": "Teste"}, "check_item": {"text": "Teste"},
            "bubble": {"text": "Teste"}, "headline": {"text": "Teste"}}
STORYBOARDS = sorted((ROOT / "content").glob("*/*/storyboard.json"))


@pytest.mark.parametrize("name", sorted(F.REGISTRY))
def test_every_figure_renders_with_defaults(name):
    img = F.REGISTRY[name](**REQUIRED.get(name, {}))
    assert img.mode == "RGBA" and img.width > 0 and img.height > 0


def _words(text):
    return tts._place_words(text, 0.0, len(text.split()) / 2.5)


def test_resolve_time_anchors():
    w = _words("A lupa preta e a lupa branca.")
    assert video.resolve_time(1.5, w, 10) == 1.5
    assert video.resolve_time("@lupa", w, 10) == w[1].start
    assert video.resolve_time("@lupa:2", w, 10) == w[5].start
    assert video.resolve_time("@lupa+0.5", w, 10) == pytest.approx(w[1].start + 0.5)
    assert video.resolve_time("end-1", w, 10) == 9
    assert video.resolve_time("@PRETA", w, 10) == w[2].start  # sem diferença de maiúscula/acento


@pytest.mark.parametrize("bad", ["@sapo", "@lupa:3", "lupa", "end*2"])
def test_resolve_time_errors(bad):
    with pytest.raises(ValueError):
        video.resolve_time(bad, _words("A lupa preta e a lupa branca."), 10)


@pytest.mark.parametrize("path", STORYBOARDS, ids=lambda p: p.parent.name)
def test_visual_specs_use_known_figures_and_valid_anchors(path):
    board = json.loads(path.read_text(encoding="utf-8"))
    narrator = tts.Narrator(None)
    for sc in board["scenes"]:
        a = narrator.scene(sc["narration"])
        layers = video.build_layers(sc, a.words, a.duration)  # resolve âncoras
        for L in layers:
            assert L.sprite.width > 0, (sc["scene_number"], L.figure)


@pytest.mark.parametrize("path", STORYBOARDS, ids=lambda p: p.parent.name)
def test_caption_parts_fit(path):
    board = json.loads(path.read_text(encoding="utf-8"))
    for sc in board["scenes"]:
        for sent in tts.SENTENCE_SPLIT.split(sc["narration"]):
            for part in video._caption_parts(sent):
                assert len(part) <= video.CAPTION_MAX_CHARS or " " not in part


def test_lexicon_applies_to_tts_text_only():
    assert "quatrocentos" in tts.to_tts_text("Na RDC 429.")
    assert tts.to_tts_text("sem número") == "sem número"


@pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None, reason="ffmpeg ausente")
def test_render_one_scene_without_voice(tmp_path):
    ep = ROOT / "content" / "consumo" / "lupa-rotulagem-frontal"
    out = video.build(ep, tmp_path, voice=None, pace=1.0, fps=5, only={1}, outro=False)
    mp4 = out / "video.mp4"
    assert mp4.exists() and (out / "legendas.srt").exists() and (out / "capa.png").exists()
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)]))
    expected = tts.Narrator(None).scene(json.loads((ep / "storyboard.json").read_text(encoding="utf-8"))
                                        ["scenes"][0]["narration"]).duration
    assert dur == pytest.approx(expected, abs=0.5)
