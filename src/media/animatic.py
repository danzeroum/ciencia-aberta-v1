#!/usr/bin/env python3
"""Animatic: storyboard.json -> vídeo-rascunho com legendas + kit de produção manual.

NÃO é o gerador final. Serve para validar ritmo, texto e legendas antes de gastar com
imagens/narração, e para guiar a montagem manual do primeiro vídeo (CapCut, DaVinci etc.).

Uso:
    python src/media/animatic.py content/<area>/<slug> [--audio narracao.m4a] [--out out]

Saída (fora do Git, ver ADR 0002): out/<area>/<slug>/
    animatic.mp4     cartelas 1080x1920 com legenda queimada (mudo, ou com --audio)
    legendas.srt     legenda para subir junto do vídeo final
    kit-producao.md  locução marcada, prompts de clipes [CLIPE n · Xs], mapa de encaixe, checklist
    frames/          PNG de cada cartela
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "review"))
import validate  # noqa: E402

W, H = 1080, 1920
MAX_CAPTION_CHARS = 70          # cabe em até 2 linhas de legenda no vertical
ACT_COLORS = {"macro_open": "#12263f", "micro_phenomenon": "#2b1640", "macro_close": "#0f3326"}
ACT_LABELS = {"macro_open": "Ato 1 · Macro", "micro_phenomenon": "Ato 2 · Micro", "macro_close": "Ato 3 · Macro"}
SEALS = {
    "draft": ("RASCUNHO · NÃO PUBLICAR", "#b91c1c"),
    "community_review": ("Em revisão pela comunidade", "#b45309"),
    "specialist_reviewed": ("Revisado por especialista", "#1d4ed8"),
    "author_approved": ("Validado pelo autor", "#047857"),
}
FONT_DIRS = [Path("/usr/share/fonts/truetype/dejavu"), Path("/usr/share/fonts/dejavu")]


@dataclass
class Cue:
    start: float
    end: float
    scene: dict
    text: str


# ---------- tempo e legenda (funções puras, testadas) ----------

def _greedy(words: list[str], limit: int) -> list[str]:
    out, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > limit:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return out + ([cur] if cur else [])


def _balanced_split(sentence: str, max_chars: int) -> list[str]:
    """Divide em n blocos de tamanho parecido (evita palavra órfã no último bloco)."""
    words = sentence.split()
    n = -(-len(sentence) // max_chars)  # ceil
    for k in range(n, n + 3):
        limit = min(max_chars, -(-len(sentence) // k) + 6)
        parts = _greedy(words, limit)
        if len(parts) == k:
            return parts
    return _greedy(words, max_chars)


def caption_chunks(narration: str, duration: float, max_chars: int = MAX_CAPTION_CHARS) -> list[tuple[str, float]]:
    """Quebra a narração em blocos de legenda e reparte a duração pelo nº de palavras."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?:;])\s+", narration.strip()) if s.strip()]
    chunks: list[str] = []
    for sent in sentences:
        chunks += _balanced_split(sent, max_chars)
    counts = [len(c.split()) for c in chunks]
    total = sum(counts)
    durs = [duration * n / total for n in counts]
    durs[-1] = duration - sum(durs[:-1])   # fecha exato, sem erro de arredondamento
    return list(zip(chunks, durs))


def build_timeline(board: dict) -> list[Cue]:
    cues, t = [], 0.0
    for scene in board["scenes"]:
        for text, dur in caption_chunks(scene["narration"], float(scene["duration_sec"])):
            cues.append(Cue(t, t + dur, scene, text))
            t += dur
    return cues


