"""MKC-34 (E6): gap tests from the test agent's mutation pass (lane file "Mutation pass
(MKC-34)"). Each one kills a mutant the red and development tests let through.

- The cap's projection with a non-zero input price, where the input bound, the largest
  output so far and the dearest call so far give different answers (P2 to P5).
- A call refused by the cap stops the candidate even when the arm swallows the refusal, as
  the harness does (P7).
- The input bound counts a message's own images, the tools and the output schema (P13 to
  P15).
- `image_size` and `image_tokens` give the exact bound: ceil, a JPEG's DHT segment before
  its start-of-frame, fill bytes, truncated headers (I1 to I4, I8, I9).
- Each E2 number in its own field (A1), latency as the mean per call (A3), a candidate's
  override limited to its own pass (C1), a model named twice refused (L5).
"""

import struct
import time
import zlib
from collections.abc import Callable, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
from pydantic import BaseModel, Field

from mkc.models.client import ModelClient
from mkc.models.config import ModelsConfig
from mkc.models.types import Image, Message, ToolSpec
from tests.eval.bench import concept, key, module
from tests.eval.e6_fixtures import (
    GOOD,
    INFER_A,
    KEYS,
    Fleet,
    base_config,
    candidates_yaml,
    fake_extract,
    gold,
    write_candidates,
)
from tests.models.fakes import FakeChatModel, ai

READER = "openrouter:x/gaps"


def payloads(n: int) -> dict[str, dict[str, Any]]:
    return {key(x): concept(x) for x in ["5.1", "7.1", "6.1"][:n]}


def scripted(tokens: Sequence[tuple[int, int]]) -> FakeChatModel:
    """Replies with the given (input, output) token counts in turn."""
    return FakeChatModel(responses=[ai("bad", input_tokens=i, output_tokens=o) for i, o in tokens])


def run(
    tmp_path: Path, model: FakeChatModel, gold: dict[str, Any], cap: float, *,
    input_price: float, output_price: float, extract: Callable[[Any, Sequence[str]], Any],
) -> dict[str, Any]:  # fmt: skip
    e6 = module("e6")
    provider, name = READER.split(":", 1)
    entry = {"provider": provider, "model": name,
             "price": {"input": input_price, "output": output_price}}  # fmt: skip
    data = {"split": "dev", "keys": list(gold), "roles": {"extract_vision": [entry]}}
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    def make_client(config: ModelsConfig, tracers: Sequence[Any]) -> ModelClient:
        return ModelClient(config, lambda p, m, t: model, tracers=tracers)

    return dict(
        e6.run_e6(gold, e6.load_candidates(path), config=base_config(),
                  make_client=make_client, extract=extract, max_eur=cap)
    )  # fmt: skip


