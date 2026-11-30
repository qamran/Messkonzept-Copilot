"""MKC-47: a fake chat model for the LLM fallback of the decision layer (no network, no key).

The fallback's model-facing schema is the development agent's choice, so this fake does not
pin it: it answers with a tool call named after the tool that `with_structured_output` bound,
and fills each top-level property of that tool's JSON schema from two scripted values by its
JSON type (assumption 5 in `handoff/lane-c.md`):

- `number`: `number` (a Noul probability or a Score level);
- `integer`: `round(number)`;
- `boolean`: `number >= 0.5`;
- `string` with an `enum` (inline or through `$ref`): `label` if it is in the enum, else the
  first value; any other `string`: "synthetic".

It also records the keyword arguments of every `with_structured_output` call, so a test sees
the `method` that reached LangChain.
"""

from collections.abc import Callable, Sequence
from typing import Any

from langchain_core.language_models import LanguageModelInput
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import BaseModel, Field

from mkc.models.client import CallTrace, ModelClient
from tests.models.fakes import FakeChatModel, ai
from tests.models.test_client import Built, config


class EchoStructuredChatModel(FakeChatModel):
    number: float = 0.9
    label: str = ""
    structured_kwargs: list[dict[str, Any]] = Field(default_factory=list)
    tool: dict[str, Any] | None = None

    def with_structured_output(
        self, schema: dict[str, Any] | type, *, include_raw: bool = False, **kwargs: Any
    ) -> Runnable[LanguageModelInput, dict[str, Any] | BaseModel]:
        self.structured_kwargs.append(dict(kwargs))
        return super().with_structured_output(schema, include_raw=include_raw, **kwargs)

    def bind_tools(
        self,
        tools: Sequence[dict[str, Any] | type | Callable[..., Any]],
        **kwargs: Any,
    ) -> Runnable[Any, AIMessage]:
        self.tool = convert_to_openai_tool(tools[0])["function"]
        return super().bind_tools(tools, **kwargs)

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        self.seen.append(list(messages))
        if self.tool is None:
            raise AssertionError("the LLM fallback must use structured output")
        parameters = self.tool.get("parameters", {})
        args_ = {
            name: self._value(spec, parameters.get("$defs", {}))
            for name, spec in parameters.get("properties", {}).items()
        }
        call = {"id": "decide-1", "name": self.tool["name"], "args": args_}
        return ChatResult(generations=[ChatGeneration(message=ai("", tool_calls=[call]))])

    def _value(self, spec: dict[str, Any], defs: dict[str, Any]) -> Any:
        if "$ref" in spec:
            spec = defs[spec["$ref"].rsplit("/", 1)[-1]]
        if "enum" in spec:
            return self.label if self.label in spec["enum"] else spec["enum"][0]
        kind = spec.get("type")
        if kind == "number":
            return self.number
        if kind == "integer":
            return round(self.number)
        if kind == "boolean":
            return self.number >= 0.5
        return "synthetic"


def llm_client(
    number: float = 0.9, label: str = ""
) -> tuple[ModelClient, EchoStructuredChatModel, list[CallTrace]]:
    """A real `ModelClient` over the echo model; the traces show the role of each call."""
    model = EchoStructuredChatModel(responses=[ai("unused")], number=number, label=label)
    traces: list[CallTrace] = []
    return ModelClient(config(), Built(model), tracers=[traces.append]), model, traces
