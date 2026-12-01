"""Testes do validador: os pilotos passam e cada trava bloqueia o que deve bloquear."""
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "review"))
import validate  # noqa: E402

PILOT = ROOT / "content" / "fisica" / "gregory-niobato-litio"


@pytest.fixture
def episode(tmp_path):
    """Cópia isolada do piloto de física em tmp/content/fisica/<slug>."""
    dest = tmp_path / "content" / "fisica" / PILOT.name
    shutil.copytree(PILOT, dest)
    return dest


def _edit(path: Path, fn):
    data = json.loads(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _errors(episode: Path) -> list[str]:
    return validate.validate_content(episode.parents[1]).errors


def _make_publishable(meta):
    meta["review"]["status"] = "community_review"
    meta["source"]["work_title"] = "Titulo oficial"
    meta["source"]["source_url"] = "https://repositorio.unicamp.br/handle/123"
    meta["source"]["verified"] = True
    meta["consent"]["author_contacted"] = True
    meta["consent"]["author_consent"] = True
    for f in meta["fact_check"]:
        f["status"] = "verified"


def test_repository_content_is_valid():
    rep = validate.validate_content(ROOT / "content")
    assert rep.errors == []


def test_publishable_episode_passes(episode):
    _edit(episode / "meta.json", _make_publishable)
    assert _errors(episode) == []


def test_id_must_match_folder(episode):
    _edit(episode / "meta.json", lambda m: m.update(id="outro-slug"))
    assert any("difere do nome da pasta" in e for e in _errors(episode))


def test_area_must_match_parent(episode):
    _edit(episode / "meta.json", lambda m: m.update(area="biologia"))
    assert any("pasta-pai" in e for e in _errors(episode))


def test_todo_blocks_publication(episode):
    def fn(m):
        _make_publishable(m)
        m["source"]["source_url"] = "https://repositorio.unicamp.br/TODO"
    _edit(episode / "meta.json", fn)
    assert any("TODO" in e for e in _errors(episode))


def test_pending_fact_check_blocks_publication(episode):
    def fn(m):
        _make_publishable(m)
        m["fact_check"][0]["status"] = "pending"
    _edit(episode / "meta.json", fn)
    assert any("fact_check" in e for e in _errors(episode))


def test_missing_consent_blocks_publication(episode):
    def fn(m):
        _make_publishable(m)
        m["consent"]["author_consent"] = None
    _edit(episode / "meta.json", fn)
    assert any("author_consent" in e for e in _errors(episode))


def test_specialist_status_requires_specialist_reviewer(episode):
    def fn(m):
        _make_publishable(m)
        m["review"]["status"] = "specialist_reviewed"
    _edit(episode / "meta.json", fn)
    assert any("role 'specialist'" in e for e in _errors(episode))


def test_unknown_field_rejected(episode):
    _edit(episode / "meta.json", lambda m: m.update(campo_novo=1))
    assert any("schema" in e for e in _errors(episode))


def test_duration_mismatch(episode):
    _edit(episode / "storyboard.json", lambda b: b["scenes"][0].update(duration_sec=30))
    assert any("soma das cenas" in e for e in _errors(episode))


def test_acts_out_of_order(episode):
    _edit(episode / "storyboard.json", lambda b: b["scenes"][0].update(act="macro_close"))
    assert any("fora de ordem" in e for e in _errors(episode))


def test_scene_numbers_sequential(episode):
    _edit(episode / "storyboard.json", lambda b: b["scenes"][1].update(scene_number=5))
    assert any("scene_number" in e for e in _errors(episode))


def test_script_needs_three_acts(episode):
    script = episode / "script.md"
    script.write_text(script.read_text(encoding="utf-8").replace("## Ato 2", "## Parte 2"), encoding="utf-8")
    assert any("Ato 2" in e for e in _errors(episode))


def test_fast_narration_is_warning_not_error(episode):
    _edit(episode / "storyboard.json",
          lambda b: b["scenes"][0].update(narration="palavra " * 60))
    rep = validate.validate_content(episode.parents[1])
    assert rep.errors == []
    assert any("apressada" in w for w in rep.warnings)
