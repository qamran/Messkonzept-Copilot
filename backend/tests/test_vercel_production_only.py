"""MKC-431: Vercel builds only production, from `cd`; no Git deployments, no PR previews.

Vercel's Git integration built a preview on every push to every PR branch and used up
the Hobby plan's build rate limit, which the `cd` job `frontend` shares. The user chose
on 04.12.2026 to turn off every Git deployment (decision 163, amending decision 18).

Vercel documents one form for "turning off all automatic deployments":
`"git": {"deploymentEnabled": false}`
(https://vercel.com/docs/project-configuration/git-configuration). A branch map is not
accepted, even with every value `false`: an unlisted branch defaults to `true`, a branch
that matches several rules deploys if any rule is `true`, and whether a glob covers every
branch name (`feature/x` included) can't be proven offline.

`scripts/check_vercel.py` must report a line containing `deploymentEnabled` for every
config that leaves a Git deployment on. Its other rules (SPA rewrite, no env values) stay.
"""

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_vercel  # noqa: E402

DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
ADR_002 = ROOT / "docs" / "adr" / "241120261430-adr-002-hosting.md"
REWRITES = [{"source": "/(.*)", "destination": "/index.html"}]


def _problems(tmp_path: Path, config: object) -> list[str]:
    target = tmp_path / "frontend" / "vercel.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(config), encoding="utf-8")
    return check_vercel.problems(tmp_path)


def _config(git: object) -> dict:
    return {"$schema": "https://openapi.vercel.sh/vercel.json", "git": git, "rewrites": REWRITES}


def _deployment_lines(found: list[str]) -> list[str]:
    return [line for line in found if "deploymentEnabled" in line]


# --- all Git deployments off: accepted ------------------------------------------------


def test_all_git_deployments_off_passes(tmp_path: Path) -> None:
    assert _problems(tmp_path, _config({"deploymentEnabled": False})) == []


# --- a Git deployment left on: refused ------------------------------------------------

LEFT_ON = {
    "main on, others default on": {"deploymentEnabled": {"main": True}},
    "main off, feature branches default on (today's file)": {"deploymentEnabled": {"main": False}},
    "a feature branch on": {"deploymentEnabled": {"main": False, "mkc-431-x": True}},
    "a glob on": {"deploymentEnabled": {"main": False, "mkc-*": True}},
    "every listed branch off, unlisted ones default on": {
        "deploymentEnabled": {"main": False, "dev": False}
    },
    "a catch-all glob off (map form not accepted)": {
        "deploymentEnabled": {"main": False, "**": False}
    },
    "true": {"deploymentEnabled": True},
    "the string 'false'": {"deploymentEnabled": "false"},
    "0": {"deploymentEnabled": 0},
    "null": {"deploymentEnabled": None},
    "key missing": {},
    "git not an object": False,
}


@pytest.mark.parametrize("git", LEFT_ON.values(), ids=LEFT_ON.keys())
def test_a_git_deployment_left_on_is_refused(tmp_path: Path, git: object) -> None:
    found = _problems(tmp_path, _config(git))
    assert _deployment_lines(found), f"no deploymentEnabled line in {found}"


def test_no_git_block_is_refused(tmp_path: Path) -> None:
    config = {"rewrites": REWRITES}
    assert _deployment_lines(_problems(tmp_path, config))


def test_the_previews_rule_is_gone(tmp_path: Path) -> None:
    found = _problems(tmp_path, _config({"deploymentEnabled": {"main": False, "dev": False}}))
    assert not any("previews stay on" in line for line in found)


# --- the other rules stay -------------------------------------------------------------


def test_spa_rewrite_still_required(tmp_path: Path) -> None:
    config = {"git": {"deploymentEnabled": False}}
    found = _problems(tmp_path, config)
    assert any("rewrites" in line for line in found)
    assert not _deployment_lines(found)


@pytest.mark.parametrize("where", ["top", "build"])
def test_env_values_still_refused(tmp_path: Path, where: str) -> None:
    config = _config({"deploymentEnabled": False})
    if where == "top":
        config["env"] = {"X": "1"}
    else:
        config["build"] = {"env": {"X": "1"}}
    found = _problems(tmp_path, config)
    assert any("env" in line for line in found)


# --- the repository -------------------------------------------------------------------


def test_repo_vercel_json_turns_every_git_deployment_off() -> None:
    config = json.loads((ROOT / "frontend" / "vercel.json").read_text(encoding="utf-8"))
    assert config["git"]["deploymentEnabled"] is False
    assert config["rewrites"] == REWRITES


def test_repo_passes_the_check() -> None:
    assert check_vercel.problems(ROOT) == []


def test_check_docstring_no_longer_keeps_previews() -> None:
    doc = check_vercel.__doc__ or ""
    assert "Previews for other branches stay on" not in doc
    assert "deploymentEnabled" in doc


# --- docs: decision 163 amends 18 and handles 31 and 45; ADR 002 says why -------------


def _decision_row(number: int) -> str:
    text = DESIGN.read_text(encoding="utf-8")
    rows = [line for line in text.splitlines() if line.startswith(f"| {number} |")]
    assert len(rows) == 1, f"expected one decision {number} row, found {len(rows)}"
    return rows[0]


def test_decision_163_amends_18_and_handles_31_and_45() -> None:
    row = _decision_row(163)
    assert "MKC-431" in row
    for number in ("18", "31", "45"):
        assert re.search(rf"\b{number}\b", row), f"decision 163 does not name decision {number}"
    assert "deploymentEnabled" in row


def test_adr_002_names_decision_163() -> None:
    text = ADR_002.read_text(encoding="utf-8")
    assert "163" in text
    assert "MKC-431" in text
