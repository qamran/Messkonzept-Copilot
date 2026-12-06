"""MKC-34 (E6): a CLI gap test from the test agent's mutation pass (lane file "Mutation pass
(MKC-34)"). Without the dev-split check a test-side key was still refused, later, as a key
without verified dev gold; ruling A11 refuses it as a key outside the dev split."""

from typing import Any

from tests.eval.bench import key
from tests.eval.e6_fixtures import KEYS, candidates_yaml, write_candidates
from tests.eval.test_e6_cli import INFER_ONLY, bench, e6, nothing_written  # noqa: F401


def test_a_test_side_key_is_refused_as_outside_the_dev_split(bench: dict[str, Any]) -> None:  # noqa: F811
    text = candidates_yaml(roles=INFER_ONLY, keys=[*KEYS, key("8")])
    result = e6(bench, candidates=write_candidates(bench["tmp"] / "t.yaml", text))
    assert result.exit_code == 2, result.output
    assert "outside the dev split" in result.output
    assert key("8") in result.output
    nothing_written(bench, result)
