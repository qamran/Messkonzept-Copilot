"""MKC-572.5: coverage gap tests for the E4, E6, E7 and E7-embed runners.

Each test reaches a line the full suite left uncovered (the MKC-572 baseline) and pins its
behaviour:

- `e4.run_e4` refuses an empty item list before any run; `e4._spent` reports an unreadable
  cost as None (unknown), never 0.
- `e6`: a candidate file with a key named twice, a role without a candidate or broken YAML
  is a `ValueError`; `image_size` reads a JPEG past a restart marker and gives None for a
  header it can't read (so `image_tokens` falls back to the bytes); the guarded client
  shows the candidate client's config.
- `e7`: a question that names no record is not judged (`no_record_key`), and an answer
  relevancy with only blank generated questions is None (not measured), with no embedding.
- `e7_embed`: the product model's arm is a `ProviderEmbedder` of its dimensions; a split
  with no scored question says so in its notes and has no metric.

No model, embedding, database or network call.
"""

from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

# --- e4 --------------------------------------------------------------------------------------


def test_e4_refuses_an_empty_item_list_before_any_run() -> None:
    from mkc.eval.e4 import NO_FAULTS, run_e4
    from mkc.harness.faults import FaultPlan
    from mkc.harness.limits import Limits

    def no_sessions() -> Any:
        raise AssertionError("no session before the arguments are checked")

    def no_client(*args: Any) -> Any:
        raise AssertionError("no client before the arguments are checked")

    with pytest.raises(ValueError, match=r"^E4 needs at least one item$"):
        run_e4(
            sessions=no_sessions,  # type: ignore[arg-type]
            make_client=no_client,
            items=[],
            plans={NO_FAULTS: FaultPlan()},
            limits=Limits(),
        )


def test_a_failed_arms_cost_is_unknown_when_the_database_fails() -> None:
    """The run's cost can't be read: None (reported as not known), not 0.0 (free)."""
    from mkc.eval.e4 import _spent

    def broken() -> Any:
        raise RuntimeError("connection refused")

    assert _spent(broken, 7) is None  # type: ignore[arg-type]
    assert _spent(broken, None) == 0.0  # type: ignore[arg-type]


# --- e6: the candidate file ------------------------------------------------------------------


