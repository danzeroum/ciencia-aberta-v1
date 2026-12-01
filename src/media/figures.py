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
                     highlight_first: bool = False, width: int = 640, highlight: list[int] | None = None,
                     highlight_color: str = "yellow"):
    """Cartão da lista de ingredientes (genérica, nunca de produto real). highlight = índices marcados."""
    marked = set(highlight or []) | ({0} if highlight_first else set())
    lh = 74
    h = 130 + lh * len(items) + 30
    p = Pen(width, h)
    p.rrect(0, 0, width, h, 36, fill="cream")
    p.text(width / 2, 70, "INGREDIENTES", 44, fill="ink", weight="extrabold")
    for i, it in enumerate(items):
        y = 130 + lh * i + lh / 2
        if i in marked:
            p.rrect(30, y - lh / 2 + 6, width - 30, y + lh / 2 - 6, 18, fill=highlight_color)
        p.circle(66, y, 10, fill="ink")
        fs = 40
        while p.text_w(it, fs) > width - 130:
            fs -= 1
        p.text(96, y, it, fs, fill="ink", weight="semibold" if i else "bold", anchor="lm")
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
    fs = size * .2
    while fs > 8 and max(p.text_w(l, fs) for l in lines) > size * .6:
        fs -= 1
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


# ======================= corpo humano (metáforas, não anatomia exata) =======================

def _heart_pts(cx, cy, r, n=80):
    pts = []
    for k in range(n):
        t = 2 * math.pi * k / n
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * r / 16, cy + y * r / 16))
    return pts


@figure("heart")
def heart(size: int = 300, color_: str = "red", **kw):
    """Coração estilizado (símbolo, não órgão anatômico)."""
    c = kw.get("color", color_)
    p = Pen(size, size)
    r = size * 0.46
    p.poly(_heart_pts(size / 2, size * 0.5, r), fill=c)
    p.ellipse(size * .25, size * .22, size * .40, size * .38, fill="#ffffff66")
    return p.done()


@figure("artery")
def artery(width: int = 940, height: int = 300, plaque: float = 0.0, seed: int = 2):
    """Vaso sanguíneo em corte: paredes, sangue e células. plaque (0–1) estreita o caminho."""
    p = Pen(width, height)
    wall = height * 0.16
    p.rrect(0, 0, width, height, height * .2, fill="#fda4af")
    p.rect(0, wall, width, height - wall, fill="#7f1d1d")
    lumen_top, lumen_bot = wall, height - wall
    if plaque > 0:
        depth = (lumen_bot - lumen_top) * 0.36 * plaque
        for y0, sign in ((lumen_top, 1), (lumen_bot, -1)):
            pts = []
            for k in range(41):
                x = width * (0.12 + 0.76 * k / 40)
                bump = math.sin(math.pi * k / 40) ** 1.5
                pts.append((x, y0 + sign * depth * bump))
            pts += [(width * .88, y0), (width * .12, y0)]
            p.poly(pts, fill="#fde047", outline="#ca8a04", width=3)
    rnd = random.Random(seed)
    mid, half = height / 2, (lumen_bot - lumen_top) / 2
    for _ in range(int(width / 60)):
        x = rnd.uniform(30, width - 30)
        squeeze = (0.36 * plaque * math.sin(math.pi * min(1, max(0, (x / width - .12) / .76))) ** 1.5) if plaque else 0
        lim = half * (1 - squeeze) - 24
        y = mid + rnd.uniform(-max(4, lim), max(4, lim))
        p.ellipse(x - 22, y - 14, x + 22, y + 14, fill="#ef4444", outline="#b91c1c", width=3)
        p.ellipse(x - 9, y - 5, x + 9, y + 5, fill="#dc2626")
    return p.done()


@figure("gauge")
def gauge(size: int = 420, label: str = "PRESSÃO"):
    """Mostrador semicircular verde → amarelo → vermelho. Use com gauge_needle no mesmo x, y."""
    p = Pen(size, size)
    c, r = size / 2, size * 0.46
    p.circle(c, c, r + 10, fill="paper")
    for a0, a1, col in ((180, 240, "green"), (240, 300, "yellow"), (300, 360, "red")):
        p.arc(c - r + 22, c - r + 22, c + r - 22, c + r - 22, a0, a1, col, 34)
    p.rect(c - r - 12, c + 4, c + r + 12, c + r + 12, fill="#00000000")
    p.text(c, c + r * .42, label, size * .085, fill="ink", weight="extrabold")
    p.circle(c, c, size * .04, fill="ink")
    return p.done()


@figure("gauge_needle", shadow=False)
def gauge_needle(length: int = 170):
    """Ponteiro centrado no pivô: gire com 'rot' (−90 = esquerda, 0 = topo, 90 = direita)."""
    s = int(length * 2 + 20)
    p = Pen(s, s)
    c = s / 2
    p.poly([(c - 10, c), (c + 10, c), (c, c - length)], fill="ink")
    p.circle(c, c, 18, fill="ink")
    return p.done()