def chat_each(content: Callable[[str], str]) -> Callable[[Any, Sequence[str]], Any]:
    def extract(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        for k in keys:
            client.chat("extract_vision", [Message(role="user", content=content(k))])
        return {}

    return extract


# --- the projection with an input price -----------------------------------------------


def test_the_projection_adds_the_largest_output_so_far_to_the_input_bound(
    tmp_path: Path,
) -> None:
    """USD 50 per million input, 100 output; every request is over 2,000 bytes (over EUR
    0.1 of input) and each reply 0 input and 1,000 output tokens (EUR 0.1). Before call 2
    the bound is its input (over 0.1) plus the largest output so far (0.1): with the 0.1
    spent, over 0.3, past a cap of 0.28, so call 2 is not made. Without the output term,
    or with the output priced at the input price, the bound falls to about 0.2 or 0.25
    and call 2 would be made."""
    model = scripted([(0, 1000)] * 3)
    report = run(tmp_path, model, payloads(2), 0.28, input_price=50.0, output_price=100.0,
                 extract=chat_each(lambda k: "x" * 2000 + k))  # fmt: skip
    assert len(model.seen) == 1
    assert float(report["spend_eur"]) == pytest.approx(0.1)
    assert report["not_run"] == [report["cases"][0]["key"]]


def test_the_projection_is_never_below_the_dearest_call_so_far(tmp_path: Path) -> None:
    """USD 100 per million input; small requests (under EUR 0.01 of input), but call 1
    reports 10,000 input tokens (EUR 1.0), calls 2 and 3 report 100 (EUR 0.01). With a cap
    of 2.005: before call 2, 1.0 + 1.0 fits; before call 3, 1.01 + 1.0 passes it, so call 3
    is not made. A projection from the request alone, or from the last call (0.01), would
    make it."""
    model = scripted([(10_000, 0), (100, 0), (100, 0)])
    report = run(tmp_path, model, payloads(3), 2.005, input_price=100.0, output_price=100.0,
                 extract=chat_each(lambda k: f"read {k}"))  # fmt: skip
    assert len(model.seen) == 2
    assert float(report["spend_eur"]) == pytest.approx(1.01)
    assert report["not_run"] == [report["cases"][0]["key"]]


# --- a refused call stops the candidate, even when the arm swallows it -----------------


def test_no_call_is_made_after_a_refusal_the_arm_swallowed(tmp_path: Path) -> None:
    """The harness catches the cap's refusal as an item failure and goes on to the next
    item. The first request (20,000 bytes at USD 100 per million, EUR 2) passes a cap of
    EUR 1 and is refused; the next ones are small and would fit, but no call is made after
    the cap was reached."""
    model = scripted([(1, 1)] * 3)
    sizes = iter([20_000, 10, 10])

    def extract(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        for _ in keys:
            try:
                client.chat("extract_vision", [Message(role="user", content="x" * next(sizes))])
            except Exception:  # the harness swallows a failed item
                continue
        return {}

    report = run(tmp_path, model, payloads(3), 1.0, input_price=100.0, output_price=100.0,
                 extract=extract)  # fmt: skip
    assert model.seen == []
    assert report["cases"][0]["status"] == "max_eur"
    assert float(report["spend_eur"]) == 0.0


# --- what a request's input bound counts -----------------------------------------------

BIG = 20_000
"""Bytes of a request part: at USD 100 per million input tokens, EUR 2, over a EUR 1 cap."""


class Args(BaseModel):
    page: int


class Wide(BaseModel):
    text: str = Field(description="d" * BIG)


def one_call(call: Callable[[Any, list[Message]], Any]) -> Callable[[Any, Sequence[str]], Any]:
    def extract(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        for _ in keys:
            call(client, [Message(role="user", content="read")])
        return {}

    return extract


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda c, m: c.chat("extract_vision", [Message(
            role="user", content="read",
            images=(Image(media_type="image/png", data=b"x" * BIG),))]), id="message-image"),
        pytest.param(lambda c, m: c.chat_with_tools(
            "extract_vision", m, [ToolSpec("t", "d" * BIG, Args)]), id="tool-description"),
        pytest.param(lambda c, m: c.chat_structured("extract_vision", m, Wide),
                     id="structured-schema"),
    ],
)  # fmt: skip
def test_the_input_bound_counts_every_part_of_the_request(
    tmp_path: Path, call: Callable[[Any, list[Message]], Any]
) -> None:
    """A message's own images, the tools and the output schema are sent with the request,
    so each counts in its input bound: here each alone passes the cap, and nothing is
    called."""
    model = scripted([(1, 1)])
    report = run(tmp_path, model, payloads(1), 1.0, input_price=100.0, output_price=100.0,
                 extract=one_call(call))  # fmt: skip
    assert model.seen == []
    assert report["cases"][0]["status"] == "max_eur"


# --- image_size and image_tokens -------------------------------------------------------


def png(width: int, height: int) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    chunk = struct.pack(">I", len(ihdr)) + b"IHDR" + ihdr
    return b"\x89PNG\r\n\x1a\n" + chunk + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr))


def sof(width: int, height: int) -> bytes:
    return b"\xff\xc0" + struct.pack(">HBHHB", 17, 8, height, width, 3) + bytes(9)


def jpeg(width: int, height: int, *, before: bytes = b"") -> bytes:
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF" + bytes(10)
    return b"\xff\xd8" + app0 + before + sof(width, height) + bytes(16)


DHT = b"\xff\xc4" + struct.pack(">H", 12) + b"\x01" * 10
"""A Huffman table segment: marker 0xC4 is in the SOF range but is not a frame header."""


def tokens(data: bytes) -> int:
    return int(module("e6").image_tokens(Image(media_type="image/png", data=data)))


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (png(1, 1), 1),  # ceil(1 / 750), never 0
        (png(1000, 1001), 1335),  # ceil(1,001,000 / 750) = ceil(1334.67)
        (png(3000, 4000), 16_000),
        (jpeg(3000, 4000), 16_000),
        (jpeg(1, 1), 1),
    ],
)
def test_an_images_tokens_are_the_ceiling_of_its_pixels_over_750(
    data: bytes, expected: int
) -> None:
    assert tokens(data) == expected


