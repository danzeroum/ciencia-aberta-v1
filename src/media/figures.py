"""Biblioteca de figuras vetoriais (desenhadas por código) para os episódios.

Cada figura é uma função registrada com @figure("nome") que recebe parâmetros e devolve um
sprite RGBA. Os episódios só citam o nome + parâmetros em storyboard.json -> visual_spec;
nenhum episódio desenha nada por conta própria. Para um tema novo, crie figuras novas aqui
(ver docs/adr/0004-motor-de-video-programatico.md) e elas ficam disponíveis para todos.

Convenções:
- Coordenadas em pixels do vídeo final (1080x1920). O desenho é feito em SS x maior e
  reduzido com LANCZOS, o que dá bordas suaves (antialias).
- Paleta em PALETTE; prefira tokens a cores soltas.
- Figuras de pessoas reais são proibidas (AGENTS.md, regra 4). Marcas também (regra 6).
"""
from __future__ import annotations

import math
import random
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from assets import font

SS = 3
PALETTE = {
    "ink": "#0f172a", "paper": "#ffffff", "cream": "#fff7ed", "muted": "#94a3b8",
    "yellow": "#facc15", "red": "#ef4444", "orange": "#f97316", "blue": "#3b82f6",
    "green": "#22c55e", "teal": "#14b8a6", "purple": "#a855f7", "pink": "#ec4899",
    "sky": "#38bdf8", "brown": "#92400e",
}
REGISTRY: dict[str, Callable[..., Image.Image]] = {}


def color(c: str) -> str:
    return PALETTE.get(c, c)


def figure(name: str, shadow: bool = True):
    def deco(fn):
        def wrapped(**params):
            img = fn(**{k: v for k, v in params.items() if k != "shadow"})
            return add_shadow(img) if params.get("shadow", shadow) else img
        wrapped.__name__ = fn.__name__
        wrapped.__doc__ = fn.__doc__
        REGISTRY[name] = wrapped
        return wrapped
    return deco


class Pen:
    """Canvas supersampled: desenha em coordenadas finais, armazena em SS x."""

    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.img = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def _s(self, *v):
        return [x * SS for x in v]

    def _drawer(self, *cols):
        """ImageDraw substitui pixels; cor com alpha < 255 precisa de camada + alpha_composite."""
        if any(isinstance(c, str) and color(c).startswith("#") and len(color(c)) == 9 for c in cols if c):
            tmp = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
            return ImageDraw.Draw(tmp), lambda: self.img.alpha_composite(tmp)
        return self.d, lambda: None

    def rrect(self, x0, y0, x1, y1, r, fill=None, outline=None, width=0):
        d, flush = self._drawer(fill, outline)
        d.rounded_rectangle(self._s(x0, y0, x1, y1), radius=r * SS, fill=fill and color(fill),
                            outline=outline and color(outline), width=int(width * SS))
        flush()

    def rect(self, x0, y0, x1, y1, fill=None):
        d, flush = self._drawer(fill)
        d.rectangle(self._s(x0, y0, x1, y1), fill=color(fill))
        flush()

    def ellipse(self, x0, y0, x1, y1, fill=None, outline=None, width=0):
        d, flush = self._drawer(fill, outline)
        d.ellipse(self._s(x0, y0, x1, y1), fill=fill and color(fill),
                  outline=outline and color(outline), width=int(width * SS))
        flush()

    def circle(self, cx, cy, r, **kw):
        self.ellipse(cx - r, cy - r, cx + r, cy + r, **kw)

    def poly(self, pts, fill=None, outline=None, width=0):
        d, flush = self._drawer(fill, outline)
        d.polygon([(x * SS, y * SS) for x, y in pts], fill=fill and color(fill),
                  outline=outline and color(outline), width=int(width * SS))
        flush()

    def line(self, pts, fill, width, joint="curve"):
        self.d.line([(x * SS, y * SS) for x, y in pts], fill=color(fill), width=int(width * SS), joint=joint)
        r = width / 2
        for x, y in (pts[0], pts[-1]):  # pontas arredondadas
            self.circle(x, y, r, fill=fill)

    def arc(self, x0, y0, x1, y1, start, end, fill, width):
        self.d.arc(self._s(x0, y0, x1, y1), start, end, fill=color(fill), width=int(width * SS))

    def text(self, x, y, s, size, fill="paper", weight="bold", anchor="mm", stroke=0, stroke_fill="ink"):
        self.d.text((x * SS, y * SS), s, font=font(size * SS, weight), fill=color(fill), anchor=anchor,
                    stroke_width=int(stroke * SS), stroke_fill=color(stroke_fill))

    def text_w(self, s, size, weight="bold") -> float:
        return font(size * SS, weight).getlength(s) / SS

    def paste(self, sprite: Image.Image, cx, cy):
        big = sprite.resize((sprite.width * SS, sprite.height * SS), Image.LANCZOS)
        self.img.alpha_composite(big, (int(cx * SS - big.width / 2), int(cy * SS - big.height / 2)))

    def done(self) -> Image.Image:
        return self.img.resize((self.w, self.h), Image.LANCZOS)