@figure("water_drop")
def water_drop(size: int = 120, color_: str = "sky", **kw):
    c = kw.get("color", color_)
    p = Pen(size, int(size * 1.3))
    cx, cy, r = size / 2, size * .82, size * .4
    p.circle(cx, cy, r, fill=c)
    p.poly([(cx - r * .92, cy - r * .35), (cx, 4), (cx + r * .92, cy - r * .35)], fill=c)
    p.ellipse(cx - r * .5, cy - r * .4, cx - r * .15, cy + r * .1, fill="#ffffffaa")
    return p.done()


@figure("tooth")
def tooth(size: int = 300, cavity: bool = False):
    """Dente molar estilizado; cavity=True mostra cárie."""
    s = size / 300
    p = Pen(size, int(size * 1.15))
    pts = [(40, 60), (70, 20), (120, 40), (150, 30), (180, 40), (230, 20), (260, 60), (262, 150), (240, 200),
           (225, 320), (200, 330), (180, 230), (150, 215), (120, 230), (100, 330), (75, 320), (60, 200), (38, 150)]
    p.poly([(x * s, y * s) for x, y in pts], fill="paper", outline="#cbd5e1", width=6 * s)
    p.ellipse(70 * s, 60 * s, 110 * s, 120 * s, fill="#e0f2fe")
    if cavity:
        p.poly([(x * s, y * s) for x, y in ((150, 45), (195, 60), (205, 105), (170, 125), (140, 95))], fill="#57534e")
        p.ellipse(158 * s, 70 * s, 185 * s, 98 * s, fill="#292524")
    return p.done()


@figure("bacteria")
def bacteria(size: int = 140, color_: str = "green", seed: int = 1, **kw):
    """Bactéria simpática (personagem, não microscopia)."""
    c = kw.get("color", color_)
    p = Pen(size, size)
    cx = cy = size / 2
    rnd = random.Random(seed)
    for k in range(10):
        a = 2 * math.pi * k / 10 + rnd.uniform(-.2, .2)
        p.line([(cx + math.cos(a) * size * .3, cy + math.sin(a) * size * .3),
                (cx + math.cos(a) * size * .46, cy + math.sin(a) * size * .46)], c, size * .04)
    p.circle(cx, cy, size * .33, fill=c)
    for dx in (-1, 1):
        p.circle(cx + dx * size * .12, cy - size * .05, size * .07, fill="paper")
        p.circle(cx + dx * size * .12 + size * .02, cy - size * .04, size * .035, fill="ink")
    p.arc(cx - size * .12, cy - size * .02, cx + size * .12, cy + size * .18, 20, 160, "ink", size * .03)
    return p.done()


@figure("soda_glass")
def soda_glass(size: int = 300):
    """Copo de bebida doce genérica (sem marca)."""
    s = size / 300
    p = Pen(size, int(size * 1.4))
    top, bot = 70 * s, 400 * s
    p.line([(200 * s, 10 * s), (165 * s, 140 * s)], "red", 16 * s)
    p.poly([(40 * s, top), (260 * s, top), (235 * s, bot), (65 * s, bot)], fill="#e0f2fe", outline="paper", width=6 * s)
    p.poly([(52 * s, 130 * s), (248 * s, 130 * s), (235 * s, bot - 6 * s), (65 * s, bot - 6 * s)], fill="#92400e")
    p.rect(52 * s, 130 * s, 248 * s, 150 * s, fill="#fde68a")
    rnd = random.Random(4)
    for _ in range(14):
        x, y = rnd.uniform(80, 220) * s, rnd.uniform(170, 380) * s
        p.circle(x, y, rnd.uniform(4, 9) * s, outline="#fde68a", width=3 * s)
    p.poly([(60 * s, top + 10 * s), (80 * s, top + 10 * s), (95 * s, bot - 20 * s), (82 * s, bot - 20 * s)], fill="#ffffff55")
    return p.done()


@figure("fat_jar")
def fat_jar(level: float = 0.5, size: int = 300, label: str = "RESERVA"):
    """Pote que enche: 'reserva de gordura' do corpo (metáfora)."""
    s = size / 300
    p = Pen(size, int(size * 1.25))
    p.rrect(70 * s, 10 * s, 230 * s, 60 * s, 14 * s, fill="#94a3b8")
    x0, y0, x1, y1 = 30 * s, 50 * s, 270 * s, 370 * s
    p.rrect(x0, y0, x1, y1, 40 * s, fill="#e0f2fe", outline="paper", width=8 * s)
    fill_top = y1 - 12 * s - (y1 - y0 - 30 * s) * max(0, min(1, level))
    p.rrect(x0 + 12 * s, fill_top, x1 - 12 * s, y1 - 12 * s, 30 * s, fill="yellow")
    p.rrect(70 * s, 170 * s, 230 * s, 230 * s, 14 * s, fill="paper")
    p.text(150 * s, 200 * s, label, 30 * s, fill="ink", weight="extrabold")
    return p.done()


