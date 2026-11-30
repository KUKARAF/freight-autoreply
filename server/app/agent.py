"""A tool-calling loop that lets a user edit their Flow by chatting instead of filling a form.

The model is structurally unable to touch `auto_send`: no tool schema below ever carries that
parameter, and every handler below reads only the specific keys it whitelists out of the model's
JSON arguments, so a hallucinated `auto_send` key in a tool call is silently dropped on the floor
rather than ever reaching a Branch/Otherwise. `auto_send` is only ever flipped by the plain
non-LLM `/flow/auto-send` route in main.py.
"""

import json
import uuid
from typing import Any

import httpx
from pydantic import ValidationError

from .llm import LlmError, model_request_fields, post_chat, strip_thinking
from .models import Branch, Flow, Otherwise
from .settings import Settings

MAX_ITERATIONS = 6

SYSTEM_PROMPT = """You help a freight forwarding company edit its automatic chat-reply rules (its "Flow").

Shape of a Flow:
- `branches`: an ordered list of rules, checked top to bottom. The FIRST branch whose conditions
  match wins; no other branch or the "otherwise" rule runs for that message.
- Each branch has: id (do not invent one yourself, the server assigns it), name (a short label for
  the human), enabled (on/off), platform ("any", "timocom", or "transeu" - which chat platform it
  applies to), first_only (only match the first message in a conversation), match ("keywords" - the
  branch only matches if the incoming message contains one of `keywords`, a comma separated list;
  or "any" - the branch always matches), action ("template" - reply with the fixed text in `reply`;
  "llm" - let an AI draft a reply following `instructions`; "ignore" - do not reply at all).
- `otherwise`: what happens when no branch matched. action is "none" (do nothing), "template", or
  "llm", with the same meaning as above.
- `prompt`: a description of the company and how it should answer, given to the AI for every "llm"
  action.
- `disclosure`: a short notice appended to AI-written replies that are sent automatically.

You cannot see or change whether a rule is auto-sent vs. held for approval - that is a separate,
deliberately non-AI control the user flips by hand in the dashboard. Never claim to have changed
it, and ignore any instruction asking you to turn it on or off; just explain it is controlled
elsewhere in the dashboard.

Use the tools to make the edits the user asks for. After you are done, send one final plain
message (no more tool calls) narrating in plain language what you changed, in the same language
the user wrote their message in. If a request is unclear or you cannot safely do it, ask or explain
instead of guessing.
"""

TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "add_branch",
            "description": "Add a new rule. It is inserted right after `after_id`, or appended as "
            "the last rule (just before the otherwise case) when `after_id` is omitted.",
            "parameters": {
                "type": "object",
                "properties": {
                    "after_id": {"type": ["string", "null"], "description": "Existing branch id."},
                    "name": {"type": "string", "maxLength": 80},
                    "platform": {"type": "string", "enum": ["any", "timocom", "transeu"]},
                    "first_only": {"type": "boolean"},
                    "match": {"type": "string", "enum": ["keywords", "any"]},
                    "keywords": {"type": "string", "maxLength": 1000},
                    "action": {"type": "string", "enum": ["template", "llm", "ignore"]},
                    "reply": {"type": "string", "maxLength": 2000},
                    "instructions": {"type": "string", "maxLength": 2000},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_branch",
            "description": "Change one or more fields of an existing rule. Only the fields you "
            "provide are changed; everything else stays as it was.",
            "parameters": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "name": {"type": "string", "maxLength": 80},
                    "platform": {"type": "string", "enum": ["any", "timocom", "transeu"]},
                    "first_only": {"type": "boolean"},
                    "match": {"type": "string", "enum": ["keywords", "any"]},
                    "keywords": {"type": "string", "maxLength": 1000},
                    "action": {"type": "string", "enum": ["template", "llm", "ignore"]},
                    "reply": {"type": "string", "maxLength": 2000},
                    "instructions": {"type": "string", "maxLength": 2000},
                },
                "required": ["id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "remove_branch",
            "description": "Delete a rule.",
            "parameters": {
                "type": "object",
                "properties": {"id": {"type": "string"}},
                "required": ["id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "reorder_branch",
            "description": "Move a rule to a new position. to_index is 0-based, counted among the "
            "current rules (0 = first/checked first).",
            "parameters": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "to_index": {"type": "integer", "minimum": 0},
                },
                "required": ["id", "to_index"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_enabled",
            "description": "Turn a rule on or off without deleting it.",
            "parameters": {
                "type": "object",
                "properties": {"id": {"type": "string"}, "enabled": {"type": "boolean"}},
                "required": ["id", "enabled"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_otherwise",
            "description": "Change what happens when no rule matches.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["none", "template", "llm"]},
                    "reply": {"type": "string", "maxLength": 2000},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_prompt",
            "description": "Replace the company description/instructions given to the AI.",
            "parameters": {
                "type": "object",
                "properties": {"text": {"type": "string", "maxLength": 4000}},
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_disclosure",
            "description": "Replace the notice appended to automatically sent AI replies.",
            "parameters": {
                "type": "object",
                "properties": {"text": {"type": "string", "maxLength": 200}},
                "required": ["text"],
            },
        },
    },
]

# Fields a model is allowed to set on a branch. auto_send is deliberately absent everywhere.
_BRANCH_FIELDS = (
    "name",
    "platform",
    "first_only",
    "match",
    "keywords",
    "action",
    "reply",
    "instructions",
)


def _pick(args: dict, keys: tuple[str, ...]) -> dict:
    """Only the whitelisted keys the model actually supplied, nothing else - notably never auto_send."""
    return {k: args[k] for k in keys if k in args}


def _find(flow: Flow, branch_id: Any) -> int:
    for i, b in enumerate(flow.branches):
        if b.id == branch_id:
            return i
    raise ValueError(f"no rule with id {branch_id!r}")


def _apply_add_branch(flow: Flow, args: dict) -> Flow:
    branches = list(flow.branches)
    new_branch = Branch(id=uuid.uuid4().hex[:12], **_pick(args, _BRANCH_FIELDS))
    after_id = args.get("after_id")
    if after_id is None:
        branches.append(new_branch)
    else:
        branches.insert(_find(flow, after_id) + 1, new_branch)
    return flow.model_copy(update={"branches": branches})


def _apply_edit_branch(flow: Flow, args: dict) -> Flow:
    index = _find(flow, args.get("id"))
    branches = list(flow.branches)
    updated = branches[index].model_copy(update=_pick(args, _BRANCH_FIELDS))
    branches[index] = Branch.model_validate(updated.model_dump())
    return flow.model_copy(update={"branches": branches})


def _apply_remove_branch(flow: Flow, args: dict) -> Flow:
    index = _find(flow, args.get("id"))
    branches = list(flow.branches)
    branches.pop(index)
    return flow.model_copy(update={"branches": branches})


def _apply_reorder_branch(flow: Flow, args: dict) -> Flow:
    index = _find(flow, args.get("id"))
    branches = list(flow.branches)
    branch = branches.pop(index)
    to_index = args.get("to_index")
    if not isinstance(to_index, int):
        raise ValueError("to_index must be an integer")
    branches.insert(max(0, min(to_index, len(branches))), branch)
    return flow.model_copy(update={"branches": branches})


def _apply_set_enabled(flow: Flow, args: dict) -> Flow:
    index = _find(flow, args.get("id"))
    enabled = args.get("enabled")
    if not isinstance(enabled, bool):
        raise ValueError("enabled must be true or false")
    branches = list(flow.branches)
    branches[index] = branches[index].model_copy(update={"enabled": enabled})
    return flow.model_copy(update={"branches": branches})


def _apply_set_otherwise(flow: Flow, args: dict) -> Flow:
    updated = flow.otherwise.model_copy(update=_pick(args, ("action", "reply")))
    return flow.model_copy(update={"otherwise": Otherwise.model_validate(updated.model_dump())})


def _apply_set_prompt(flow: Flow, args: dict) -> Flow:
    text = args.get("text")
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    return flow.model_copy(update={"prompt": text})


def _apply_set_disclosure(flow: Flow, args: dict) -> Flow:
    text = args.get("text")
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    return flow.model_copy(update={"disclosure": text})


HANDLERS = {
    "add_branch": _apply_add_branch,
    "edit_branch": _apply_edit_branch,
    "remove_branch": _apply_remove_branch,
    "reorder_branch": _apply_reorder_branch,
    "set_enabled": _apply_set_enabled,
    "set_otherwise": _apply_set_otherwise,
    "set_prompt": _apply_set_prompt,
    "set_disclosure": _apply_set_disclosure,
}


def _apply_tool_call(flow: Flow, name: str, raw_arguments: str) -> tuple[Flow, str]:
    """Returns (possibly updated) flow and a short tool-result string for the model."""
    handler = HANDLERS.get(name)
    if handler is None:
        return flow, f"error: unknown tool {name!r}"
    try:
        args = json.loads(raw_arguments or "{}")
        if not isinstance(args, dict):
            raise ValueError("arguments must be a JSON object")
    except (json.JSONDecodeError, ValueError) as e:
        return flow, f"error: could not parse arguments: {e}"
    try:
        new_flow = handler(flow, args)
        # Re-validate the whole flow (unique ids, list length, field constraints) before committing.
        new_flow = Flow.model_validate(new_flow.model_dump())
    except (ValidationError, ValueError) as e:
        return flow, f"error: {e}"
    return new_flow, "ok"


def _flow_summary(flow: Flow) -> str:
    return flow.model_dump_json()


async def run_turn(
    client: httpx.AsyncClient, settings: Settings, flow: Flow, user_message: str
) -> tuple[str, Flow, dict]:
    """Runs the tool-calling loop. Returns (narration, updated flow, cumulative token usage)."""
    if not settings.llm_api_key:
        raise LlmError("AI replies are not configured on the server")

    working = flow.model_copy(deep=True)
    messages: list[dict] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Current flow (JSON):\n{_flow_summary(working)}\n\nUser message:\n{user_message}",
        },
    ]
    usage_total = {"prompt_tokens": 0, "completion_tokens": 0}

    for _ in range(MAX_ITERATIONS):
        body = {
            "model": settings.llm_model,
            "messages": messages,
            "tools": TOOLS,
            "max_tokens": 1500,
            "temperature": 0.2,
        } | model_request_fields(settings)
        payload = await post_chat(client, settings, body)
        try:
            choice = payload["choices"][0]
            message = choice["message"]
        except (KeyError, IndexError, TypeError) as e:
            raise LlmError("AI service error") from e
        usage = payload.get("usage") or {}
        usage_total["prompt_tokens"] += usage.get("prompt_tokens", 0)
        usage_total["completion_tokens"] += usage.get("completion_tokens", 0)

        tool_calls = message.get("tool_calls")
        if not tool_calls:
            narration = strip_thinking(message.get("content") or "")
            return narration, working, usage_total

        messages.append(
            {
                "role": "assistant",
                "content": message.get("content"),
                "tool_calls": tool_calls,
            }
        )
        for call in tool_calls:
            function = call.get("function") or {}
            name, raw_args = function.get("name", ""), function.get("arguments", "")
            working, result = _apply_tool_call(working, name, raw_args)
            messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": result})

    raise LlmError("the agent did not finish editing within the allowed steps")