def add_shadow(img: Image.Image, blur=14, offset=(0, 12), alpha=0.35) -> Image.Image:
    pad = blur * 3
    out = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    a = img.getchannel("A").point(lambda v: int(v * alpha))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 255))
    sh.putalpha(a)
    out.alpha_composite(sh, (pad + offset[0], pad + offset[1]))
    out = out.filter(ImageFilter.GaussianBlur(blur))
    out.alpha_composite(img, (pad, pad))
    return out


def wrap(text: str, size: int, max_w: float, weight="bold") -> list[str]:
    f = font(size, weight)
    lines = []
    for para in text.split("\n"):
        cur = ""
        for w in para.split():
            t = f"{cur} {w}".strip()
            if cur and f.getlength(t) > max_w:
                lines.append(cur)
                cur = w
            else:
                cur = t
        lines.append(cur)
    return lines


def vgradient(w: int, h: int, top: str, bottom: str) -> Image.Image:
    t = np.array(Image.new("RGB", (1, 1), color(top)).getpixel((0, 0)), dtype=float)
    b = np.array(Image.new("RGB", (1, 1), color(bottom)).getpixel((0, 0)), dtype=float)
    k = np.linspace(0, 1, h)[:, None]
    col = (t * (1 - k) + b * k).astype(np.uint8)
    arr = np.repeat(col[:, None, :], w, axis=1)
    return Image.fromarray(arr, "RGB").convert("RGBA")


# ======================= texto e UI =======================

@figure("text", shadow=False)
def text(text: str, size: int = 64, color_: str = "paper", weight: str = "extrabold",
         max_width: int = 940, align: str = "center", stroke: int = 0, highlight: str | None = None,
         **kw):
    """Bloco de texto com quebra automática. `highlight` pinta um marca-texto atrás."""
    c = kw.get("color", color_)
    lines = wrap(text, size, max_width, weight)
    if kw.get("balance") and len(lines) > 1:  # linhas de tamanho parecido, sem palavra órfã
        lo, hi = 50, max_width
        while hi - lo > 4:
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if len(wrap(text, size, mid, weight)) > len(lines) else (lo, mid)
        lines = wrap(text, size, hi, weight)
    lh = int(size * 1.18)
    w = int(max(font(size, weight).getlength(l) for l in lines)) + 40 + stroke * 2
    h = lh * len(lines) + 30
    p = Pen(w, h)
    for i, ln in enumerate(lines):
        y = 15 + lh * i + lh / 2
        x = {"center": w / 2, "left": 20, "right": w - 20}[align]
        anchor = {"center": "mm", "left": "lm", "right": "rm"}[align]
        if highlight:
            lw = p.text_w(ln, size, weight)
            x0 = x - lw / 2 if align == "center" else (x if align == "left" else x - lw)
            p.rrect(x0 - 12, y - size * 0.42, x0 + lw + 12, y + size * 0.5, 10, fill=highlight)
        p.text(x, y, ln, size, fill=c, weight=weight, anchor=anchor, stroke=stroke)
    return p.done()