@figure("plate_food")
def plate_food(size: int = 460):
    """Prato de comida de verdade: arroz, feijão, salada e legumes."""
    s = size / 460
    p = Pen(size, size)
    c = size / 2
    p.circle(c, c, size * .48, fill="paper")
    p.circle(c, c, size * .40, fill="#f1f5f9")
    p.ellipse(110 * s, 110 * s, 250 * s, 240 * s, fill="#fefce8")
    rnd = random.Random(8)
    for _ in range(40):
        x, y = rnd.uniform(125, 235) * s, rnd.uniform(125, 225) * s
        p.ellipse(x - 7 * s, y - 3 * s, x + 7 * s, y + 3 * s, fill="#e7e5e4")
    p.ellipse(220 * s, 120 * s, 350 * s, 250 * s, fill="#451a03")
    for _ in range(30):
        x, y = rnd.uniform(235, 335) * s, rnd.uniform(135, 235) * s
        p.ellipse(x - 8 * s, y - 5 * s, x + 8 * s, y + 5 * s, fill="#78350f")
    for _ in range(7):
        x, y = rnd.uniform(130, 230) * s, rnd.uniform(260, 340) * s
        p.ellipse(x - 34 * s, y - 18 * s, x + 34 * s, y + 18 * s, fill=rnd.choice(["#22c55e", "#16a34a", "#4ade80"]))
    for k in range(5):
        x, y = (255 + k * 16) * s, (275 + (k % 2) * 30) * s
        p.circle(x, y, 18 * s, fill="orange")
        p.circle(x, y, 7 * s, fill="#fdba74")
    return p.done()


@figure("body")
def body(size: int = 520, color_: str = "#334155", **kw):
    """Silhueta neutra e genérica (nunca uma pessoa real)."""
    c = kw.get("color", color_)
    s = size / 520
    p = Pen(int(size * .8), size)
    cx = size * .4
    p.circle(cx, 80 * s, 66 * s, fill=c)
    p.rrect(cx - 120 * s, 160 * s, cx + 120 * s, 470 * s, 90 * s, fill=c)
    for dx in (-1, 1):
        p.line([(cx + dx * 110 * s, 200 * s), (cx + dx * 165 * s, 400 * s)], c, 56 * s)
    return p.done()


# ======================= comida de verdade e cozinha =======================

@figure("water_glass")
def water_glass(size: int = 300):
    """Copo de água."""
    s = size / 300
    p = Pen(size, int(size * 1.4))
    top, bot = 70 * s, 400 * s
    p.poly([(40 * s, top), (260 * s, top), (235 * s, bot), (65 * s, bot)], fill="#e0f2fe", outline="paper", width=6 * s)
    p.poly([(50 * s, 140 * s), (250 * s, 140 * s), (235 * s, bot - 6 * s), (65 * s, bot - 6 * s)], fill="#7dd3fc")
    p.ellipse(50 * s, 128 * s, 250 * s, 152 * s, fill="#bae6fd")
    p.poly([(60 * s, top + 10 * s), (80 * s, top + 10 * s), (95 * s, bot - 20 * s), (82 * s, bot - 20 * s)], fill="#ffffff66")
    return p.done()


@figure("fruit")
def fruit(kind: str = "apple", size: int = 200):
    """Fruta: apple | banana | orange."""
    s = size / 200
    p = Pen(size, size)
    c = size / 2
    if kind == "apple":
        p.circle(c - 28 * s, c + 12 * s, 62 * s, fill="red")
        p.circle(c + 28 * s, c + 12 * s, 62 * s, fill="red")
        p.line([(c, c - 50 * s), (c + 8 * s, c - 84 * s)], "brown", 9 * s)
        p.ellipse(c + 10 * s, c - 86 * s, c + 58 * s, c - 60 * s, fill="green")
        p.ellipse(c - 60 * s, c - 20 * s, c - 34 * s, c + 14 * s, fill="#ffffff66")
    elif kind == "banana":
        p.arc(c - 80 * s, c - 120 * s, c + 80 * s, c + 70 * s, 20, 160, "yellow", 46 * s)
        p.circle(c + 76 * s, c + 3 * s, 8 * s, fill="brown")
    else:
        p.circle(c, c + 6 * s, 78 * s, fill="orange")
        for k in range(8):
            a = 2 * math.pi * k / 8
            p.circle(c + math.cos(a) * 40 * s, c + 6 * s + math.sin(a) * 40 * s, 4 * s, fill="#fdba74")
        p.ellipse(c - 6 * s, c - 92 * s, c + 40 * s, c - 66 * s, fill="green")
    return p.done()


