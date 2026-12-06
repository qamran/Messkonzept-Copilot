"""MKC-34 (E6), ruling A9: how `--max-eur` foresees the next call (development agent's tests).

The projection is an upper bound: the request's input (its size in bytes, at least its token
count) at the input price, plus the largest output of a call so far for that candidate and
role at the output price; never less than the most expensive call so far for that candidate
and role. Every model method counts, not only `chat`.

The input price is 0 here unless a test says otherwise, so only the output side decides.
Every candidate is priced at USD 100 per million output tokens (1 EUR = 1 USD).
"""

import struct
import zlib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import BaseModel

from mkc.models.client import ModelClient
from mkc.models.config import ModelsConfig
from mkc.models.types import Image, Message, ToolSpec
from tests.eval.bench import concept, key, module
from tests.eval.e6_fixtures import base_config
from tests.models.fakes import FakeChatModel, ai

READER = "openrouter:x/steps"
OUT_PRICE = 100.0  # USD per million output tokens
UNIT = OUT_PRICE / 1_000_000  # EUR per output token


def payloads(n: int) -> dict[str, dict[str, Any]]:
    numbers = ["5.1", "7.1", "6.1", "6.2", "6.3"][:n]
    return {key(x): concept(x) for x in numbers}


def candidates(path: Path, keys: Sequence[str], *, input_price: float = 0.0) -> Any:
    provider, model = READER.split(":", 1)
    entry = {"provider": provider, "model": model,
             "price": {"input": input_price, "output": OUT_PRICE}}  # fmt: skip
    data = {"split": "dev", "keys": list(keys), "roles": {"extract_vision": [entry]}}
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return module("e6").load_candidates(path)


class Steps(FakeChatModel):
    """Answers with the given output-token counts in turn, 0 input tokens."""

    def __init__(self, outputs: Sequence[int]) -> None:
        super().__init__(responses=[ai("bad", input_tokens=0, output_tokens=n) for n in outputs])

    def with_structured_output(self, schema: Any, **kwargs: Any) -> Any:
        model = self

        class Structured:
            def invoke(self, messages: Any) -> dict[str, Any]:
                raw = model.invoke(messages)
                return {"raw": raw, "parsed": Reply(text="x"), "parsing_error": None}

        return Structured()


class Reply(BaseModel):
    text: str


class Args(BaseModel):
    page: int