@figure("chip")
def chip(text: str, bg: str = "yellow", fg: str = "ink", size: int = 44, icon: str | None = None):
    """Etiqueta em pílula. icon: 'check', 'x', 'warn', 'neq' ou None."""
    tw = Pen(1, 1).text_w(text, size)
    iw = size * 1.1 if icon else 0
    w, h = int(tw + iw + size * 1.4), int(size * 1.9)
    p = Pen(w, h)
    p.rrect(0, 0, w, h, h / 2, fill=bg)
    x = size * 0.7
    if icon:
        cx, cy, r = x + size * 0.4, h / 2, size * 0.42
        if icon == "check":
            p.line([(cx - r * .6, cy), (cx - r * .1, cy + r * .5), (cx + r * .7, cy - r * .5)], fg, size * .14)
        elif icon == "x":
            p.line([(cx - r * .55, cy - r * .55), (cx + r * .55, cy + r * .55)], fg, size * .14)
            p.line([(cx - r * .55, cy + r * .55), (cx + r * .55, cy - r * .55)], fg, size * .14)
        elif icon == "warn":
            p.poly([(cx, cy - r), (cx + r, cy + r * .8), (cx - r, cy + r * .8)], fill=fg)
            p.text(cx, cy + r * .2, "!", size * .7, fill=bg)
        elif icon == "neq":
            p.text(cx, cy, "≠", size * 1.1, fill=fg)
        x += iw
    p.text(x + tw / 2, h / 2 + size * 0.04, text, size, fill=fg)
    return p.done()


@figure("headline", shadow=False)
def headline(text: str, size: int = 68):
    """Título da cena (vem de on_screen_text): branco com contorno."""
    return REGISTRY["text"](text=text, size=size, color="paper", weight="extrabold", max_width=960, balance=True)


@figure("logo")
def logo(size: int = 1.0):
    """Marca Ciência Aberta: lupa estilizada com faísca + nome."""
    s = size
    w, h = int(640 * s), int(170 * s)
    p = Pen(w, h)
    cx, cy, r = 85 * s, 80 * s, 52 * s
    p.circle(cx, cy, r, fill="yellow")
    p.circle(cx, cy, r * .62, fill="ink")
    p.line([(cx + r * .7, cy + r * .7), (cx + r * 1.35, cy + r * 1.35)], "yellow", 18 * s)
    p.poly([(cx, cy - 22 * s), (cx + 7 * s, cy - 7 * s), (cx + 22 * s, cy), (cx + 7 * s, cy + 7 * s),
            (cx, cy + 22 * s), (cx - 7 * s, cy + 7 * s), (cx - 22 * s, cy), (cx - 7 * s, cy - 7 * s)], fill="yellow")
    p.text(175 * s, 62 * s, "Ciência", 62 * s, anchor="lm", weight="extrabold")
    p.text(175 * s, 122 * s, "Aberta", 62 * s, fill="yellow", anchor="lm", weight="extrabold")
    return p.done()


@figure("bubble")
def bubble(text: str, size: int = 46, bg: str = "paper", fg: str = "ink", tail: str = "left"):
    """Balão de fala."""
    lines = wrap(text, size, 560)
    lh = size * 1.2
    w = int(max(Pen(1, 1).text_w(l, size) for l in lines) + size * 1.6)
    h = int(lh * len(lines) + size * 1.2)
    p = Pen(w, h + 40)
    p.rrect(0, 0, w, h, 36, fill=bg)
    tx = w * (0.25 if tail == "left" else 0.75)
    p.poly([(tx - 30, h - 2), (tx + 30, h - 2), (tx - 10 if tail == "left" else tx + 10, h + 38)], fill=bg)
    for i, ln in enumerate(lines):
        p.text(w / 2, size * 0.6 + lh * i + lh / 2, ln, size, fill=fg)
    return p.done()


@figure("arrow")
def arrow(length: int = 220, direction: str = "down", fill: str = "yellow", width: int = 26):
    """Seta reta. direction: up, down, left, right."""
    L, hw = length, width * 1.6
    p = Pen(int(L + hw * 2), int(L + hw * 2)) if direction in ("left", "right") else Pen(int(hw * 2 + 10), int(L + 10))
    if direction in ("down", "up"):
        cx = p.w / 2
        y0, y1 = (5, L - hw) if direction == "down" else (L, hw + 5)
        p.line([(cx, y0), (cx, y1)], fill, width)
        tip = L + 3 if direction == "down" else 5
        base = y1
        p.poly([(cx - hw, base), (cx + hw, base), (cx, tip)], fill=fill)
    else:
        cy = p.h / 2
        x0, x1 = (hw, L) if direction == "right" else (L + hw, hw * 2)
        p.line([(x0, cy), (x1, cy)], fill, width)
        tip = L + hw if direction == "right" else hw
        p.poly([(x1, cy - hw), (x1, cy + hw), (tip, cy)], fill=fill)
    return p.done()


