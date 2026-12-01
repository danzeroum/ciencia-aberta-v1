#!/usr/bin/env python3
"""Validador de episódios: JSON Schema + regras cruzadas + travas de publicação.

Uso:
    python src/review/validate.py [content_dir]

Sai com código 1 se houver qualquer erro. Avisos não bloqueiam.
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "schemas"
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

ACT_ORDER = ["macro_open", "micro_phenomenon", "macro_close"]
SCRIPT_HEADINGS = ["Ato 1", "Ato 2", "Ato 3"]
ACADEMIC = {"tcc", "dissertacao_mestrado", "tese_doutorado", "pos_doutorado", "artigo"}
DURATION_TOLERANCE = 0.10      # soma das cenas vs target_duration_sec
MAX_WORDS_PER_SEC = 3.0        # narração em PT-BR confortável fica em ~2,3-2,7 palavras/s
PLACEHOLDER = re.compile(r"TODO", re.IGNORECASE)


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def error(self, where: str, msg: str) -> None:
        self.errors.append(f"{where}: {msg}")

    def warn(self, where: str, msg: str) -> None:
        self.warnings.append(f"{where}: {msg}")


def _load_schema(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS / name).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _load_json(path: Path, rep: Report) -> dict | None:
    if not path.exists():
        rep.error(str(path), "arquivo obrigatório ausente")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        rep.error(str(path), f"JSON inválido: {exc}")
        return None


def _schema_errors(validator: Draft202012Validator, data: dict, where: str, rep: Report) -> bool:
    ok = True
    for err in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
        loc = "/".join(str(p) for p in err.path) or "(raiz)"
        rep.error(where, f"schema [{loc}] {err.message}")
        ok = False
    return ok


def check_publication_gates(meta: dict, where: str, rep: Report) -> None:
    """Regras que impedem um episódio de sair de draft sem estar pronto."""
    status = meta["review"]["status"]
    roles = {r["role"] for r in meta["review"]["reviewers"]}
    source = meta["source"]
    academic = source["work_type"] in ACADEMIC
    consent = meta.get("consent")

    if academic and consent is None:
        rep.error(where, "trabalho acadêmico exige o bloco 'consent'")
    if not academic and status == "author_approved":
        rep.error(where, "'author_approved' só se aplica a trabalhos acadêmicos")

    if status == "draft":
        return

    # A partir daqui o episódio é público.
    for key in ("work_title", "author", "institution", "source_url"):
        if PLACEHOLDER.search(str(source.get(key, ""))):
            rep.error(where, f"source.{key} ainda contém TODO; não pode sair de draft")
    if not source["verified"]:
        rep.error(where, "source.verified precisa ser true para sair de draft")
    pending = [f["claim"] for f in meta["fact_check"] if f["status"] == "pending"]
    if pending:
        rep.error(where, f"{len(pending)} afirmação(ões) em fact_check ainda 'pending'")
    if academic and (consent is None or consent.get("author_consent") is not True):
        rep.error(where, "trabalho acadêmico só vai a público com consent.author_consent = true")
    if status == "specialist_reviewed" and "specialist" not in roles:
        rep.error(where, "'specialist_reviewed' exige revisor com role 'specialist'")
    if status == "author_approved" and "author" not in roles:
        rep.error(where, "'author_approved' exige revisor com role 'author'")
    if not meta["review"]["history"]:
        rep.error(where, "episódio público precisa de ao menos uma entrada em review.history")


def check_storyboard(meta: dict, board: dict, where: str, rep: Report) -> None:
    if board["episode_id"] != meta["id"]:
        rep.error(where, f"episode_id '{board['episode_id']}' difere do id '{meta['id']}'")

    scenes = board["scenes"]
    numbers = [s["scene_number"] for s in scenes]
    if numbers != list(range(1, len(scenes) + 1)):
        rep.error(where, f"scene_number deve ser 1..{len(scenes)} em sequência, veio {numbers}")

    acts = [ACT_ORDER.index(s["act"]) for s in scenes]
    if acts != sorted(acts):
        rep.error(where, "atos fora de ordem (macro_open → micro_phenomenon → macro_close)")
    missing = set(ACT_ORDER) - {s["act"] for s in scenes}
    if missing:
        rep.error(where, f"atos ausentes: {sorted(missing)}")

    total = sum(s["duration_sec"] for s in scenes)
    target = meta["pedagogy"]["target_duration_sec"]
    if abs(total - target) > target * DURATION_TOLERANCE:
        rep.error(where, f"soma das cenas = {total}s, fora de ±{int(DURATION_TOLERANCE*100)}% do alvo {target}s")

    for s in scenes:
        words = len(s["narration"].split())
        rate = words / s["duration_sec"]
        if rate > MAX_WORDS_PER_SEC:
            rep.warn(where, f"cena {s['scene_number']}: {words} palavras em {s['duration_sec']}s "
                            f"({rate:.1f} p/s) — narração apressada")


def check_script(path: Path, where: str, rep: Report) -> None:
    if not path.exists():
        rep.error(where, "script.md ausente")
        return
    text = path.read_text(encoding="utf-8")
    for heading in SCRIPT_HEADINGS:
        if not re.search(rf"^##\s+{heading}\b", text, re.MULTILINE):
            rep.error(where, f"script.md sem a seção '## {heading} ...'")


def validate_episode(ep_dir: Path, rep: Report, meta_v=None, board_v=None) -> None:
    meta_v = meta_v or _load_schema("episode.schema.json")
    board_v = board_v or _load_schema("storyboard.schema.json")
    where = str(ep_dir.relative_to(ep_dir.parents[1]))

    meta = _load_json(ep_dir / "meta.json", rep)
    board = _load_json(ep_dir / "storyboard.json", rep)
    check_script(ep_dir / "script.md", where, rep)
    if meta is None:
        return

    meta_ok = _schema_errors(meta_v, meta, f"{where}/meta.json", rep)
    board_ok = board is not None and _schema_errors(board_v, board, f"{where}/storyboard.json", rep)
    if not meta_ok:
        return  # regras cruzadas assumem forma válida

    if meta["id"] != ep_dir.name:
        rep.error(where, f"id '{meta['id']}' difere do nome da pasta '{ep_dir.name}'")
    if meta["area"] != ep_dir.parent.name:
        rep.error(where, f"area '{meta['area']}' difere da pasta-pai '{ep_dir.parent.name}'")
    if meta["updated_at"] < meta["created_at"]:
        rep.error(where, "updated_at anterior a created_at")

    check_publication_gates(meta, where, rep)
    if board_ok:
        check_storyboard(meta, board, where, rep)


def validate_content(content_dir: Path) -> Report:
    rep = Report()
    meta_v = _load_schema("episode.schema.json")
    board_v = _load_schema("storyboard.schema.json")
    for area in sorted(p for p in content_dir.iterdir() if p.is_dir()):
        if not SLUG.match(area.name):
            rep.error(area.name, "nome de área inválido (use [a-z0-9-], sem acento)")
        for ep in sorted(p for p in area.iterdir() if p.is_dir()):
            if not SLUG.match(ep.name):
                rep.error(f"{area.name}/{ep.name}", "nome de pasta inválido (use [a-z0-9-])")
                continue
            validate_episode(ep, rep, meta_v, board_v)
    return rep


def main(argv: list[str]) -> int:
    content_dir = Path(argv[1]) if len(argv) > 1 else ROOT / "content"
    rep = validate_content(content_dir)
    for w in rep.warnings:
        print(f"AVISO  {w}")
    for e in rep.errors:
        print(f"ERRO   {e}")
    print(f"\n{len(rep.errors)} erro(s), {len(rep.warnings)} aviso(s).")
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