@figure("egg")
def egg(size: int = 200):
    """Ovo frito (visto de cima)."""
    s = size / 200
    p = Pen(size, size)
    rnd = random.Random(3)
    pts = []
    for k in range(24):
        a = 2 * math.pi * k / 24
        r = 82 * s * (1 + rnd.uniform(-.1, .1))
        pts.append((size / 2 + math.cos(a) * r, size / 2 + math.sin(a) * r * .85))
    p.poly(pts, fill="paper")
    p.circle(size / 2 + 6 * s, size / 2 - 4 * s, 34 * s, fill="#f59e0b")
    p.circle(size / 2 - 4 * s, size / 2 - 14 * s, 9 * s, fill="#fde68a")
    return p.done()


@figure("pan")
def pan(size: int = 420):
    """Panela no fogo: comida feita em casa."""
    s = size / 420
    p = Pen(size, int(size * .8))
    for k, dx in enumerate((-60, 0, 60)):
        x = size / 2 + dx * s
        p.line([(x, 70 * s), (x + 14 * s, 40 * s), (x, 10 * s)], "#e2e8f0", 9 * s)
    p.rrect(30 * s, 110 * s, 390 * s, 128 * s, 9 * s, fill="#475569")
    p.rrect(60 * s, 124 * s, 360 * s, 290 * s, 40 * s, fill="#94a3b8")
    p.rrect(10 * s, 150 * s, 66 * s, 172 * s, 10 * s, fill="#475569")
    p.rrect(354 * s, 150 * s, 410 * s, 172 * s, 10 * s, fill="#475569")
    for k in range(5):
        x = (110 + k * 50) * s
        p.poly([(x - 18 * s, 330 * s), (x, 296 * s), (x + 18 * s, 330 * s)], fill="orange")
    return p.done()


@figure("seasonings")
def seasonings(size: int = 360):
    """Temperos naturais: alho, cebola e ervas."""
    s = size / 360
    p = Pen(size, int(size * .8))
    # cebola
    cx, cy = 110 * s, 170 * s
    p.ellipse(cx - 80 * s, cy - 76 * s, cx + 80 * s, cy + 84 * s, fill="#c084fc")
    for k in (-40, 0, 40):
        p.arc(cx - 50 * s + k * s * .3, cy - 70 * s, cx + 50 * s + k * s * .3, cy + 80 * s, 250, 290, "#a855f7", 5 * s)
    p.poly([(cx - 12 * s, cy - 74 * s), (cx, cy - 118 * s), (cx + 12 * s, cy - 74 * s)], fill="#a16207")
    # alho
    gx, gy = 250 * s, 190 * s
    for dx in (-36, 0, 36):
        p.ellipse(gx + dx * s - 34 * s, gy - 60 * s, gx + dx * s + 34 * s, gy + 60 * s, fill="#fef3c7", outline="#e7e5e4", width=3 * s)
    p.poly([(gx - 10 * s, gy - 56 * s), (gx, gy - 96 * s), (gx + 10 * s, gy - 56 * s)], fill="#fef3c7")
    # ervas
    for k, (x, y, a) in enumerate(((300, 70, -.6), (330, 110, -.2), (270, 60, -1.0))):
        x, y = x * s, y * s
        p.line([(x, y + 60 * s), (x + math.sin(a) * 30 * s, y)], "#15803d", 6 * s)
        p.ellipse(x + math.sin(a) * 30 * s - 20 * s, y - 14 * s, x + math.sin(a) * 30 * s + 20 * s, y + 14 * s, fill="green")
    return p.done()


# ======================= rótulo: leitura avançada =======================

@figure("masked_sugar")
def masked_sugar(size: int = 300):
    """Cubo de açúcar 'disfarçado' com máscara (personagem)."""
    s = size / 300
    p = Pen(size, size)
    c = size / 2
    r = 110 * s
    p.poly([(c - r, c - r * .45), (c, c - r * .95), (c + r, c - r * .45), (c, c + r * .05)], fill="paper")
    p.poly([(c - r, c - r * .45), (c, c + r * .05), (c, c + r * 1.05), (c - r, c + r * .55)], fill="#e2e8f0")
    p.poly([(c + r, c - r * .45), (c, c + r * .05), (c, c + r * 1.05), (c + r, c + r * .55)], fill="#cbd5e1")
    # máscara sobre a face frontal esquerda/direita
    my = c + r * .3
    p.rrect(c - r * .95, my - 26 * s, c + r * .95, my + 26 * s, 26 * s, fill="ink")
    for dx in (-1, 1):
        p.ellipse(c + dx * r * .45 - 24 * s, my - 14 * s, c + dx * r * .45 + 24 * s, my + 14 * s, fill="paper")
        p.circle(c + dx * r * .45 + 4 * s, my, 7 * s, fill="ink")
    p.line([(c - r * .95, my), (c - r * 1.25, my - 30 * s)], "ink", 8 * s)
    p.line([(c + r * .95, my), (c + r * 1.25, my - 30 * s)], "ink", 8 * s)
    p.arc(c - 30 * s, c + r * .55, c + 30 * s, c + r * .85, 20, 160, "ink", 6 * s)
    return p.done()