# ======================= consumo / rótulos =======================

def _magnifier(p: Pen, cx, cy, r, col="ink", width=None):
    width = width or r * 0.32
    p.circle(cx, cy, r, outline=col, width=width)
    p.line([(cx + r * .72, cy + r * .72), (cx + r * 1.55, cy + r * 1.55)], col, width * 1.15)


@figure("lupa_alto_em")
def lupa_alto_em(nutrients: list[str] = ("AÇÚCAR ADICIONADO", "GORDURA SATURADA", "SÓDIO"), width: int = 360):
    """Selo frontal 'ALTO EM' (ilustração; conferir fidelidade ao Anexo XVII da IN 75/2020)."""
    W = width
    s = W / 360
    head_h, bar_h, gap, pad = 92 * s, 58 * s, 8 * s, 10 * s
    H = int(head_h + len(nutrients) * (bar_h + gap) + pad)
    p = Pen(int(W), H)
    p.rect(0, 0, W, H, fill="paper")
    bw = 6 * s
    p.d.rectangle([0, 0, W * SS - 1, H * SS - 1], outline=color("ink"), width=int(bw * SS))
    _magnifier(p, 52 * s, 42 * s, 22 * s, width=8 * s)
    p.text(98 * s, 47 * s, "ALTO EM", 44 * s, fill="ink", anchor="lm", weight="extrabold")
    y = head_h
    for n in nutrients:
        p.rect(pad, y, W - pad, y + bar_h, fill="ink")
        fs = 30 * s
        while p.text_w(n, fs) > W - pad * 2 - 20 * s:
            fs -= 1
        p.text(W / 2, y + bar_h / 2, n, fs, fill="paper", weight="extrabold")
        y += bar_h + gap
    return p.done()


def _chips_pattern(p: Pen, x0, y0, x1, y1, seed=3, col="#fde68a"):
    rnd = random.Random(seed)
    for _ in range(9):
        cx, cy = rnd.uniform(x0 + 30, x1 - 30), rnd.uniform(y0 + 30, y1 - 30)
        r = rnd.uniform(22, 38)
        a = rnd.uniform(0, math.pi)
        pts = [(cx + r * math.cos(a + k * 2.1) * (1 + .15 * (k % 2)), cy + r * .7 * math.sin(a + k * 2.1))
               for k in range(3)]
        p.poly(pts, fill=col, outline="#b45309", width=3)


@figure("package")
def package(color_: str = "orange", label: str = "SALGADINHO", side: str = "front", w: int = 440,
            h: int = 600, seed: int = 3, ingredients: list[str] | None = None, **kw):
    """Embalagem genérica tipo pouch, SEM marca. side='back' mostra a lista de ingredientes."""
    c = kw.get("color", color_)
    p = Pen(w, h)
    teeth = 14
    zig_top = [(i * w / teeth, 0 if i % 2 == 0 else 16) for i in range(teeth + 1)]
    zig_bot = [(w - i * w / teeth, h if i % 2 == 0 else h - 16) for i in range(teeth + 1)]
    body = zig_top + [(w, 40), (w - 8, h - 40)] + zig_bot + [(8, h - 40), (0, 40)]
    p.poly(body, fill=c if side == "front" else "cream")
    shade = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.rectangle([0, 0, int(w * .12 * SS), h * SS], fill=(0, 0, 0, 40))
    sd.rectangle([int(w * .88 * SS), 0, w * SS, h * SS], fill=(0, 0, 0, 55))
    sd.rectangle([int(w * .2 * SS), 0, int(w * .27 * SS), h * SS], fill=(255, 255, 255, 45))
    mask = p.img.getchannel("A")
    shade.putalpha(Image.fromarray(np.minimum(np.array(shade.getchannel("A")), np.array(mask))))
    p.img.alpha_composite(shade)
    p.rect(0, 36, w, 52, fill="#00000022")
    p.rect(0, h - 52, w, h - 36, fill="#00000022")
    if side == "front":
        p.rrect(40, 90, w - 40, 190, 24, fill="paper")
        fs = 54
        while p.text_w(label, fs) > w - 110:
            fs -= 2
        p.text(w / 2, 141, label, fs, fill=c, weight="extrabold")
        p.ellipse(60, 230, w - 60, h - 110, fill="#ffffff40")
        _chips_pattern(p, 80, 250, w - 80, h - 130, seed=seed)
    else:
        p.text(w / 2, 100, "INGREDIENTES", 36, fill="ink", weight="extrabold")
        items = ingredients or ["Farinha de trigo", "Gordura vegetal", "Amido", "Sal", "Aromatizante"]
        y = 160
        for it in items:
            p.text(60, y, it + ",", 30, fill="ink", weight="medium", anchor="lm")
            y += 50
        for k in range(5):
            p.rrect(60, y + k * 34, w - 60 - (k % 3) * 60, y + k * 34 + 14, 7, fill="#cbd5e1")
    return p.done()