def _candidates(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "candidates.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_a_key_named_twice_is_refused(tmp_path: Path) -> None:
    from mkc.eval.e6 import load_candidates

    path = _candidates(
        tmp_path,
        "split: dev\nkeys: [a, a]\nroles:\n  infer_lbs:\n    - {provider: openrouter, model: m1}\n",
    )
    with pytest.raises(ValueError, match="a key is named twice") as caught:
        load_candidates(path)
    assert "roles" not in str(caught.value), "only the key is wrong"


def test_a_role_without_a_candidate_is_refused(tmp_path: Path) -> None:
    from mkc.eval.e6 import E6_ROLES, load_candidates

    role = E6_ROLES[0]
    path = _candidates(tmp_path, f"split: dev\nkeys: [a]\nroles:\n  {role}: []\n")
    with pytest.raises(ValueError, match=f"role '{role}' has no candidate"):
        load_candidates(path)


def test_a_candidate_file_that_is_no_yaml_is_a_value_error(tmp_path: Path) -> None:
    from mkc.eval.e6 import load_candidates

    path = _candidates(tmp_path, "split: [dev\nkeys: {a\n")
    with pytest.raises(ValueError, match="is not valid YAML"):
        load_candidates(path)


# --- e6: the image size of a JPEG ------------------------------------------------------------

SOI = bytes([0xFF, 0xD8])
SOF0 = bytes([0xFF, 0xC0, 0x00, 0x11, 0x08, 0x00, 0x64, 0x00, 0xC8]) + bytes(12)
"""A start-of-frame segment: height 100, width 200."""


def test_a_restart_marker_has_no_length_and_is_skipped() -> None:
    from mkc.eval.e6 import PIXELS_PER_TOKEN, image_size, image_tokens
    from mkc.models.types import Image

    data = SOI + bytes([0xFF, 0xD3]) + SOF0

    assert image_size(data) == (200, 100)
    tokens = image_tokens(Image(media_type="image/jpeg", data=data))
    assert tokens == -(-200 * 100 // PIXELS_PER_TOKEN)


@pytest.mark.parametrize(
    "tail",
    [
        pytest.param(bytes([0x00, 0x11, 0x22, 0x33]), id="no-marker-after-soi"),
        pytest.param(bytes([0xFF, 0xE0, 0x00, 0x01, 0x00, 0x00]), id="segment-length-below-2"),
        pytest.param(bytes([0xFF, 0xE0, 0x00, 0x04, 0xAA, 0xBB]), id="no-frame-before-the-end"),
    ],
)
def test_a_jpeg_header_that_cant_be_read_falls_back_to_bytes(tail: bytes) -> None:
    from mkc.eval.e6 import image_size, image_tokens
    from mkc.models.types import Image

    data = SOI + tail + SOF0 if tail[:1] == b"\x00" else SOI + tail

    assert image_size(data) is None
    assert image_tokens(Image(media_type="image/jpeg", data=data)) == len(data)


def test_the_guarded_client_shows_the_candidate_clients_config() -> None:
    from mkc.eval.e6 import _Guarded

    client = SimpleNamespace(config=object())
    guarded = _Guarded(client, meter=None)  # type: ignore[arg-type]

    assert guarded.config is client.config


# --- e7 --------------------------------------------------------------------------------------


class _Untouched:
    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"{name} used for a question without a record")


def test_a_question_that_names_no_record_is_not_judged() -> None:
    from mkc.eval.e7 import NO_RECORD_KEY, NotJudged, WhyAnswerer

    questions = SimpleNamespace(items=[SimpleNamespace(question="Wer misst?", record_key=None)])
    answerer = WhyAnswerer(
        _Untouched(),  # type: ignore[arg-type]
        questions,  # type: ignore[arg-type]
        client=_Untouched(),  # type: ignore[arg-type]
        embedder=_Untouched(),  # type: ignore[arg-type]
    )

    assert answerer("Wer misst?", []) == NotJudged(NO_RECORD_KEY)
    assert answerer("Eine Frage, die nicht im Set steht?", []) == NotJudged(NO_RECORD_KEY)


def test_blank_generated_questions_give_no_relevancy_and_no_embedding() -> None:
    from mkc.eval.e7 import _Judge

    class Client:
        def prompt(self, prompt_id: str) -> Any:
            from mkc.models.prompt_catalog import default_prompt

            return default_prompt(prompt_id)

        def chat_structured(self, role: str, messages: Any, schema: Any, **_: Any) -> Any:
            return SimpleNamespace(
                parsed={"questions": ["", "   "], "noncommittal": False},
                usage=SimpleNamespace(cost_eur=0.002),
                model_id="openrouter:judge",
            )

    judge = _Judge(client=Client(), embedder=_Untouched())  # type: ignore[arg-type]

    assert judge.answer_relevancy("Wer misst?", SimpleNamespace(text="Der MSB.")) is None  # type: ignore[arg-type]
    assert judge.spend_eur == Decimal("0.002"), "the judge call is still counted"


# --- e7_embed --------------------------------------------------------------------------------


def test_the_product_arm_is_a_provider_embedder_of_its_dimensions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from mkc.eval import e7_embed
    from mkc.rag.embeddings import ProviderEmbedder

    built: list[dict[str, Any]] = []

    def from_settings(settings: Any, **kwargs: Any) -> Any:
        built.append(kwargs)
        return SimpleNamespace(**kwargs)

    monkeypatch.setattr(e7_embed.EmbeddingClient, "from_settings", from_settings)
    model = e7_embed.PRODUCT_MODEL

    embedder = e7_embed.arm_embedder(object(), model)  # type: ignore[arg-type]

    assert isinstance(embedder, ProviderEmbedder)
    assert embedder.dim == model.dim
    assert built == [{"provider": model.provider, "model": model.model, "dim": model.dim}]


def test_a_split_without_a_scored_question_has_no_metric() -> None:
    from mkc.eval.e7 import K_VALUES
    from mkc.eval.e7_embed import E7EmbedResult, QuestionScores, e7_embed_report

    arm = "openrouter:embed"
    unscored = {f"{arm}.{name}@{k}": None for name in ("precision", "recall") for k in K_VALUES}
    result = E7EmbedResult(
        split="dev",
        arms=[arm],
        questions=[QuestionScores(id="d3", scored=False, metrics=unscored)],
        corpus_chunks=6,
        gold_unverified=0,
        spend_eur=Decimal(0),
    )

    report = e7_embed_report(result)

    assert "No question of this split has a gold passage yet: no metric." in report["notes"]
    assert report["set_sizes"] == {"questions": 1, "scored": 0}
    assert set(report["metrics"].values()) == {None}