def _ts(sec: float) -> str:
    ms = round(sec * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def to_srt(cues: list[Cue]) -> str:
    return "\n".join(f"{i}\n{_ts(c.start)} --> {_ts(c.end)}\n{c.text}\n" for i, c in enumerate(cues, 1))


# ---------- render ----------

def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for d in FONT_DIRS:
        if (d / name).exists():
            return ImageFont.truetype(str(d / name), size)
    return ImageFont.load_default(size=size)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    lines, cur = [], ""
    for w in text.split():
        trial = f"{cur} {w}".strip()
        if cur and draw.textlength(trial, font=font) > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    return lines + ([cur] if cur else [])


def _block(draw, text, font, y, fill, max_w=W - 160, spacing=10, max_lines=None) -> int:
    lines = _wrap(draw, text, font, max_w)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] += " …"
    for line in lines:
        draw.text((W // 2, y), line, font=font, fill=fill, anchor="ma")
        y += font.size + spacing
    return y


def render_frame(meta: dict, cue: Cue) -> Image.Image:
    s = cue.scene
    img = Image.new("RGB", (W, H), ACT_COLORS[s["act"]])
    d = ImageDraw.Draw(img)

    label, color = SEALS[meta["review"]["status"]]
    d.rectangle([0, 0, W, 90], fill=color)
    d.text((W // 2, 26), f"{label}  ·  ANIMATIC", font=_font(34, True), fill="white", anchor="ma")
    d.text((W // 2, 130), f"Cena {s['scene_number']}  ·  {ACT_LABELS[s['act']]}  ·  {s['duration_sec']}s",
           font=_font(32), fill="#cbd5e1", anchor="ma")

    y = 230
    if s.get("on_screen_text"):
        y = _block(d, s["on_screen_text"], _font(64, True), y, "white", spacing=14) + 30

    # Área reservada para a imagem real da cena.
    box = [90, max(y, 420), W - 90, 1330]
    d.rounded_rectangle(box, radius=28, outline="#94a3b8", width=4)
    d.text((W // 2, box[1] + 36), f"[ {s['visual_type']} ]", font=_font(34, True), fill="#94a3b8", anchor="ma")
    _block(d, s["visual_prompt"], _font(30), box[1] + 100, "#94a3b8", max_w=W - 260, max_lines=12)

    # Legenda queimada.
    cap_font = _font(50, True)
    lines = _wrap(d, cue.text, cap_font, W - 160)
    top = 1420
    d.rounded_rectangle([50, top - 24, W - 50, top + len(lines) * 64 + 16], radius=20, fill="#000000")
    _block(d, cue.text, cap_font, top, "#fde047", spacing=14)

    footer = []
    if meta["production"]["ai_generated_media"]:
        footer.append("Contém mídia gerada com IA")
    footer.append(f"Fonte: {meta['source']['author']}")
    _block(d, "  ·  ".join(footer), _font(28), 1800, "#cbd5e1", max_lines=2)
    return img


# ---------- saídas ----------

CLIP_MARKER = re.compile(r"^\[CLIPE\s+(\d+)\s*·\s*(\d+)\s*s\]\s*")


def clip_marker(visual_prompt: str) -> tuple[int, int, str] | None:
    """Lê a marcação '[CLIPE n · 8s]' no início do visual_prompt.

    Marca a cena que recebe um clipe gerado manualmente fora do repositório (sem API no motor,
    AGENTS.md regra 8). Devolve (número, segundos, prompt sem a marcação) ou None.
    """
    m = CLIP_MARKER.match(visual_prompt)
    return (int(m.group(1)), int(m.group(2)), visual_prompt[m.end():].strip()) if m else None


def _mmss(sec: float) -> str:
    return _ts(sec)[3:8]


def voiceover_marks(narration: str) -> str:
    """Marca pausas para locução: '/' pausa curta (vírgula), '//' pausa de frase."""
    s = re.sub(r"([.!?:;])\s+", r"\1 // ", narration.strip())
    s = re.sub(r",\s+", ", / ", s)
    return s + " //"


def fit_map(board: dict) -> list[tuple[float, float, int, str, str]]:
    """Mapa de encaixe: (início, fim, cena, fonte visual, o que entra), em ordem de tempo."""
    rows, t = [], 0.0
    for s in board["scenes"]:
        dur = float(s["duration_sec"])
        clip = clip_marker(s["visual_prompt"])
        layers = (s.get("visual_spec") or {}).get("layers") or []
        if layers:
            figs = ", ".join(dict.fromkeys(L["figure"] for L in layers))
            rest = ("Figuras por código", f"visual_spec: {figs}")
        else:
            rest = ("Cartela / B-roll", s.get("on_screen_text") or s["visual_prompt"][:60])
        if clip:
            n, secs, _ = clip
            used = min(float(secs), dur)
            rows.append((t, t + used, s["scene_number"], f"CLIPE {n} ({secs}s, gerado fora)",
                         "excede a cena: cortar" if secs > dur else "início da cena"))
            if dur - used > 0:
                rows.append((t + used, t + dur, s["scene_number"], *rest))
        else:
            rows.append((t, t + dur, s["scene_number"], *rest))
        t += dur
    return rows


def kit_markdown(meta: dict, board: dict, cues: list[Cue]) -> str:
    scenes = board["scenes"]
    out = [f"# Kit de produção: {meta['title']}", "",
           f"Status: `{meta['review']['status']}` · Formato {board['aspect_ratio']} · "
           f"Total {sum(s['duration_sec'] for s in scenes)}s", ""]
    pending = [f["claim"] for f in meta["fact_check"] if f["status"] == "pending"]
    if pending:
        out += ["> **Não publicar ainda.** Afirmações pendentes de verificação:", ""]
        out += [f"> - {c}" for c in pending] + [""]
    starts, t = [], 0
    for s in scenes:
        starts.append(t)
        t += s["duration_sec"]

    out += ["## 1. Roteiro marcado para locução", "",
            "`/` pausa curta · `//` pausa de frase · ritmo confortável: 2,3 a 2,7 palavras/s.", ""]
    for s, t0 in zip(scenes, starts):
        words = len(s["narration"].split())
        out += [f"**[{_mmss(t0)}] Cena {s['scene_number']} · {ACT_LABELS[s['act']]}** · "
                f"{s['duration_sec']}s · {words} palavras ({words / s['duration_sec']:.1f}/s)", "",
                f"> {voiceover_marks(s['narration'])}", ""]

    clips = [(clip_marker(s["visual_prompt"]), s, t0) for s, t0 in zip(scenes, starts)]
    clips = [(c, s, t0) for c, s, t0 in clips if c]
    out += ["## 2. Prompts de clipes (geração manual, fora do repositório)", ""]
    if not clips:
        out += ["Nenhuma cena marcada com `[CLIPE n · Xs]` no `visual_prompt`.", ""]
    for (n, secs, prompt), s, t0 in sorted(clips, key=lambda x: x[0][0]):
        out += [f"### Clipe {n} · {secs}s → Cena {s['scene_number']} "
                f"({_mmss(t0)}–{_mmss(t0 + s['duration_sec'])})", "", "```text", prompt, "```", "",
                f"- **Conferir antes de usar (guardrail):** {s['scientific_guardrail']}", ""]

    out += ["## 3. Mapa de encaixe", "",
            "| Início | Fim | Cena | Fonte visual | O que entra |", "|---|---|---|---|---|"]
    for a, b, n, src, what in fit_map(board):
        out.append(f"| {_mmss(a)} | {_mmss(b)} | {n} | {src} | {what} |")
    out += [""]

    out += ["## 4. Cenas em detalhe", ""]
    for s, t0 in zip(scenes, starts):
        out += [f"### Cena {s['scene_number']} · {ACT_LABELS[s['act']]} · {_mmss(t0)}–{_mmss(t0 + s['duration_sec'])}",
                f"- **Fala:** {s['narration']}",
                f"- **Texto na tela:** {s.get('on_screen_text', '—')}",
                f"- **Imagem ({s['visual_type']}):** {s['visual_prompt']}",
                f"- **Não pode:** {s['scientific_guardrail']}", ""]
    out += ["## Checklist de montagem",
            "- [ ] Narração gravada por pessoa (ou TTS aprovado), sem voz de pessoa real imitada",
            "- [ ] Legenda queimada (use `legendas.srt` como base)",
            "- [ ] Selo de revisão e aviso de IA visíveis",
            "- [ ] Link da fonte na descrição",
            "- [ ] Nenhuma marca real visível (área consumo)"]
    if clips:
        out += ["- [ ] Cada clipe conferido contra o guardrail da cena (sem texto, números ou diagramas inventados)",
                "- [ ] Clipes guardados no storage externo, não no Git (ADR 0002)"]
    return "\n".join(out + [""])


def build(ep_dir: Path, out_root: Path, audio: Path | None = None) -> Path:
    rep = validate.Report()
    validate.validate_episode(ep_dir, rep)
    if rep.errors:
        raise SystemExit("Episódio inválido; rode src/review/validate.py:\n" + "\n".join(rep.errors))

    meta = json.loads((ep_dir / "meta.json").read_text(encoding="utf-8"))
    board = json.loads((ep_dir / "storyboard.json").read_text(encoding="utf-8"))
    out = out_root / meta["area"] / meta["id"]
    frames = out / "frames"
    if frames.exists():
        shutil.rmtree(frames)
    frames.mkdir(parents=True)

    cues = build_timeline(board)
    (out / "legendas.srt").write_text(to_srt(cues), encoding="utf-8")
    (out / "kit-producao.md").write_text(kit_markdown(meta, board, cues), encoding="utf-8")

    concat = []
    for i, cue in enumerate(cues, 1):
        png = frames / f"{i:03}.png"
        render_frame(meta, cue).save(png)
        concat += [f"file '{png.resolve()}'", f"duration {cue.end - cue.start:.3f}"]
    concat.append(f"file '{(frames / f'{len(cues):03}.png').resolve()}'")  # exigência do concat demuxer

    if shutil.which("ffmpeg") is None:
        print("ffmpeg não encontrado: gerei frames, SRT e kit, mas não o MP4.")
        return out
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
        fh.write("\n".join(concat))
        list_file = fh.name
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", list_file]
    if audio:
        cmd += ["-i", str(audio), "-c:a", "aac", "-shortest"]
    # -t fixa a duração: versões do ffmpeg divergem no tempo do último quadro do concat.
    cmd += ["-t", f"{cues[-1].end:.3f}", "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
            "-movflags", "+faststart", str(out / "animatic.mp4")]
    subprocess.run(cmd, check=True)
    Path(list_file).unlink(missing_ok=True)
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode", type=Path, help="pasta content/<area>/<slug>")
    ap.add_argument("--audio", type=Path, help="narração gravada (opcional)")
    ap.add_argument("--out", type=Path, default=ROOT / "out")
    args = ap.parse_args(argv[1:])
    out = build(args.episode.resolve(), args.out, args.audio)
    print(f"Animatic gerado em {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