@figure("nutrient_icon")
def nutrient_icon(kind: str = "sugar", label: str | None = None, size: int = 240):
    """Ícone redondo de nutriente: kind = sugar | fat | salt."""
    s = size / 240
    lab = label if label is not None else {"sugar": "Açúcar\nadicionado", "fat": "Gordura\nsaturada", "salt": "Sódio"}[kind]
    lines = lab.split("\n")
    H = int(size + 30 * s + len(lines) * 46 * s)
    p = Pen(size, H)
    bg = {"sugar": "pink", "fat": "yellow", "salt": "sky"}[kind]
    cx = cy = size / 2
    p.circle(cx, cy, size / 2 - 4, fill=bg)
    p.circle(cx, cy, size / 2 - 22 * s, fill="#ffffff30")
    if kind == "sugar":
        for dx, dy in ((-28, 18), (28, 18), (0, -26)):
            x, y = cx + dx * s, cy + dy * s
            r = 34 * s
            p.poly([(x - r, y - r * .55), (x, y - r), (x + r, y - r * .55), (x, y - r * .1)], fill="paper")
            p.poly([(x - r, y - r * .55), (x, y - r * .1), (x, y + r * .8), (x - r, y + r * .35)], fill="#e2e8f0")
            p.poly([(x + r, y - r * .55), (x, y - r * .1), (x, y + r * .8), (x + r, y + r * .35)], fill="#cbd5e1")
    elif kind == "fat":
        pts = []
        for k in range(60):
            t = k / 59 * 2 * math.pi
            x = 62 * math.sin(t) * (1 - .0)
            y = -80 * math.cos(t) if math.cos(t) > 0 else -55 * math.cos(t)
            x *= (1 - max(0, math.cos(t)) * .75)
            pts.append((cx + x * s, cy + 10 * s + y * s))
        p.poly(pts, fill="#fef3c7", outline="#b45309", width=6 * s)
        p.ellipse(cx - 30 * s, cy + 5 * s, cx - 10 * s, cy + 40 * s, fill="#ffffffaa")
    else:
        p.rrect(cx - 48 * s, cy - 30 * s, cx + 48 * s, cy + 82 * s, 26 * s, fill="paper", outline="ink", width=6 * s)
        p.ellipse(cx - 44 * s, cy - 78 * s, cx + 44 * s, cy - 6 * s, fill="#cbd5e1", outline="ink", width=6 * s)
        p.rect(cx - 48 * s, cy - 44 * s, cx + 48 * s, cy - 30 * s, fill="#cbd5e1")
        for dx in (-18, 0, 18):
            p.circle(cx + dx * s, cy - 56 * s, 5 * s, fill="ink")
        p.text(cx, cy + 30 * s, "SAL", 30 * s, fill="ink", weight="extrabold")
    for i, ln in enumerate(lines):
        p.text(size / 2, size + 30 * s + i * 46 * s, ln, 40 * s, weight="bold")
    return p.done()


