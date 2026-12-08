"""The E3 judge: an LLM scores the advisor's explanation against a rubric (MKC-39, feature 56,
design 11.4, capstone item 8, decision 148).

One `chat_structured` call per case through `ModelClient`, role `e3_judge`, schema
`Judgement`. The system message is the System section of `prompts/e3_judge.v1.md`; the site
and the recommendation (its explanation, concepts, citations and questions) go into the user
message as data inside tags, so an instruction in an explanation stays data. The judge does
not see the expected answer: it scores the explanation, the other E3 metrics score the
answer. A failed call or a reply that is no valid `Judgement` raises `ModelError`; the runner
counts it and goes on.
"""

import json
import re

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from mkc.advisor.explain import Recommendation
from mkc.eval.e3_sets import Scenario
from mkc.extraction.diagram import prompts_dir
from mkc.models.client import ModelClient
from mkc.models.prompt_catalog import INSTRUCTION, SYSTEM, ResolvedPrompt
from mkc.models.types import Message, ModelConfigError, ModelError

PROMPT_VERSION = "e3_judge.v1"
PROMPT_ID = "e3_judge"

RUBRIC = ("faithfulness", "completeness", "honesty", "clarity")
"""The criteria, each a 1 to 5 score in `Judgement`; the prompt file defines them."""

_SCORE = Field(ge=1, le=5)


class Judgement(BaseModel):
    """The judge's scores for one explanation, 1 (poor) to 5 (excellent) per criterion."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    faithfulness: int = _SCORE
    completeness: int = _SCORE
    honesty: int = _SCORE
    clarity: int = _SCORE
    rationale: str = Field(description="one or two sentences on the lowest score")


def load_prompt(version: str = PROMPT_VERSION) -> tuple[str, str]:
    """The prompt file's System and Instruction sections (`MKC_PROMPTS_DIR`); a file that
    cannot be read or lacks a section is a `ModelConfigError`."""
    folder = prompts_dir()
    try:
        content = (folder / f"{version}.md").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ModelConfigError(f"prompt {version} cannot be read") from error
    sections = dict(re.findall(r"^## (\w+)\n(.*?)(?=^## |\Z)", content, re.M | re.S))
    missing = {"System", "Instruction"} - set(sections)
    if missing:
        raise ModelConfigError(f"prompt {version} lacks the sections {sorted(missing)}")
    return sections["System"].strip(), sections["Instruction"].strip()


def _data(tag: str, value: object) -> str:
    """JSON inside a tag, with no `<` or `>`, so nothing in it can close or open a tag. Keys
    are sorted: the same case gives the same request, which replay is keyed on."""
    body = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return f"<{tag}>" + body.replace("<", "\\u003c").replace(">", "\\u003e") + f"</{tag}>"


def build_messages(
    scenario: Scenario, recommendation: Recommendation, prompt: ResolvedPrompt | None = None
) -> list[Message]:
    """`prompt` is the client's resolved prompt (MKC-595.14); the file's when None."""
    if prompt is None:
        system, instruction = load_prompt()
    else:
        system, instruction = prompt.part(SYSTEM), prompt.part(INSTRUCTION)
    facts = scenario.facts.model_dump(mode="json", exclude={"flagged", "unchecked"})
    user = "\n\n".join(
        [
            instruction,
            _data("site_description", scenario.text),
            _data("site_facts", facts),
            _data("recommendation", recommendation.model_dump(mode="json")),
        ]
    )
    return [Message(role="system", content=system), Message(role="user", content=user)]


def judge(client: ModelClient, scenario: Scenario, recommendation: Recommendation) -> Judgement:
    """Score one recommendation's explanation; `ModelError` when the call fails or the reply
    is no valid `Judgement`."""
    prompt = client.prompt(PROMPT_ID)
    messages = build_messages(scenario, recommendation, prompt)
    reply = client.chat_structured("e3_judge", messages, Judgement, prompt_version=prompt.version)
    try:
        return Judgement.model_validate(reply.parsed)
    except ValidationError as error:
        raise ModelError(f"the judge's reply is no valid Judgement: {error}") from error
