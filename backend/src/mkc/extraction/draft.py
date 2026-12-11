"""`MesskonzeptDraft`: one concept as stored (MKC-23.1, design 7); `ExtractedDraft`: as the
model sends it to `save_draft`, its `source` without the document (MKC-667, decision 319).

The fields are design section 7's Messkonzept without `status`, `approved_by` and
`approved_at`: those belong to the approval (MKC-29), and the model can't set them. Keys
(document hash, concept key) come from the harness, never from the draft (decision 56).
`extra="forbid"` at every level, so an unknown field is refused, not dropped (but for the
`document` a model still sends in `ExtractedDraft`'s `source`, decision 319).

The JSON schema of the draft (for prompts that write a draft) is exported to `SCHEMA_FILE`;
`read_diagram` (MKC-26) sends its own `ReadTopology` schema instead. A test checks
that the file equals `model_json_schema()`. After a change to the model, run
`uv run python -m mkc.extraction.draft` to write it again.
"""

from pathlib import Path
from typing import Annotated, Any, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StrictInt, model_validator

SCHEMA_FILE = Path(__file__).resolve().parents[3] / "prompts" / "messkonzept_draft.schema.json"


def _no_nul(value: str) -> str:
    if "\x00" in value:
        raise ValueError("a NUL character is not allowed")  # Postgres JSONB refuses it
    return value


Text = Annotated[str, Field(min_length=1), AfterValidator(_no_nul)]
"""A non-empty string without NUL."""

Purpose = Literal[
    "Bezug", "Einspeisung", "Zweirichtung", "Erzeugung", "Abgrenzung", "sVE",
    "Summenzähler",  # MKC-26 (decision 92): Berlin concept 6's sum meter (gold batch 1)
]  # fmt: skip
Direction = Literal["Bezug", "Einspeisung"]
ComponentKind = Literal["G", "B", "WR", "SE", "SV", "sVE", "S"]
"""G generator, B battery, WR inverter, SE control unit, SV/sVE, S sensor (section 7)."""


class _Part(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MeterType(_Part):
    """The meter type the operator prints for one power band."""

    band: Text = Field(
        description="the power band exactly as printed (an extract_tables row's bands), e.g."
        " 'bis 30 kVA'; never a band the document does not print"
    )
    type: Text = Field(description="the meter type as printed")


class Meter(_Part):
    label: Text = Field(description="as printed: Z1, Z2, Z3, Zsv ...")
    purpose: Purpose
    directions: list[Direction] = Field(min_length=1)
    upstream: Text | None = Field(
        description="label of the parent meter; null at the grid connection"
    )
    types: list[MeterType] = Field(default_factory=list, description="optional, per power band")


class Component(_Part):
    kind: ComponentKind
    attached_to: Text = Field(description="label of the meter the component hangs on")


class Formula(_Part):
    expression: Text
    provenance: Literal["printed", "derived"] = Field(
        description="printed by the operator, or derived and marked as such"
    )


class Lbs(_Part):
    code: Annotated[str, Field(pattern=r"^[0-9]{13}$", description="13 digits, no spaces")]
    condition: Text | None = Field(
        default=None, description="e.g. 'mit gemessener Erzeugung'; null if none"
    )
    provenance: Literal["stated", "inferred"] = Field(
        description="stated: printed by the operator; inferred: derived, never shown as stated"
    )
    rationale: Text


class Source(_Part):
    document: Text = Field(description="the document hash; set by the harness, never by the model")
    page: StrictInt = Field(ge=1)


# `source` as the model writes it (MKC-667, decision 319): the page only. The harness sets
# `document`; a `document` a model still sends is dropped, not refused. No docstring: a class
# docstring is sent to the model as the schema's description.
class ExtractedSource(_Part):
    page: StrictInt = Field(ge=1)

    @model_validator(mode="before")
    @classmethod
    def _drop_document(cls, value: Any) -> Any:
        if isinstance(value, dict) and "document" in value:
            return {k: v for k, v in value.items() if k != "document"}
        return value


class _Concept(_Part):
    """The fields of a draft but its `source`."""

    operator: Text
    number: Text = Field(description="the concept number as printed, e.g. '3.2'")
    title: Text
    applications: list[Text]
    meters: list[Meter] = Field(min_length=1)
    components: list[Component]
    formulas: list[Formula] = Field(default_factory=list, description="optional")
    lbs: list[Lbs]
    footnotes: list[Text]

    @model_validator(mode="after")
    def _drop_repeated_meters(self) -> Self:
        """A meter that repeats an earlier one exactly (every field equal) is dropped, the
        first kept and the order unchanged (MKC-655, decision 309: Berlin run 3 listed the
        consumer meter `Z` four times). Meters that differ but share a label stay; the rule
        `meter_label_repeated` of `validate_draft` reports them. The JSON schema is unchanged."""
        kept: list[Meter] = []
        for meter in self.meters:
            if meter not in kept:
                kept.append(meter)
        if len(kept) != len(self.meters):
            self.meters = kept
        return self


class MesskonzeptDraft(_Concept):
    """One Messkonzept as extracted (section 7), before approval."""

    source: Source


# The draft as the model sends it to `save_draft` (MKC-667, decision 319): a `MesskonzeptDraft`
# whose `source` holds the page only. The harness stamps the document hash
# (`mkc.harness.drafts.stamp_source`), so the stored body is a `MesskonzeptDraft`.
class ExtractedDraft(_Concept):
    """One Messkonzept as extracted (section 7), before approval."""

    source: ExtractedSource


def export_schema(path: Path = SCHEMA_FILE) -> Path:
    """Write `MesskonzeptDraft`'s JSON schema to `path` (UTF-8, indented, one final newline)."""
    import json

    text = json.dumps(MesskonzeptDraft.model_json_schema(), indent=2, ensure_ascii=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    print(export_schema())