@figure("per100")
def per100():
    """Cartão 'por 100 g ou 100 mL' com peso e copo medidor."""
    w, h = 760, 360
    p = Pen(w, h)
    p.rrect(0, 0, w, h, 40, fill="paper")
    # peso
    cx, cy = 190, 165
    p.poly([(cx - 90, cy + 95), (cx + 90, cy + 95), (cx + 62, cy - 45), (cx - 62, cy - 45)], fill="ink")
    p.circle(cx, cy - 62, 28, outline="ink", width=12)
    p.text(cx, cy + 30, "100 g", 46, fill="paper", weight="extrabold")
    # copo medidor
    cx = 570
    p.poly([(cx - 80, cy - 90), (cx + 80, cy - 90), (cx + 64, cy + 95), (cx - 64, cy + 95)], fill="#e0f2fe",
           outline="ink", width=8)
    p.poly([(cx - 72, cy - 10), (cx + 72, cy - 10), (cx + 64, cy + 91), (cx - 64, cy + 91)], fill="sky")
    for k in range(3):
        p.line([(cx + 34, cy - 70 + k * 26), (cx + 60, cy - 70 + k * 26)], "ink", 6)
    p.text(cx, cy + 42, "100 mL", 34, fill="paper", weight="extrabold")
    p.text(380, cy, "ou", 44, fill="muted", weight="bold")
    p.text(w / 2, h - 36, "sempre na mesma medida", 34, fill="ink", weight="semibold")
    return p.done()


@figure("ingredients_card")
def ingredients_card(items: list[str] = ("Farinha de trigo", "Gordura vegetal", "Amido", "Sal", "Aromatizante"),
                     highlight_first: bool = False, width: int = 640):
    """Cartão da lista de ingredientes (genérica, nunca de produto real)."""
    lh = 74
    h = 130 + lh * len(items) + 30
    p = Pen(width, h)
    p.rrect(0, 0, width, h, 36, fill="cream")
    p.text(width / 2, 70, "INGREDIENTES", 44, fill="ink", weight="extrabold")
    for i, it in enumerate(items):
        y = 130 + lh * i + lh / 2
        if highlight_first and i == 0:
            p.rrect(30, y - lh / 2 + 6, width - 30, y + lh / 2 - 6, 18, fill="yellow")
        p.circle(66, y, 10, fill="ink")
        p.text(96, y, it, 40, fill="ink", weight="semibold" if i else "bold", anchor="lm")
    return p.done()


@figure("order_bar")
def order_bar(height: int = 520, top: str = "MAIS", bottom: str = "MENOS"):
    """Barra vertical de quantidade: grossa em cima, fina embaixo."""
    w = 200
    p = Pen(w, height + 120)
    p.text(w / 2, 30, top, 38, fill="yellow", weight="extrabold")
    y0, y1 = 70, height + 40
    p.poly([(w / 2 - 60, y0), (w / 2 + 60, y0), (w / 2 + 6, y1), (w / 2 - 6, y1)], fill="yellow")
    p.text(w / 2, y1 + 45, bottom, 38, fill="muted", weight="extrabold")
    return p.done()


@figure("check_item")
def check_item(text: str, checked: bool = False, width: int = 880, size: int = 50):
    """Linha de checklist; desenhe a versão checked=True por cima para 'marcar'."""
    h = int(size * 2.4)
    p = Pen(width, h)
    p.rrect(0, 0, width, h, h * .3, fill="paper")
    bx = 34 + size * .55
    p.rrect(34, h / 2 - size * .55, 34 + size * 1.1, h / 2 + size * .55, 14,
            fill="green" if checked else None, outline="ink" if not checked else "green", width=6)
    if checked:
        cx, cy, r = bx, h / 2, size * .45
        p.line([(cx - r * .6, cy), (cx - r * .1, cy + r * .5), (cx + r * .7, cy - r * .5)], "paper", size * .16)
    p.text(34 + size * 1.6, h / 2, text, size, fill="ink", anchor="lm", weight="bold")
    return p.done()


