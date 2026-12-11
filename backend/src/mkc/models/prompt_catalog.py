"""Every prompt a model call sends, as parts (MKC-595.14, issue #609, decision 287).

A prompt is its file default (a `backend/prompts/<id>.v<n>.md` file or a Python constant)
split into parts in the order they are sent. Exactly one part is editable: the task
instruction. The other parts are fixed: the data-not-instructions rules, the `<tool_result>`
rule, the tag names and the reply's fields or schema. Joined, the default parts are the text
sent before MKC-595.14, byte for byte, so the replay recordings still match.

- A file prompt has two parts: its "System" section (fixed) and its "Instruction" section
  (editable). The code sends the System as the system message and starts the user message
  with the Instruction.
- A Python constant is cut where its task sentence ends (each module's `*_TASK` and
  `*_RULES`).

The modules are imported only when a prompt is asked for, so this module imports none of them.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from importlib import import_module

from mkc.models.types import ModelConfigError, Role

SYSTEM = "System"
INSTRUCTION = "Instruction"
TASK = "Task"
RULES = "Rules"
FIELDS = "Fields"


@dataclass(frozen=True)
class PromptPart:
    name: str
    text: str
    editable: bool


@dataclass(frozen=True)
class ResolvedPrompt:
    """A prompt as the next call sends it: its file default or the newest stored version."""

    prompt_id: str
    version: str
    """The file version (`ask_why.v1`) or the stored one (`ask_why.db<id>`)."""
    parts: tuple[PromptPart, ...]
    source: str
    """The repo path of the default: the versioned file or the Python module."""
    joiner: str = ""
    """What stands between two parts in `text`: "" for one string cut in parts, a blank line
    for parts sent as separate messages (a System and an Instruction)."""

    @property
    def text(self) -> str:
        """The full prompt as sent: every part in order."""
        return self.joiner.join(p.text for p in self.parts)

    def part(self, name: str) -> str:
        for part in self.parts:
            if part.name == name:
                return part.text
        raise KeyError(f"prompt {self.prompt_id} has no part {name!r}")

    @property
    def editable(self) -> PromptPart:
        return next(p for p in self.parts if p.editable)

    def with_text(self, name: str, text: str, version: str) -> "ResolvedPrompt":
        """The prompt with its editable part `name` replaced; a fixed part is never replaced."""
        parts = tuple(
            replace(p, text=text) if p.name == name and p.editable else p for p in self.parts
        )
        return replace(self, parts=parts, version=version)


@dataclass(frozen=True)
class PromptDefault:
    prompt_id: str
    roles: tuple[Role, ...]
    """The roles whose calls send it."""
    load: Callable[[], ResolvedPrompt]


def _attr(module: str, name: str) -> str:
    value = getattr(import_module(module), name)
    if not isinstance(value, str):
        raise TypeError(f"{module}.{name} is not a prompt text")
    return value


def _file(prompt_id: str, module: str, constant: str, roles: Sequence[Role]) -> PromptDefault:
    """A file prompt; `module.constant` names the file version the code uses."""

    def load() -> ResolvedPrompt:
        from mkc.extraction.diagram import load_prompt

        version = _attr(module, constant)
        try:
            prompt = load_prompt(version)
        except (OSError, ValueError) as error:
            raise ModelConfigError(f"prompt {version} cannot be read") from error
        parts = (
            PromptPart(SYSTEM, prompt.system, editable=False),
            PromptPart(INSTRUCTION, prompt.instruction, editable=True),
        )
        source = f"backend/prompts/{version}.md"
        return ResolvedPrompt(prompt_id, version, parts, source, joiner="\n\n")

    return PromptDefault(prompt_id, tuple(roles), load)


def _code(
    prompt_id: str,
    module: str,
    parts: Sequence[tuple[str, str, bool]],
    roles: Sequence[Role],
    joiner: str = "",
    version: str | None = None,
) -> PromptDefault:
    """A prompt held in Python constants: (part name, constant, editable) in sent order.
    `version` names the module's constant that holds the file default's version; without
    one it is `<id>.v1`."""

    def load() -> ResolvedPrompt:
        built = tuple(PromptPart(name, _attr(module, attr), on) for name, attr, on in parts)
        source = "backend/src/" + module.replace(".", "/") + ".py"
        found = _attr(module, version) if version is not None else f"{prompt_id}.v1"
        return ResolvedPrompt(prompt_id, found, built, source, joiner=joiner)

    return PromptDefault(prompt_id, tuple(roles), load)


CATALOG: tuple[PromptDefault, ...] = (
    _code("extract_system", "mkc.harness.prompts",
          [(TASK, "SYSTEM_TASK", True), (RULES, "SYSTEM_RULES", False),
           (FIELDS, "SYSTEM_FIELDS", False)], ["extract_vision"], version="PROMPT_VERSION"),
    _file("read_diagram", "mkc.extraction.diagram", "PROMPT_VERSION", ["extract_vision"]),
    _code("vision_check", "mkc.extraction.vision_check",
          [(SYSTEM, "SYSTEM", False), (TASK, "TASK", True), ("Schema", "SCHEMA", False)],
          ["extract_vision"], joiner="\n\n"),
    _code("facts", "mkc.advisor.facts",
          [(TASK, "SYSTEM_TASK", True), (RULES, "SYSTEM_RULES", False)], ["facts"]),
    _file("ask_why", "mkc.rag.answer", "PROMPT_VERSION", ["explain"]),
    _file("gold_draft", "mkc.gold.draft", "PROMPT_VERSION", ["gold_draft"]),
    _file("infer_lbs", "mkc.extraction.infer", "PROMPT_VERSION", ["infer_lbs"]),
    _code("decide", "mkc.decision.llm",
          [(TASK, "SYSTEM_TASK", True), (RULES, "SYSTEM_RULES", False)], ["decide"]),
    _code("rule_draft", "mkc.advisor.drafting",
          [(TASK, "DRAFT_TASK", True), (RULES, "DRAFT_RULES", False)], ["rule_draft"]),
    _code("rule_check", "mkc.advisor.drafting",
          [(TASK, "CHECK_TASK", True), (RULES, "CHECK_RULES", False)], ["rule_check"]),
    _file("e3_judge", "mkc.eval.e3_judge", "PROMPT_VERSION", ["e3_judge"]),
    _file("e6_judge", "mkc.eval.e6_judge", "PROMPT_VERSION", ["e6_judge"]),
    _file("e7_faithfulness", "mkc.eval.e7", "FAITHFULNESS_PROMPT", ["e7_judge"]),
    _file("e7_answer_relevancy", "mkc.eval.e7", "RELEVANCY_PROMPT", ["e7_judge"]),
    _file("e7_context_precision", "mkc.eval.e7", "CONTEXT_PROMPT", ["e7_judge"]),
    _file("rerank", "mkc.rag.rerank", "RERANK_PROMPT", ["rerank"]),
)  # fmt: skip

BY_ID: dict[str, PromptDefault] = {p.prompt_id: p for p in CATALOG}


def prompt_ids(role: Role) -> list[str]:
    """The prompts a role's calls send, in catalogue order."""
    return [p.prompt_id for p in CATALOG if role in p.roles]


def default_prompt(prompt_id: str) -> ResolvedPrompt:
    """The file default; an unknown id is a `KeyError`."""
    return BY_ID[prompt_id].load()