@figure("bars")
def bars(items: list[dict] = ({"label": "A", "value": 3}, {"label": "B", "value": 1}), width: int = 900,
         title: str | None = None, note: str | None = None):
    """Barras horizontais. items = [{"label", "value", "color"?}] (valores ilustrativos)."""
    bh, gap, label_w = 64, 22, 330
    top = 70 if title else 20
    h = int(top + len(items) * (bh + gap) + (60 if note else 20))
    p = Pen(width, h)
    p.rrect(0, 0, width, h, 32, fill="#0f172acc")
    if title:
        p.text(width / 2, 40, title, 36, fill="paper", weight="extrabold")
    vmax = max(i["value"] for i in items) or 1
    for k, it in enumerate(items):
        y = top + k * (bh + gap)
        fs = 32
        while p.text_w(it["label"], fs, "semibold") > label_w - 30:
            fs -= 1
        p.text(label_w - 16, y + bh / 2, it["label"], fs, fill="paper", weight="semibold", anchor="rm")
        bw = (width - label_w - 30) * it["value"] / vmax
        p.rrect(label_w, y, label_w + max(bw, bh * .5), y + bh, 14, fill=it.get("color", "sky"))
    if note:
        p.text(width / 2, h - 30, note, 26, fill="#cbd5e1", weight="medium")
    return p.done()


@figure("nutrition_table")
def nutrition_table(rows: list[list[str]] = (["Valor energético", "450 kcal"], ["Carboidratos", "65 g"],
                                             ["Açúcares totais", "30 g"], ["Açúcares adicionados", "28 g"],
                                             ["Proteínas", "6 g"], ["Gorduras totais", "18 g"],
                                             ["Gorduras saturadas", "8 g"], ["Sódio", "300 mg"]),
                    highlight_row: int | None = None, highlight_col: bool = False, width: int = 760):
    """Tabela de informação nutricional simplificada (valores ilustrativos, coluna por 100 g)."""
    rh = 62
    top = 150
    h = top + rh * len(rows) + 70
    p = Pen(width, h)
    p.rect(0, 0, width, h, fill="paper")
    p.d.rectangle([0, 0, width * SS - 1, h * SS - 1], outline=color("ink"), width=6 * SS)
    p.text(width / 2, 52, "INFORMAÇÃO NUTRICIONAL", 40, fill="ink", weight="extrabold")
    col = width - 170
    if highlight_col:
        p.rect(col - 70, 92, width - 20, top + rh * len(rows), fill="#fde68a")
    p.text(col + 50, 120, "100 g", 32, fill="ink", weight="extrabold")
    p.rect(20, top - 6, width - 20, top, fill="ink")
    for i, (name, val) in enumerate(rows):
        y = top + rh * i
        if highlight_row == i:
            p.rect(14, y + 4, width - 14, y + rh - 4, fill="yellow")
        p.text(36, y + rh / 2, name, 32, fill="ink", weight="bold" if highlight_row == i else "medium", anchor="lm")
        p.text(col + 50, y + rh / 2, val, 32, fill="ink", weight="bold")
        p.rect(20, y + rh - 2, width - 20, y + rh, fill="#cbd5e1")
    p.text(width / 2, h - 34, "valores ilustrativos", 26, fill="#64748b", weight="medium")
    return p.done()


# ======================= fotônica (metáforas visuais, não diagramas de engenharia) =======================
# Simplificações deliberadas: "dois caminhos possíveis para a luz" e "um sinal elétrico escolhe o
# caminho". Não representam a geometria real de nenhum dispositivo da tese (AGENTS.md, regra 5).

CORE, GOLD = "#67e8f9", "#fbbf24"


def _bezier(p0, p1, p2, p3, n=40):
    pts = []
    for k in range(n + 1):
        t = k / n
        a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t ** 2 * (1 - t), t ** 3
        pts.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return pts


def _pulse(p: Pen, x, y, r):
    """Pulso de luz: núcleo claro com halo em camadas."""
    for k, a in ((3.2, "22"), (2.3, "44"), (1.6, "88")):
        p.circle(x, y, r * k, fill=CORE + a)
    p.circle(x, y, r, fill="#ecfeff")