@figure("stopwatch")
def stopwatch(label: str = "10 s", size: int = 300):
    s = size / 300
    p = Pen(size, int(size * 1.12))
    cx, cy, r = size / 2, size * .62, size * .44
    p.rrect(cx - 26 * s, 0, cx + 26 * s, 34 * s, 8 * s, fill="red")
    p.rect(cx - 10 * s, 30 * s, cx + 10 * s, cy - r + 4, fill="ink")
    p.circle(cx, cy, r, fill="paper", outline="ink", width=14 * s)
    p.d.pieslice([(cx - r * .82) * SS, (cy - r * .82) * SS, (cx + r * .82) * SS, (cy + r * .82) * SS],
                 -90, -30, fill=color("yellow"))
    p.text(cx, cy + 6 * s, label, 66 * s, fill="ink", weight="extrabold")
    return p.done()


@figure("doc_card")
def doc_card(title: str = "RDC 429/2020", subtitle: str = "Anvisa", width: int = 760):
    h = 190
    p = Pen(width, h)
    p.rrect(0, 0, width, h, 32, fill="paper")
    x0, y0 = 40, 30
    p.poly([(x0, y0), (x0 + 82, y0), (x0 + 112, y0 + 30), (x0 + 112, y0 + 130), (x0, y0 + 130)], fill="#e2e8f0",
           outline="ink", width=5)
    for k in range(4):
        p.line([(x0 + 20, y0 + 52 + k * 20), (x0 + 92 - (k % 2) * 20, y0 + 52 + k * 20)], "muted", 6)
    ts, ss = 54, 34
    while p.text_w(title, ts) > width - 230:
        ts -= 1
    while p.text_w(subtitle, ss, "semibold") > width - 230:
        ss -= 1
    p.text(190, 78, title, ts, fill="ink", anchor="lm", weight="extrabold")
    p.text(190, 136, subtitle, ss, fill="#475569", anchor="lm", weight="semibold")
    return p.done()


@figure("starburst")
def starburst(text: str = "SUPER\nCROCANTE!", fill: str = "yellow", fg: str = "red", size: int = 300, spikes: int = 16):
    """Selo de propaganda (o 'marketing da frente')."""
    p = Pen(size, size)
    c = size / 2
    pts = [(c + (c - 4 if k % 2 == 0 else c * .78) * math.cos(math.pi * k / spikes),
            c + (c - 4 if k % 2 == 0 else c * .78) * math.sin(math.pi * k / spikes)) for k in range(spikes * 2)]
    p.poly(pts, fill=fill)
    lines = text.split("\n")
    fs = size * .13
    for i, ln in enumerate(lines):
        p.text(c, c + (i - (len(lines) - 1) / 2) * fs * 1.1, ln, fs, fill=fg, weight="extrabold")
    return p.done()


@figure("shelf", shadow=False)
def shelf(width: int = 1080, rows: int = 3, seed: int = 7, dim: float = 0.0):
    """Gôndola de mercado com embalagens genéricas (fundo)."""
    rnd = random.Random(seed)
    row_h = 300
    h = rows * row_h
    p = Pen(width, h)
    cols = ["orange", "red", "blue", "green", "purple", "pink", "teal", "yellow", "sky"]
    for r in range(rows):
        base = (r + 1) * row_h - 30
        x = 10
        while x < width - 60:
            bw = rnd.randint(90, 150)
            bh = rnd.randint(150, 240)
            c = rnd.choice(cols)
            if rnd.random() < .5:
                p.rrect(x, base - bh, x + bw, base, 10, fill=c)
                p.rrect(x + 12, base - bh + 20, x + bw - 12, base - bh + 60, 8, fill="#ffffffcc")
            else:
                p.poly([(x, base - bh + 10), (x + bw, base - bh + 10), (x + bw - 6, base), (x + 6, base)], fill=c)
                p.rect(x, base - bh, x + bw, base - bh + 14, fill="#00000033")
                p.circle(x + bw / 2, base - bh / 2, bw * .28, fill="#ffffff55")
            x += bw + rnd.randint(8, 18)
        p.rect(0, base, width, base + 26, fill="#cbd5e1")
        p.rect(0, base + 26, width, base + 34, fill="#64748b")
    img = p.done()
    if dim:
        veil = Image.new("RGBA", img.size, (10, 15, 35, int(255 * dim)))
        img = Image.alpha_composite(img, Image.composite(veil, Image.new("RGBA", img.size), img.getchannel("A")))
    return img


