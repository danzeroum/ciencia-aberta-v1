"""Recursos externos (fontes e vozes) baixados sob demanda para um cache local.

Ficam fora do Git: são binários de terceiros, cada um com sua licença.
- Fonte Poppins (SIL Open Font License 1.1), via Google Fonts.
- Vozes Piper pt-BR (datasets CC0), via Hugging Face (rhasspy/piper-voices).

Cache: $CIENCIA_ABERTA_CACHE ou ~/.cache/ciencia-aberta
"""
from __future__ import annotations

import os
import re
import urllib.request
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

CACHE = Path(os.environ.get("CIENCIA_ABERTA_CACHE", Path.home() / ".cache" / "ciencia-aberta"))
FONT_WEIGHTS = {"medium": 500, "semibold": 600, "bold": 700, "extrabold": 800}
VOICES = {
    "faber": "pt/pt_BR/faber/medium/pt_BR-faber-medium",
    "cadu": "pt/pt_BR/cadu/medium/pt_BR-cadu-medium",
    "jeff": "pt/pt_BR/jeff/medium/pt_BR-jeff-medium",
}
VOICE_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
FALLBACK_FONTS = [Path("/usr/share/fonts/truetype/dejavu"), Path("/usr/share/fonts/dejavu")]


def _download(url: str, dest: Path, headers: dict | None = None) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "ciencia-aberta"})
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as fh:
        fh.write(r.read())
    tmp.rename(dest)


def font_path(weight: str = "bold") -> Path | None:
    w = FONT_WEIGHTS[weight]
    dest = CACHE / "fonts" / f"Poppins-{w}.ttf"
    if dest.exists():
        return dest
    try:
        # User-Agent antigo faz a API do Google Fonts devolver TTF (e não WOFF2).
        css_req = urllib.request.Request(
            f"https://fonts.googleapis.com/css2?family=Poppins:wght@{w}", headers={"User-Agent": "Wget/1.12"})
        css = urllib.request.urlopen(css_req, timeout=30).read().decode()
        url = re.search(r"https://[^)]+\.ttf", css).group(0)
        _download(url, dest)
        return dest
    except Exception:  # sem rede: cai para DejaVu
        return None


@lru_cache(maxsize=256)
def font(size: int, weight: str = "bold") -> ImageFont.FreeTypeFont:
    p = font_path(weight)
    if p:
        return ImageFont.truetype(str(p), size)
    name = "DejaVuSans-Bold.ttf" if weight in ("bold", "extrabold", "semibold") else "DejaVuSans.ttf"
    for d in FALLBACK_FONTS:
        if (d / name).exists():
            return ImageFont.truetype(str(d / name), size)
    return ImageFont.load_default(size=size)


def voice_path(name: str = "faber") -> Path:
    stem = VOICES[name]
    onnx = CACHE / "voices" / (Path(stem).name + ".onnx")
    for f in (onnx, onnx.with_suffix(".onnx.json")):
        if not f.exists():
            ext = ".onnx.json" if f.name.endswith(".json") else ".onnx"
            _download(VOICE_BASE + stem + ext, f)
    return onnx