def _cladding(p: Pen, paths, w: float, col: str = "#38bdf8", alpha: float = .35):
    """Halo translúcido dos canais, desenhado opaco numa camada à parte e composto uma só vez
    (senão as pontas arredondadas sobrepostas formam manchas)."""
    q = Pen(p.w, p.h)
    for pts in paths:
        q.line(pts, col, w)
    a = q.img.getchannel("A").point(lambda v: int(v * alpha))
    q.img.putalpha(a)
    p.img.alpha_composite(q.img)


def _guides(p: Pen, paths_lit, w: float, dark: str = "#155e75"):
    _cladding(p, [pts for pts, _ in paths_lit], w * 3.2)
    for pts, lit in sorted(paths_lit, key=lambda t: t[1]):  # acesos por cima
        p.line(pts, CORE if lit else dark, w)


@figure("y_junction")
def y_junction(width: int = 560, active: str = "none", pulse: bool = True):
    """Canal de luz que se divide em dois (vista de cima, luz sobe). active: 'left', 'right' ou 'none'."""
    w, h = width, int(width * 1.25)
    s = width / 560
    p = Pen(w, h)
    cx, split = w / 2, h * .55
    stem = [(cx, h - 30 * s), (cx, split)]
    left = _bezier((cx, split), (cx, split - 140 * s), (w * .2, h * .32), (w * .2, 40 * s))
    right = _bezier((cx, split), (cx, split - 140 * s), (w * .8, h * .32), (w * .8, 40 * s))
    gw = 14 * s
    _guides(p, [(stem, True), (left, active == "left"), (right, active == "right")], gw)
    if pulse:
        if active in ("left", "right"):
            path = left if active == "left" else right
            x, y = path[int(len(path) * .7)]
        else:
            x, y = cx, (h - 30 * s + split) / 2
        _pulse(p, x, y, 13 * s)
    return p.done()


@figure("ln_chip")
def ln_chip(width: int = 680, state: str = "off", pulse: bool = True):
    """Cristal de niobato de lítio em perspectiva, com canal em Y e eletrodos dourados.

    state: 'idle' (sem luz), 'off' (sem sinal: luz segue pelo ramo de trás) ou
    'on' (sinal elétrico ligado: eletrodos acesos e a luz troca para o ramo da frente).
    """
    s = width / 680
    L, D, T = 520 * s, 300 * s, 54 * s           # comprimento, profundidade, espessura
    kx, ky = .55, .42                             # projeção oblíqua da profundidade
    w, h = int(L + D * kx + 40 * s), int(D * ky + T + 80 * s)
    p = Pen(w, h)
    ox, oy = 20 * s, h - T - 30 * s

    def P(u, v):  # u: ao longo do chip (0-1); v: da borda da frente (0) à de trás (1)
        return (ox + u * L + v * D * kx, oy - v * D * ky)

    def quad(u0, u1, v0, v1):
        return [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)]

    # corpo do cristal: faces da frente e da lateral, depois o topo
    p.poly([P(0, 0), P(1, 0), (P(1, 0)[0], P(1, 0)[1] + T), (P(0, 0)[0], P(0, 0)[1] + T)], fill="#7dd3fc")
    p.poly([P(1, 0), P(1, 1), (P(1, 1)[0], P(1, 1)[1] + T), (P(1, 0)[0], P(1, 0)[1] + T)], fill="#38bdf8")
    p.poly(quad(0, 1, 0, 1), fill="#bae6fd", outline="#ffffff", width=3 * s)
    # brilho de cristal
    p.poly([P(.08, .9), P(.3, .9), P(.18, .62), P(.02, .62)], fill="#ffffff55")

    # canal em Y sobre o topo
    split = (.38, .5)
    stem = [P(.02, .5), P(*split)]
    front = [P(u, v) for u, v in _bezier(split, (.55, .5), (.6, .24), (.98, .24))]
    back = [P(u, v) for u, v in _bezier(split, (.55, .5), (.6, .76), (.98, .76))]
    lit_front, lit_back = state == "on", state == "off"
    gw = 9 * s
    _guides(p, [(stem, state != "idle"), (front, lit_front), (back, lit_back)], gw, dark="#0e7490")

    # eletrodos dourados ao longo do ramo da frente
    gold = GOLD if state == "on" else "#a16207"
    for v0, v1 in ((.08, .16), (.32, .40)):
        if state == "on":
            p.poly(quad(.64, .94, v0 - .04, v1 + .04), fill=GOLD + "44")
        p.poly(quad(.64, .94, v0, v1), fill=gold, outline="#fde68a" if state == "on" else None, width=2 * s)

    if pulse and state != "idle":
        x, y = (front if lit_front else back)[int(len(front) * .85)]
        _pulse(p, x, y, 10 * s)
    return p.done()


@figure("photon", shadow=False)
def photon(size: int = 90, color_: str = CORE, **kw):
    """Um fóton como pulso de luz (núcleo claro com halo). Não é uma 'bolinha' com tamanho real."""
    c = kw.get("color", color_)
    p = Pen(size, size)
    r = size / 2
    for k, a in ((1.0, "22"), (.72, "44"), (.5, "88")):
        p.circle(r, r, r * k, fill=c + a)
    p.circle(r, r, r * .28, fill="#ecfeff")
    return p.done()