def run(
    tmp_path: Path, model: Steps, gold: dict[str, Any], cap: float | None, method: str = "chat",
    input_price: float = 0.0, content: str = "read", image: bytes = b"p",
) -> dict[str, Any]:  # fmt: skip
    e6 = module("e6")

    def make_client(config: ModelsConfig, tracers: Sequence[Any]) -> ModelClient:
        return ModelClient(config, lambda p, m, t: model, tracers=tracers)

    def extract(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        for k in keys:
            sent = [Message(role="user", content=f"{content} {k}")]
            if method == "chat":
                client.chat("extract_vision", sent)
            elif method == "vision":
                client.vision("extract_vision", sent, [Image(media_type="image/png", data=image)])
            elif method == "chat_with_tools":
                client.chat_with_tools("extract_vision", sent, [ToolSpec("t", "a tool", Args)])
            else:
                client.chat_structured("extract_vision", sent, Reply)
        return {}

    found = candidates(tmp_path / "c.yaml", list(gold), input_price=input_price)
    return dict(
        e6.run_e6(gold, found, config=base_config(), make_client=make_client, extract=extract,
                  max_eur=cap)
    )  # fmt: skip


def test_a_cheap_call_after_a_dear_one_does_not_lower_the_projection(tmp_path: Path) -> None:
    """Output tokens 5, 1, 5 under a cap of 10 units: calls 1 and 2 fit (5 + 5 <= 10 before
    call 2); before call 3 the projection is the dearest call so far (5), so 6 + 5 = 11 would
    pass the cap and call 3 is not made. A projection from the last call (1) would make it and
    end at 11."""
    model = Steps([5, 1, 5])
    report = run(tmp_path, model, payloads(3), cap=10 * UNIT)
    assert len(model.seen) == 2
    assert float(report["spend_eur"]) == pytest.approx(6 * UNIT)
    assert float(report["spend_eur"]) <= 10 * UNIT + 1e-12
    (row,) = report["cases"]
    assert row["accuracy"] is None
    assert report["not_run"] == [row["key"]]


@pytest.mark.parametrize("method", ["vision", "chat_with_tools", "chat_structured"])
def test_every_model_method_counts_against_the_cap(tmp_path: Path, method: str) -> None:
    """One output token per call: a cap of 2.5 units lets two calls fit and stops the third,
    whatever the method."""
    model = Steps([1])
    report = run(tmp_path, model, payloads(3), cap=2.5 * UNIT, method=method)
    assert len(model.seen) == 2, method
    assert float(report["spend_eur"]) <= 2.5 * UNIT + 1e-12
    assert report["cases"][0]["accuracy"] is None


def test_the_first_call_is_bounded_by_its_input(tmp_path: Path) -> None:
    """No call so far, but the request alone (over 2,000 bytes at USD 100 per million input
    tokens, so over EUR 0.0002) would pass a cap of EUR 0.0001: nothing is called."""
    model = Steps([1])
    report = run(tmp_path, model, payloads(1), cap=0.0001, input_price=100.0,
                 content="x" * 2000)  # fmt: skip
    assert model.seen == []
    assert float(report["spend_eur"]) == 0.0
    assert report["not_run"] == [report["cases"][0]["key"]]


def test_without_a_cap_every_call_is_made(tmp_path: Path) -> None:
    model = Steps([5, 1, 5])
    report = run(tmp_path, model, payloads(3), cap=None)
    assert len(model.seen) == 3
    assert float(report["spend_eur"]) == pytest.approx(11 * UNIT)
    assert report["not_run"] == []


# --- ruling A12: an image is bounded by its pixels, not its bytes -------------------------


def png(width: int, height: int, size: int) -> bytes:
    """A PNG's signature and IHDR (width, height), padded to `size` bytes."""
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    chunk = struct.pack(">I", len(ihdr)) + b"IHDR" + ihdr
    chunk += struct.pack(">I", zlib.crc32(b"IHDR" + ihdr))
    head = b"\x89PNG\r\n\x1a\n" + chunk
    return head + bytes(size - len(head))


def jpeg(width: int, height: int, size: int) -> bytes:
    """A JPEG's SOI, an APP0 segment and a SOF0 segment (height, width), padded."""
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF" + bytes(1) + bytes(9)
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 17, 8, height, width, 3) + bytes(9)
    head = b"\xff\xd8" + app0 + sof
    return head + bytes(size - len(head))


def test_a_realistic_render_does_not_trip_the_cap_at_the_first_call(tmp_path: Path) -> None:
    """A 3000x4000 render of 4 MB at USD 2 per million input tokens: by its bytes it would
    project over USD 8 and pass a EUR 1 cap; by its pixels (16,000 tokens, ceil(12,000,000 /
    750)) it projects about USD 0.03, so every call is made."""
    model = Steps([1])
    image = png(3000, 4000, 4_000_000)
    report = run(tmp_path, model, payloads(3), cap=1.0, method="vision", input_price=2.0,
                 image=image)  # fmt: skip
    assert len(model.seen) == 3
    assert report["not_run"] == []


def test_a_jpeg_is_bounded_by_its_pixels_too(tmp_path: Path) -> None:
    model = Steps([1])
    image = jpeg(3000, 4000, 4_000_000)
    report = run(tmp_path, model, payloads(1), cap=1.0, method="vision", input_price=2.0,
                 image=image)  # fmt: skip
    assert len(model.seen) == 1
    assert report["not_run"] == []


def test_the_pixel_bound_still_stops_a_call_that_could_pass(tmp_path: Path) -> None:
    """The same render at USD 100 per million: 16,000 tokens project EUR 1.6, over a EUR 1
    cap, so nothing is called."""
    model = Steps([1])
    image = png(3000, 4000, 4_000_000)
    report = run(tmp_path, model, payloads(1), cap=1.0, method="vision", input_price=100.0,
                 image=image)  # fmt: skip
    assert model.seen == []
    assert report["not_run"] == [report["cases"][0]["key"]]


def test_an_image_whose_size_cannot_be_read_counts_as_its_bytes(tmp_path: Path) -> None:
    """Not a PNG or JPEG header: 200,000 bytes at USD 100 per million project EUR 20, over
    a EUR 1 cap (its pixels are not known), so nothing is called."""
    model = Steps([1])
    report = run(tmp_path, model, payloads(1), cap=1.0, method="vision", input_price=100.0,
                 image=b"x" * 200_000)  # fmt: skip
    assert model.seen == []
    assert report["not_run"] == [report["cases"][0]["key"]]