def test_a_jpeg_huffman_table_before_the_frame_is_skipped() -> None:
    data = jpeg(3000, 4000, before=DHT)
    assert module("e6").image_size(data) == (3000, 4000)
    assert tokens(data) == 16_000


def test_fill_bytes_before_a_jpeg_marker_are_skipped() -> None:
    data = jpeg(300, 400, before=b"\xff\xff")
    assert module("e6").image_size(data) == (300, 400)


def test_a_truncated_png_header_falls_back_to_the_bytes() -> None:
    data = png(3000, 4000)[:20]  # the width, but not the height
    assert module("e6").image_size(data) is None
    assert tokens(data) == 20


def test_a_truncated_jpeg_frame_header_falls_back_to_the_bytes() -> None:
    data = b"\xff\xd8\xff\xc0\x00\x11\x08\x0f\xa0"  # SOF0 cut after the height's first byte
    assert module("e6").image_size(data) is None
    assert tokens(data) == len(data)


# --- the report: accuracy fields, latency, per-candidate config -------------------------


def fleet_run(
    tmp_path: Path, fleet: Fleet, text: str, extract: Callable[..., Any] | None = None
) -> dict[str, Any]:
    e6 = module("e6")
    payloads = gold()
    return dict(
        e6.run_e6(
            payloads, e6.load_candidates(write_candidates(tmp_path / "c.yaml", text)),
            config=base_config(), make_client=fleet.make_client(),
            extract=extract or fake_extract(payloads),
        )
    )  # fmt: skip


def test_each_e2_number_goes_to_its_own_field(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E2 on the fixture gold gives equal top-1 and top-2; four distinct numbers tell the
    fields apart."""
    result = SimpleNamespace(top1=0.1, top2=0.2, recall=0.3, mean_set_size=4.0)
    monkeypatch.setattr(module("e2"), "run_e2", lambda *a, **k: result)
    report = fleet_run(tmp_path, Fleet(), candidates_yaml(roles={"infer_lbs": [INFER_A]}))
    assert report["cases"][0]["accuracy"] == {
        "top1": 0.1, "top2": 0.2, "recall": 0.3, "mean_set_size": 4.0,
    }  # fmt: skip


class Slow(Fleet):
    """Each call takes at least 50 ms."""

    def factory(self, provider: Any, model: str, timeout: float) -> Any:
        fake = super().factory(provider, model, timeout)
        real = fake._generate

        def slow(*args: Any, **kwargs: Any) -> Any:
            time.sleep(0.05)
            return real(*args, **kwargs)

        object.__setattr__(fake, "_generate", slow)
        return fake


def test_latency_is_the_mean_per_call_not_the_sum(tmp_path: Path) -> None:
    """Three calls of at least 50 ms each: the mean is 50 or more, the sum 150 or more."""
    fleet = Slow()
    report = fleet_run(tmp_path, fleet, candidates_yaml(roles={"extract_vision": [GOOD]}))
    (row,) = report["cases"]
    assert row["calls"] == len(KEYS) == 3
    assert 50 <= row["latency_ms"] < 150


def test_a_candidate_overrides_only_its_own_pass(tmp_path: Path) -> None:
    """`infer_lbs` listed first: the extraction pass that follows still calls `infer_lbs`
    (as `validate_draft` does) on the base model, not on the inference candidate before it."""
    payloads = gold()
    inner = fake_extract(payloads)

    def extract(client: Any, keys: Sequence[str]) -> Any:
        for k in keys:
            client.chat("infer_lbs", [Message(role="user", content=f"check {k}")])
        return inner(client, keys)

    fleet = Fleet()
    text = candidates_yaml(roles={"infer_lbs": [INFER_A], "extract_vision": [GOOD]})
    fleet_run(tmp_path, fleet, text, extract)
    assert fleet.calls(INFER_A) == len(KEYS)  # its own E2 pass only
    assert fleet.calls("openrouter:a/base") == len(KEYS)


def test_the_loader_refuses_a_model_named_twice_in_a_role(tmp_path: Path) -> None:
    text = candidates_yaml(roles={"infer_lbs": [INFER_A, INFER_A]})
    with pytest.raises(ValueError, match="twice"):
        module("e6").load_candidates(write_candidates(tmp_path / "c.yaml", text))