@figure("lamp")
def lamp(size: int = 420, on: bool = True, burst: bool = False):
    """Lâmpada comum. burst=True: incontáveis pontinhos de luz saindo para todo lado."""
    s = size / 420
    w, h = int(size * 1.3), int(size * 1.4)
    p = Pen(w, h)
    cx, cy, r = w / 2, 250 * s, 130 * s
    if on:
        for k, a in ((1.75, "18"), (1.5, "30"), (1.25, "50")):
            p.circle(cx, cy, r * k * .9, fill="#fde68a" + a)
    if burst:
        rnd = random.Random(7)
        for _ in range(140):  # muitos e sem padrão: a ideia é "incontáveis"
            ang, d = rnd.uniform(0, 2 * math.pi), rnd.uniform(r * 1.05, w * .48)
            x, y = cx + math.cos(ang) * d, cy + math.sin(ang) * d * .95
            if 0 < x < w and 0 < y < h * .78:
                p.circle(x, y, rnd.uniform(2.5, 5.5) * s, fill="#fef9c3")
    p.circle(cx, cy, r, fill="#fef3c7" if on else "#e2e8f0", outline="#fbbf24" if on else "#94a3b8", width=6 * s)
    p.line([(cx - 34 * s, cy + 20 * s), (cx - 14 * s, cy - 24 * s), (cx + 14 * s, cy + 20 * s),
            (cx + 34 * s, cy - 24 * s)], "#f59e0b" if on else "#64748b", 7 * s)
    p.poly([(cx - 62 * s, cy + 108 * s), (cx + 62 * s, cy + 108 * s), (cx + 50 * s, cy + 150 * s), (cx - 50 * s, cy + 150 * s)],
           fill="#cbd5e1")
    for k in range(3):
        y = cy + (156 + k * 26) * s
        p.rrect(cx - 54 * s, y, cx + 54 * s, y + 20 * s, 8 * s, fill="#94a3b8" if k % 2 else "#64748b")
    p.rrect(cx - 26 * s, cy + 234 * s, cx + 26 * s, cy + 262 * s, 10 * s, fill="#334155")
    return p.done()


@figure("photon_stream")
def photon_stream(pattern: str = "1010011010", label: str | None = None, width: int = 900,
                  lit: bool = True):
    """Canal com janelas de tempo; '1' = um fóton naquela janela, '0' = vazia.
    Serve para mostrar fonte probabilística (muitos 0) x várias fontes chaveadas (menos 0, nunca só 1)."""
    n = len(pattern)
    top = 70 if label else 10
    h = top + 110
    p = Pen(width, h)
    if label:
        p.text(width / 2, 34, label, 38, fill="paper", weight="semibold")
    y = top + 50
    _cladding(p, [[(30, y), (width - 30, y)]], 64)
    p.line([(30, y), (width - 30, y)], "#155e75", 10)
    step = (width - 80) / n
    for i, ch in enumerate(pattern):
        x = 40 + step * (i + .5)
        p.rrect(x - step * .38, y - 34, x + step * .38, y + 34, 12, outline="#ffffff55", width=2)
        if ch == "1" and lit:
            _pulse(p, x, y, min(14, step * .14))
    return p.done()


@figure("fishing_rod")
def fishing_rod(size: int = 520, catch: str = "none"):
    """Vara de pesca sobre a água (metáfora da fonte probabilística). catch: 'none' ou 'fish'."""
    s = size / 520
    w, h = size, int(size * 1.05)
    p = Pen(w, h)
    water = h * .58
    p.rrect(0, water, w, h, 40 * s, fill="#0c4a6e")
    for k in range(4):
        yy = water + (40 + k * 48) * s
        p.arc(40 * s + k * 60 * s, yy - 14 * s, 160 * s + k * 60 * s, yy + 14 * s, 200, 340, "#38bdf8", 5 * s)
    tip = (w * .78, 40 * s)
    p.line([(40 * s, water - 10 * s), tip], "#92400e", 16 * s)
    p.circle(110 * s, water - 50 * s, 26 * s, fill="#475569")
    end = (w * .78, water + 120 * s)
    p.d.line([(tip[0] * SS, tip[1] * SS), (end[0] * SS, end[1] * SS)], fill="#e2e8f0", width=int(3 * s * SS))
    if catch == "fish":
        fx, fy = end[0], end[1] + 30 * s
        p.ellipse(fx - 70 * s, fy - 34 * s, fx + 50 * s, fy + 34 * s, fill="#fbbf24")
        p.poly([(fx + 40 * s, fy), (fx + 90 * s, fy - 36 * s), (fx + 90 * s, fy + 36 * s)], fill="#f59e0b")
        p.circle(fx - 40 * s, fy - 8 * s, 8 * s, fill="ink")
    else:
        p.arc(end[0] - 16 * s, end[1] - 4 * s, end[0] + 16 * s, end[1] + 28 * s, 0, 180, "#e2e8f0", 4 * s)
    return p.done()