# ======================= trânsito (metáfora do radar) =======================

@figure("road", shadow=False)
def road(width: int = 1240, height: int = 360):
    p = Pen(width, height)
    p.rect(0, 0, width, 40, fill="#94a3b8")
    p.rect(0, 40, width, height - 40, fill="#334155")
    p.rect(0, height - 40, width, height, fill="#94a3b8")
    y = height / 2 + 10
    for x in range(0, width, 140):
        p.rrect(x, y - 7, x + 80, y + 7, 7, fill="paper")
    return p.done()


@figure("car")
def car(color_: str = "blue", width: int = 340, **kw):
    """Carro em vista lateral, virado para a direita."""
    c = kw.get("color", color_)
    s = width / 340
    h = int(170 * s)
    p = Pen(width, h)
    p.rrect(10 * s, 60 * s, 330 * s, 130 * s, 34 * s, fill=c)
    p.poly([(80 * s, 64 * s), (115 * s, 12 * s), (225 * s, 12 * s), (270 * s, 64 * s)], fill=c)
    p.poly([(98 * s, 60 * s), (124 * s, 24 * s), (165 * s, 24 * s), (165 * s, 60 * s)], fill="#bae6fd")
    p.poly([(178 * s, 60 * s), (178 * s, 24 * s), (218 * s, 24 * s), (252 * s, 60 * s)], fill="#bae6fd")
    p.rrect(300 * s, 78 * s, 330 * s, 96 * s, 8 * s, fill="yellow")
    p.rrect(10 * s, 80 * s, 30 * s, 98 * s, 6 * s, fill="red")
    for wx in (82, 258):
        p.circle(wx * s, 130 * s, 34 * s, fill="ink")
        p.circle(wx * s, 130 * s, 14 * s, fill="#cbd5e1")
    return p.done()


@figure("speed_camera")
def speed_camera(limit: str = "60", height: int = 620):
    s = height / 620
    w = int(260 * s)
    p = Pen(w, height)
    cx = w / 2
    p.rect(cx - 10 * s, 160 * s, cx + 10 * s, height, fill="#64748b")
    p.rrect(cx - 110 * s, 40 * s, cx + 110 * s, 190 * s, 26 * s, fill="#e2e8f0", outline="ink", width=6 * s)
    p.circle(cx - 30 * s, 115 * s, 44 * s, fill="ink")
    p.circle(cx - 30 * s, 115 * s, 22 * s, fill="#1e3a8a")
    p.circle(cx - 38 * s, 107 * s, 7 * s, fill="paper")
    p.circle(cx + 64 * s, 82 * s, 14 * s, fill="red")
    p.circle(cx, 300 * s, 72 * s, fill="paper", outline="red", width=16 * s)
    p.text(cx, 302 * s, limit, 60 * s, fill="ink", weight="extrabold")
    return p.done()


@figure("flash", shadow=False)
def flash(size: int = 520):
    """Clarão radial (flash do radar)."""
    y, x = np.mgrid[-1:1:size * 1j, -1:1:size * 1j]
    r = np.sqrt(x ** 2 + y ** 2)
    a = np.clip(1 - r, 0, 1) ** 1.6
    rays = (0.5 + 0.5 * np.cos(np.arctan2(y, x) * 10)) * np.clip(1 - r, 0, 1) ** 3
    alpha = np.clip(a + rays * .6, 0, 1)
    arr = np.zeros((size, size, 4), np.uint8)
    arr[..., 0] = 255
    arr[..., 1] = 250
    arr[..., 2] = 200
    arr[..., 3] = (alpha * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


# ======================= fundo =======================

@figure("glow", shadow=False)
def glow(color_: str = "purple", size: int = 700, strength: float = .35, **kw):
    """Mancha de luz suave para dar profundidade ao fundo."""
    c = Image.new("RGB", (1, 1), color(kw.get("color", color_))).getpixel((0, 0))
    y, x = np.mgrid[-1:1:size * 1j, -1:1:size * 1j]
    a = np.clip(1 - np.sqrt(x ** 2 + y ** 2), 0, 1) ** 2 * strength
    arr = np.zeros((size, size, 4), np.uint8)
    arr[..., :3] = c
    arr[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")
