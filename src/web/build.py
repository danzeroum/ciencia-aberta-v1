#!/usr/bin/env python3
"""Vitrine estática mínima: lê content/ e gera dist/index.html.

Uso:
    python src/web/build.py [--include-drafts]

Sem --include-drafts, episódios em 'draft' não aparecem (regra de docs/fluxo-revisao.md).
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEALS = {
    "draft": ("Rascunho (não público)", "#6b7280"),
    "community_review": ("Em revisão pela comunidade", "#b45309"),
    "specialist_reviewed": ("Revisado por especialista", "#1d4ed8"),
    "author_approved": ("Validado pelo autor", "#047857"),
}


def load_episodes(include_drafts: bool) -> list[dict]:
    episodes = []
    for meta_path in sorted((ROOT / "content").glob("*/*/meta.json")):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta["review"]["status"] == "draft" and not include_drafts:
            continue
        episodes.append(meta)
    return episodes


def card(meta: dict) -> str:
    e = html.escape
    label, color = SEALS[meta["review"]["status"]]
    src = meta["source"]
    ai = '<p class="ai">Contém mídia gerada com IA.</p>' if meta["production"]["ai_generated_media"] else ""
    return f"""
    <article>
      <span class="seal" style="background:{color}">{e(label)}</span>
      <p class="area">{e(meta['area'])}</p>
      <h2>{e(meta['title'])}</h2>
      <p>{e(meta['pedagogy']['macro_hook'])}</p>
      <p class="src">Fonte: {e(src['author'])} · {e(src['institution'])} ·
        <a href="{e(src['source_url'])}" rel="noopener">documento original</a></p>
      {ai}
    </article>"""


def render(episodes: list[dict]) -> str:
    body = "\n".join(card(m) for m in episodes) or "<p>Nenhum episódio publicado ainda.</p>"
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ciência Aberta</title>
<style>
 body{{font-family:system-ui,sans-serif;max-width:720px;margin:0 auto;padding:16px;background:#fafaf9;color:#1c1917}}
 article{{background:#fff;border:1px solid #e7e5e4;border-radius:12px;padding:16px;margin:16px 0}}
 .seal{{color:#fff;font-size:.8rem;padding:2px 8px;border-radius:999px}}
 .area{{text-transform:uppercase;font-size:.75rem;color:#78716c;margin:.5rem 0 0}}
 .src,.ai{{font-size:.85rem;color:#57534e}}
</style></head><body>
<h1>Ciência Aberta</h1>
<p>Ciência explicada do cotidiano ao fenômeno e de volta, sempre com a fonte.</p>
{body}
</body></html>
"""


def main(argv: list[str]) -> int:
    episodes = load_episodes("--include-drafts" in argv)
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(render(episodes), encoding="utf-8")
    print(f"dist/index.html gerado com {len(episodes)} episódio(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