@figure("bell")
def bell(size: int = 260, ringing: bool = False):
    """Sino dourado = detector que 'anuncia' o par. ringing=True desenha ondas de som."""
    s = size / 260
    w, h = int(size * 1.6), size
    p = Pen(w, h)
    cx = w / 2
    if ringing:
        for k in range(3):
            rr = (120 + k * 40) * s
            p.arc(cx - rr, h * .5 - rr, cx + rr, h * .5 + rr, 200, 250, "#fde68a", 8 * s)
            p.arc(cx - rr, h * .5 - rr, cx + rr, h * .5 + rr, 290, 340, "#fde68a", 8 * s)
    p.circle(cx, 30 * s, 16 * s, fill="#b45309")
    p.poly([(cx - 30 * s, 40 * s), (cx + 30 * s, 40 * s), (cx + 70 * s, 150 * s), (cx + 96 * s, 200 * s),
            (cx - 96 * s, 200 * s), (cx - 70 * s, 150 * s)], fill="#fbbf24")
    p.rrect(cx - 106 * s, 196 * s, cx + 106 * s, 216 * s, 10 * s, fill="#d97706")
    p.circle(cx, 232 * s, 20 * s, fill="#b45309")
    p.poly([(cx - 20 * s, 60 * s), (cx - 6 * s, 60 * s), (cx - 40 * s, 180 * s), (cx - 62 * s, 180 * s)], fill="#fde68a")
    return p.done()


@figure("padlock")
def padlock(size: int = 220):
    """Cadeado simples, sem números nem códigos (guardrail do piloto de física)."""
    s = size / 220
    p = Pen(size, int(size * 1.2))
    cx = size / 2
    p.arc(cx - 64 * s, 20 * s, cx + 64 * s, 150 * s, 180, 360, "#cbd5e1", 22 * s)
    p.rect(cx - 75 * s, 82 * s, cx - 53 * s, 120 * s, fill="#cbd5e1")
    p.rect(cx + 53 * s, 82 * s, cx + 75 * s, 120 * s, fill="#cbd5e1")
    p.rrect(cx - 96 * s, 110 * s, cx + 96 * s, 260 * s, 26 * s, fill="#facc15")
    p.circle(cx, 172 * s, 18 * s, fill="ink")
    p.rrect(cx - 7 * s, 176 * s, cx + 7 * s, 218 * s, 5 * s, fill="ink")
    return p.done()


@figure("mux")
def mux(sources: int = 4, active: int | None = None, width: int = 900):
    """Várias fontes (com seu sino) ligadas a uma única saída por uma comporta.
    active: índice (0..sources-1) da fonte cujo sino tocou; a comporta manda o par dela para a saída.
    None: comporta parada, nenhuma fonte anunciou."""
    h = int(width * .95)
    p = Pen(width, h)
    gx, gy = width * .66, h / 2
    ys = [h * (i + 1) / (sources + 1) for i in range(sources)]
    paths = []
    for y in ys:
        paths.append(_bezier((40, y), (width * .34, y), (gx - 140, y), (gx - 50, gy + (y - gy) * .25)))
    out = [(gx + 50, gy), (width - 30, gy)]
    _cladding(p, paths + [out], 30)
    for i, pts in enumerate(paths):
        lit = active == i
        p.line(pts, CORE if lit else "#155e75", 10)
        by = ys[i]
        bc = "#fbbf24" if lit else "#a16207"  # sininho de cada fonte
        p.poly([(110, by - 52), (130, by - 52), (146, by - 18), (94, by - 18)], fill=bc)
        p.circle(120, by - 12, 6, fill=bc)
        if lit:
            for k in (1, 2):
                p.arc(120 - 30 * k, by - 40 - 30 * k, 120 + 30 * k, by - 40 + 30 * k, 300, 350, "#fde68a", 4)
    p.line(out, CORE if active is not None else "#155e75", 10)
    # comporta (cristal) com seta indicando a fonte escolhida
    p.rrect(gx - 60, gy - 70, gx + 60, gy + 70, 22, fill="#bae6fdcc", outline="#ffffff", width=3)
    if active is not None:
        ty = gy + (ys[active] - gy) * .25
        p.line([(gx - 40, ty), (gx + 40, gy)], GOLD, 10)
        _pulse(p, width - 120, gy, 14)
        _pulse(p, *paths[active][int(len(paths[active]) * .6)], 11)
    else:
        p.line([(gx - 40, gy), (gx + 40, gy)], "#a16207", 10)
    return p.done()
