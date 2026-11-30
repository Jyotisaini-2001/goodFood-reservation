"""Agent loop: LLM decides tools (intent) → MCP server executes → repeat."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable

from goodfoods.agent.llm import ChatLLM, LLMError
from goodfoods.agent.prompts import build_system_prompt
from goodfoods.mcp import MCPToolServer
from goodfoods.tools import build_tool_server


@dataclass
class AgentTurn:
    assistant_text: str
    tool_trace: list[dict[str, Any]] = field(default_factory=list)
    messages: list[dict[str, Any]] = field(default_factory=list)


class ReservationAgent:
    def __init__(
        self,
        llm: ChatLLM | None = None,
        server: MCPToolServer | None = None,
        max_tool_rounds: int = 6,
        on_tool: Callable[[str, dict[str, Any], dict[str, Any]], None] | None = None,
    ) -> None:
        self.llm = llm or ChatLLM()
        self.server = server or build_tool_server()
        self.max_tool_rounds = max_tool_rounds
        self.on_tool = on_tool

    def new_messages(self) -> list[dict[str, Any]]:
        return [{"role": "system", "content": build_system_prompt(date.today().isoformat())}]

    def run(self, user_text: str, history: list[dict[str, Any]] | None = None) -> AgentTurn:
        messages = list(history) if history else self.new_messages()
        if not messages or messages[0].get("role") != "system":
            messages = self.new_messages() + messages

        messages.append({"role": "user", "content": user_text})
        tools = self.server.openai_tools()
        trace: list[dict[str, Any]] = []

        for _ in range(self.max_tool_rounds):
            try:
                message = self.llm.chat(messages, tools=tools, tool_choice="auto")
            except LLMError as e:
                return AgentTurn(
                    assistant_text=f"Sorry — I couldn't reach the language model ({e}).",
                    tool_trace=trace,
                    messages=messages,
                )

            tool_calls = message.get("tool_calls") or []
            # Persist assistant message (may include tool_calls)
            assistant_msg: dict[str, Any] = {
                "role": "assistant",
                "content": message.get("content") or "",
            }
            if tool_calls:
                assistant_msg["tool_calls"] = tool_calls
            messages.append(assistant_msg)

            if not tool_calls:
                text = (message.get("content") or "").strip() or "How else can I help with your booking?"
                return AgentTurn(assistant_text=text, tool_trace=trace, messages=messages)

            for call in tool_calls:
                fn = call.get("function") or {}
                name = fn.get("name") or ""
                raw_args = fn.get("arguments") or "{}"
                try:
                    args = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
                except json.JSONDecodeError:
                    args = {}

                result = self.server.call_tool(name, args)
                payload = result.get("structuredContent")
                if payload is None:
                    texts = [c.get("text", "") for c in result.get("content", [])]
                    payload = {"raw": "\n".join(texts), "isError": result.get("isError")}

                step = {
                    "tool": name,
                    "arguments": args,
                    "result": payload,
                    "isError": bool(result.get("isError")),
                }
                trace.append(step)
                if self.on_tool:
                    self.on_tool(name, args, payload)

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id") or name,
                        "content": json.dumps(payload, ensure_ascii=False, default=str),
                    }
                )

        return AgentTurn(
            assistant_text=(
                "I hit my tool-step limit while working on that. "
                "Please rephrase or confirm the restaurant, date, and party size."
            ),
            tool_trace=trace,
            messages=messages,
        )
