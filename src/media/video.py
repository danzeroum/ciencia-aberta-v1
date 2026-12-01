#!/usr/bin/env python3
"""Vídeo final programático: storyboard.json (+ visual_spec) -> MP4 com voz, música e legenda karaokê.

Uso:
    python src/media/video.py content/<area>/<slug> [--voice faber|cadu|jeff] [--pace 1.0]
                              [--no-tts] [--no-music] [--fps 30] [--scenes 1,2] [--out out]

Saída (fora do Git): out/<area>/<slug>/video.mp4, legendas.srt, capa.png, relatorio.md

Como uma cena vira imagem: cada cena pode ter `visual_spec.layers`, uma lista de camadas
que citam figuras de figures.py. O tempo de cada camada pode ser um número (segundos
desde o início da cena) ou uma âncora na narração: "@lupa" (quando a voz diz "lupa"),
"@lupa:2" (2ª ocorrência), "@lupa+0.4", "end-1". Ver docs/adr/0004.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src" / "review"))

import audio  # noqa: E402
import figures as F  # noqa: E402
import tts  # noqa: E402
import validate  # noqa: E402
from assets import font  # noqa: E402

W, H = 1080, 1920
BACKGROUNDS = {
    "macro_open": ("#0b1026", "#1e1b4b", "blue", "pink"),
    "micro_phenomenon": ("#150a2e", "#3b0764", "purple", "sky"),
    "macro_close": ("#03201f", "#134e4a", "teal", "yellow"),
}
ENTERS = ("none", "fade", "pop", "slide_up", "slide_down", "slide_left", "slide_right", "drop", "grow_x", "flash")
LOOPS = ("none", "float", "pulse", "wiggle", "spin")
CAPTION_Y, CAPTION_MAX_CHARS, CAPTION_SIZE = 1610, 46, 60
XFADE = 0.45
OUTRO = 2.8


# ---------------------------------------------------------------- tempo

def ease_out(e):
    return 1 - (1 - e) ** 3


def ease_in_out(e):
    return 3 * e * e - 2 * e * e * e


def ease_back(e, s=1.7):
    e -= 1
    return e * e * ((s + 1) * e + s) + 1


EASES = {"linear": lambda e: e, "out": ease_out, "in_out": ease_in_out, "back": ease_back}
ANCHOR = re.compile(r"^@([^+\-:]+)(?::(\d+))?([+-]\d+(?:\.\d+)?)?$")
END = re.compile(r"^end([+-]\d+(?:\.\d+)?)?$")


def resolve_time(spec, words: list[tts.Word], scene_len: float) -> float:
    if isinstance(spec, (int, float)):
        return float(spec)
    s = spec.strip()
    m = END.match(s)
    if m:
        return scene_len + float(m.group(1) or 0)
    m = ANCHOR.match(s)
    if not m:
        raise ValueError(f"tempo inválido: {spec!r}")
    key, nth, off = tts.norm(m.group(1)), int(m.group(2) or 1), float(m.group(3) or 0)
    hits = [w for w in words if tts.norm(w.text).startswith(key)]
    if len(hits) < nth:
        raise ValueError(f"âncora {spec!r}: palavra não encontrada na narração da cena")
    return hits[nth - 1].start + off


# ---------------------------------------------------------------- camadas

@dataclass
class Layer:
    figure: str
    params: dict
    x: float = W / 2
    y: float = H / 2
    scale: float = 1.0
    sx: float = 1.0
    sy: float = 1.0
    rot: float = 0.0
    opacity: float = 1.0
    z: int = 0
    t_in: float = 0.0
    enter: str = "fade"
    enter_dur: float = 0.5
    t_out: float | None = None
    exit_dur: float = 0.3
    loop: str = "none"
    keys: list = field(default_factory=list)
    sfx: str | None = None

    @property
    def sprite(self) -> Image.Image:
        return _sprite(self.figure, json.dumps(self.params, sort_keys=True, ensure_ascii=False))

    def state(self, t: float):
        if t < self.t_in:
            return None
        if self.t_out is not None and t >= self.t_out + self.exit_dur:
            return None
        st = dict(x=self.x, y=self.y, sx=self.scale * self.sx, sy=self.scale * self.sy, rot=self.rot, op=self.opacity)
        for k in self.keys:
            if t <= k["t"]:
                break
            e = EASES[k.get("ease", "in_out")](min(1.0, (t - k["t"]) / max(k.get("dur", .5), 1e-3)))
            for prop, attr in (("x", "x"), ("y", "y"), ("rot", "rot"), ("opacity", "op")):
                if prop in k:
                    st[attr] += (k[prop] - st[attr]) * e
            targets = {}
            if "scale" in k:
                targets = {"sx": k["scale"] * self.sx, "sy": k["scale"] * self.sy}
            for prop in ("sx", "sy"):
                if prop in k:
                    targets[prop] = k[prop] * self.scale
            for attr, tgt in targets.items():
                st[attr] += (tgt - st[attr]) * e
        e = min(1.0, (t - self.t_in) / max(self.enter_dur, 1e-3))
        en = self.enter
        if en == "fade":
            st["op"] *= ease_out(e)
        elif en == "pop":
            k = max(0.0, ease_back(e))
            st["sx"] *= k
            st["sy"] *= k
            st["op"] *= min(1, e * 3)
        elif en in ("slide_up", "slide_down", "slide_left", "slide_right"):
            d = (1 - ease_out(e)) * 260
            st["y" if en in ("slide_up", "slide_down") else "x"] += d if en in ("slide_up", "slide_left") else -d
            st["op"] *= min(1, e * 2)
        elif en == "drop":
            st["y"] -= (1 - ease_back(e)) * 320
            st["op"] *= min(1, e * 3)
        elif en == "grow_x":
            st["sx"] *= ease_out(e)
        elif en == "flash":
            if e >= 1:
                return None
            st["op"] *= 1 - e
            st["sx"] *= 0.6 + 0.9 * e
            st["sy"] *= 0.6 + 0.9 * e
        u = t - self.t_in
        if self.loop == "float":
            st["y"] += 9 * math.sin(2 * math.pi * u / 2.6)
        elif self.loop == "pulse" and u > self.enter_dur:
            k = 1 + 0.06 * math.sin(2 * math.pi * (u - self.enter_dur) / 0.9) ** 2
            st["sx"] *= k
            st["sy"] *= k
        elif self.loop == "wiggle":
            st["rot"] += 3.5 * math.sin(2 * math.pi * u / 0.7)
        elif self.loop == "spin":
            st["rot"] += 360 * u / 6
        if self.t_out is not None and t >= self.t_out:
            st["op"] *= 1 - (t - self.t_out) / self.exit_dur
        return st if st["op"] > 0.01 and abs(st["sx"]) > 0.01 and abs(st["sy"]) > 0.01 else None


@lru_cache(maxsize=512)
def _sprite(name: str, params_json: str) -> Image.Image:
    if name not in F.REGISTRY:
        raise ValueError(f"figura desconhecida: {name!r}. Disponíveis: {sorted(F.REGISTRY)}")
    return F.REGISTRY[name](**json.loads(params_json))


@lru_cache(maxsize=2048)
def _transformed(name, params_json, sx, sy, rot, op) -> Image.Image:
    img = _sprite(name, params_json)
    if (sx, sy) != (1.0, 1.0):
        img = img.resize((max(1, int(img.width * abs(sx))), max(1, int(img.height * abs(sy)))), Image.BICUBIC)
        if sx < 0:
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
    if rot:
        img = img.rotate(-rot, resample=Image.BICUBIC, expand=True)
    if op < 0.999:
        a = img.getchannel("A").point(lambda v: int(v * op))
        img = img.copy()
        img.putalpha(a)
    return img


def draw_layer(frame: Image.Image, layer: Layer, st: dict) -> None:
    q = lambda v, k: round(v * k) / k  # noqa: E731 - quantiza para reaproveitar cache
    img = _transformed(layer.figure, json.dumps(layer.params, sort_keys=True, ensure_ascii=False),
                       q(st["sx"], 200), q(st["sy"], 200), q(st["rot"], 4), q(min(1, st["op"]), 40))
    frame.alpha_composite(img, (int(st["x"] - img.width / 2), int(st["y"] - img.height / 2))) \
        if _inside(frame, img, st) else _paste_clipped(frame, img, st)


def _inside(frame, img, st):
    x0, y0 = int(st["x"] - img.width / 2), int(st["y"] - img.height / 2)
    return x0 >= 0 and y0 >= 0 and x0 + img.width <= frame.width and y0 + img.height <= frame.height


def _paste_clipped(frame, img, st):
    x0, y0 = int(st["x"] - img.width / 2), int(st["y"] - img.height / 2)
    cx0, cy0 = max(0, -x0), max(0, -y0)
    cx1, cy1 = min(img.width, frame.width - x0), min(img.height, frame.height - y0)
    if cx1 > cx0 and cy1 > cy0:
        frame.alpha_composite(img.crop((cx0, cy0, cx1, cy1)), (x0 + cx0, y0 + cy0))


def build_layers(scene: dict, words, scene_len: float) -> list[Layer]:
    spec = scene.get("visual_spec") or {}
    layers: list[Layer] = []
    if spec.get("headline", True) and scene.get("on_screen_text"):
        layers.append(Layer("headline", {"text": scene["on_screen_text"]}, y=spec.get("headline_y", 250),
                            t_in=0.15, enter="slide_down", z=100))
    raw = spec.get("layers")
    if not raw:  # cena sem visual_spec: cartão simples para nunca quebrar
        raw = [{"figure": "chip", "params": {"text": scene["visual_type"], "bg": "paper"}, "y": 900, "at": 0.3, "enter": "pop"}]
    for i, L in enumerate(raw):
        t_in = resolve_time(L.get("at", 0), words, scene_len)
        t_out = resolve_time(L["exit_at"], words, scene_len) if "exit_at" in L else None
        keys = []
        for k in L.get("motion", []):
            kk = {kk: vv for kk, vv in k.items() if kk != "at"}
            kk["t"] = resolve_time(k["at"], words, scene_len)
            keys.append(kk)
        layers.append(Layer(
            figure=L["figure"], params=L.get("params", {}), x=L.get("x", W / 2), y=L.get("y", H / 2),
            scale=L.get("scale", 1.0), sx=L.get("sx", 1.0), sy=L.get("sy", 1.0), rot=L.get("rot", 0.0),
            opacity=L.get("opacity", 1.0), z=L.get("z", i), t_in=t_in, enter=L.get("enter", "fade"),
            enter_dur=L.get("enter_dur", 0.5 if L.get("enter") != "flash" else 0.45), t_out=t_out,
            loop=L.get("loop", "none"), keys=sorted(keys, key=lambda k: k["t"]), sfx=L.get("sfx")))
    for L in layers:  # saída automática no fim da cena
        if L.t_out is None:
            L.t_out = scene_len - XFADE
    return sorted(layers, key=lambda L: L.z)


# ---------------------------------------------------------------- fundo, legenda, moldura

@lru_cache(maxsize=8)
def background(act: str) -> Image.Image:
    top, bottom, g1, g2 = BACKGROUNDS[act]
    bg = F.vgradient(W, H, top, bottom)
    for name, x, y, size in ((g1, 160, 520, 900), (g2, 940, 1500, 1000)):
        gl = F.REGISTRY["glow"](color=name, size=size, strength=.28)
        bg.alpha_composite(gl, (x - size // 2, y - size // 2))
    return bg


@dataclass
class Chunk:
    words: list
    start: float
    end: float


def _caption_parts(sentence: str) -> list[str]:
    """Quebra a frase preferindo vírgulas; só divide no meio de uma oração se ela não couber."""
    clauses = [c for c in re.split(r"(?<=,)\s+", sentence) if c]
    parts, cur = [], ""
    for c in clauses:
        if cur and len(cur) + 1 + len(c) > CAPTION_MAX_CHARS:
            parts.append(cur)
            cur = c
        else:
            cur = f"{cur} {c}".strip()
    parts.append(cur)
    out = []
    for p in parts:
        out += _split_long(p.split())
    return out


WEAK_END = {"a", "o", "as", "os", "um", "uma", "de", "da", "do", "das", "dos", "e", "ou", "que", "em", "na",
            "no", "nas", "nos", "pra", "para", "por", "com", "se", "te", "me", "ela", "ele", "mas", "não"}


def _split_long(words: list[str]) -> list[str]:
    text = " ".join(words)
    if len(text) <= CAPTION_MAX_CHARS or len(words) < 2:
        return [text]
    best, best_cost = 1, float("inf")
    for i in range(1, len(words)):
        left, right = " ".join(words[:i]), " ".join(words[i:])
        cost = abs(len(left) - len(right)) + (25 if tts.norm(words[i - 1]) in WEAK_END else 0)
        cost += 0 if words[i - 1][-1:] in ",:;" else 4
        if cost < best_cost:
            best, best_cost = i, cost
    return _split_long(words[:best]) + _split_long(words[best:])


def caption_chunks(words: list[tts.Word]) -> list[Chunk]:
    chunks = []
    text_sentences, cur = [], []
    for w in words:  # agrupa por frase
        cur.append(w)
        if w.text[-1:] in ".!?:;":
            text_sentences.append(cur)
            cur = []
    if cur:
        text_sentences.append(cur)
    for sent in text_sentences:
        for part in _caption_parts(" ".join(w.text for w in sent)):
            n = len(part.split())
            ws, sent = sent[:n], sent[n:]
            chunks.append(Chunk(ws, ws[0].start, ws[-1].end))
    for a, b in zip(chunks, chunks[1:]):
        a.end = b.start
    return chunks


@lru_cache(maxsize=1024)
def caption_sprite(text: str, active: int) -> Image.Image:
    f = font(CAPTION_SIZE, "extrabold")
    words = text.split()
    space = f.getlength(" ")
    lines, cur, cw = [], [], 0.0
    for i, w in enumerate(words):
        wl = f.getlength(w)
        if cur and cw + space + wl > 900:
            lines.append(cur)
            cur, cw = [], 0.0
        cw += (space if cur else 0) + wl
        cur.append((i, w, wl))
    lines.append(cur)
    lh = int(CAPTION_SIZE * 1.25)
    img = Image.new("RGBA", (W, lh * len(lines) + 40), (0, 0, 0, 0))
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    for li, line in enumerate(lines):
        total = sum(wl for _, _, wl in line) + space * (len(line) - 1)
        x = (W - total) / 2
        y = 20 + li * lh
        for i, w, wl in line:
            fill = "#facc15" if i == active else "#ffffff"
            d.text((x, y), w, font=f, fill=fill, stroke_width=7, stroke_fill="#0b0b12")
            x += wl + space
    return img


def chrome(frame: Image.Image, t: float, total: float, draft: bool, ai: bool) -> None:
    from PIL import ImageDraw
    d = ImageDraw.Draw(frame)
    d.rectangle([0, 0, W, 10], fill="#ffffff22")
    d.rectangle([0, 0, int(W * min(1, t / total)), 10], fill="#facc15")
    if draft:
        frame.alpha_composite(_draft_chip(), (28, 34))
    if ai:
        f = font(24, "medium")
        d.text((W / 2, H - 46), "Narração e imagens geradas por computador", font=f, fill="#cbd5e1",
               anchor="mm", stroke_width=3, stroke_fill="#0b0b12")


@lru_cache(maxsize=1)
def _draft_chip():
    return F.REGISTRY["chip"](text="TESTE INTERNO · NÃO PUBLICAR", bg="red", fg="paper", size=24, shadow=False)


# ---------------------------------------------------------------- montagem

@dataclass
class SceneRender:
    scene: dict
    start: float
    length: float
    audio: tts.SceneAudio
    layers: list[Layer]
    chunks: list[Chunk]


def plan(board: dict, narrator: tts.Narrator, only: set[int] | None) -> list[SceneRender]:
    out, t = [], 0.0
    for sc in board["scenes"]:
        if only and sc["scene_number"] not in only:
            continue
        a = narrator.scene(sc["narration"])
        length = a.duration
        try:
            layers = build_layers(sc, a.words, length)
        except ValueError as exc:
            raise SystemExit(f"cena {sc['scene_number']}: {exc}") from exc
        out.append(SceneRender(sc, t, length, a, layers, caption_chunks(a.words)))
        t += length
    return out


def outro_layers() -> list[Layer]:
    return [Layer("logo", {}, y=860, scale=1.35, t_in=0.1, enter="pop", enter_dur=.6),
            Layer("text", {"text": "Ciência explicada, sempre com a fonte.", "size": 46, "weight": "semibold",
                           "color": "#e2e8f0"}, y=1040, t_in=.5, enter="slide_up")]


def render_frame(scenes: list[SceneRender], t: float, total: float, draft: bool, ai: bool) -> Image.Image:
    idx = next((i for i, s in enumerate(scenes) if s.start <= t < s.start + s.length), None)
    if idx is None:  # encerramento
        last = scenes[-1]
        frame = background(last.scene["act"]).copy()
        u = t - (last.start + last.length)
        for L in outro_layers():
            st = L.state(u)
            if st:
                draw_layer(frame, L, st)
        chrome(frame, t, total, draft, ai)
        return frame
    s = scenes[idx]
    u = t - s.start
    frame = background(s.scene["act"]).copy()
    if idx > 0 and u < XFADE and scenes[idx - 1].scene["act"] != s.scene["act"]:
        frame = Image.blend(background(scenes[idx - 1].scene["act"]), frame, u / XFADE)
    for L in s.layers:
        st = L.state(u)
        if st:
            draw_layer(frame, L, st)
    ch = next((c for c in s.chunks if c.start <= u < c.end + (s.length if c is s.chunks[-1] else 0)), None)
    if ch and u < s.length - 0.15:
        active = next((i for i, w in enumerate(ch.words) if w.start <= u < w.end), -1)
        cap = caption_sprite(" ".join(w.text for w in ch.words), active)
        frame.alpha_composite(cap, (0, CAPTION_Y - cap.height // 2))
    chrome(frame, t, total, draft, ai)
    return frame


def srt(scenes: list[SceneRender]) -> str:
    out, n = [], 1
    for s in scenes:
        for c in s.chunks:
            a, b = s.start + c.start, s.start + c.end
            out.append(f"{n}\n{_ts(a)} --> {_ts(b)}\n{' '.join(w.text for w in c.words)}\n")
            n += 1
    return "\n".join(out)


def _ts(sec):
    ms = round(sec * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def build(ep_dir: Path, out_root: Path, voice: str | None = "faber", pace: float = 1.2, music: bool = True,
          fps: int = 30, only: set[int] | None = None, outro: bool = True) -> Path:
    rep = validate.Report()
    validate.validate_episode(ep_dir, rep)
    if rep.errors:
        raise SystemExit("Episódio inválido; rode src/review/validate.py:\n" + "\n".join(rep.errors))
    meta = json.loads((ep_dir / "meta.json").read_text(encoding="utf-8"))
    board = json.loads((ep_dir / "storyboard.json").read_text(encoding="utf-8"))
    out = out_root / meta["area"] / meta["id"]
    out.mkdir(parents=True, exist_ok=True)

    narrator = tts.Narrator(voice, pace)
    scenes = plan(board, narrator, only)
    body = scenes[-1].start + scenes[-1].length
    total = body + (OUTRO if outro else 0)
    draft = meta["review"]["status"] == "draft"
    ai = meta["production"]["ai_generated_media"]

    voice_track = np.concatenate([s.audio.samples for s in scenes])
    events = [(s.start + L.t_in, L.sfx) for s in scenes for L in s.layers if L.sfx]
    wav = out / "audio.wav"
    audio.write_wav(wav, audio.mix(voice_track, tts.SR, total, events, with_music=music))

    mp4 = out / "video.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(fps), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    nframes = int(round(total * fps))
    cover_t = min(body - 0.1, scenes[0].length * 0.6)
    cover = None
    for i in range(nframes):
        t = i / fps
        fr = render_frame(scenes, t, total, draft, ai)
        if cover is None and t >= cover_t:
            cover = fr.copy()
        proc.stdin.write(fr.convert("RGB").tobytes())
    proc.stdin.close()
    if proc.wait():
        raise SystemExit("ffmpeg falhou")
    wav.unlink(missing_ok=True)
    (out / "legendas.srt").write_text(srt(scenes), encoding="utf-8")
    if cover:
        cover.convert("RGB").save(out / "capa.png")
    (out / "relatorio.md").write_text(report(meta, scenes, total, voice, pace), encoding="utf-8")
    return out


def report(meta, scenes, total, voice, pace) -> str:
    lines = [f"# Relatório de renderização: {meta['id']}", "",
             f"Voz: {voice or 'sem voz (--no-tts)'} · ritmo {pace} · duração total {total:.1f}s", "",
             "| Cena | Storyboard | Vídeo | Diferença |", "|---|---|---|---|"]
    for s in scenes:
        sb = s.scene["duration_sec"]
        lines.append(f"| {s.scene['scene_number']} | {sb}s | {s.length:.1f}s | {s.length - sb:+.1f}s |")
    pend = [f["claim"] for f in meta["fact_check"] if f["status"] == "pending"]
    if pend:
        lines += ["", f"**{len(pend)} afirmação(ões) pendente(s) de verificação. Não publicar.**"]
    return "\n".join(lines) + "\n"


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode", type=Path)
    ap.add_argument("--voice", default="faber", choices=sorted(__import__("assets").VOICES))
    ap.add_argument("--no-tts", action="store_true", help="sem voz (tempo estimado); útil em testes")
    ap.add_argument("--no-music", action="store_true")
    ap.add_argument("--pace", type=float, default=1.2, help=">1 fala mais devagar, <1 mais rápido")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--scenes", help="só estas cenas, ex.: 1,3")
    ap.add_argument("--out", type=Path, default=ROOT / "out")
    a = ap.parse_args(argv[1:])
    only = {int(x) for x in a.scenes.split(",")} if a.scenes else None
    out = build(a.episode.resolve(), a.out, None if a.no_tts else a.voice, a.pace, not a.no_music, a.fps, only,
                outro=only is None)
    print(f"Vídeo gerado em {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
