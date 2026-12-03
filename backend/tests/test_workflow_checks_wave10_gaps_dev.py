"""MKC-391, development agent: edges of the four rules the acceptance tests do not reach."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import check_workflows

RANGED = """\
git init -q -b main /tmp/rangetest
git -C /tmp/rangetest checkout -b side
printf '%s%s' "ghp_" "$suffix" > /tmp/rangetest/leak.env
git -C /tmp/rangetest commit -q -m side
/tmp/gitleaks git /tmp/rangetest --log-opts HEAD
[ "$ranged" -ne 0 ]
/tmp/gitleaks git /tmp/rangetest
[ "$control" -ne 1 ]
"""


def test_the_control_range_self_test_is_accepted() -> None:
    assert check_workflows._range_self_test_problems(RANGED, "--log-opts HEAD") == []


@pytest.mark.parametrize(
    "init",
    ["git init -q -b main", "git init -q /tmp/", "git init /tmp/a /srv/b", "git init /tmp/../x"],
)
def test_a_git_init_without_a_tmp_path_is_named(init: str) -> None:
    code = RANGED.replace("git init -q -b main /tmp/rangetest", init)
    assert any(
        "git init" in p for p in check_workflows._range_self_test_problems(code, "--log-opts HEAD")
    )


def test_a_repeated_log_opts_on_a_continued_line_is_named(tmp_path: Path) -> None:
    job = (
        "jobs:\n  gitleaks:\n    steps:\n      - name: Scan\n        run: |\n"
        "          /tmp/gitleaks git . --log-opts HEAD \\n            --log-opts --all\n"
    )
    assert any("repeated" in p for p in check_workflows.gitleaks_problems(job))
    one = job.replace(" \\n            --log-opts --all", "")
    assert not any("repeated" in p for p in check_workflows.gitleaks_problems(one))
