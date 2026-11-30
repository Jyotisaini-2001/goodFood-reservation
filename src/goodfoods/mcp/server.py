"""
MCP-style tool server (simplified).

Mirrors Model Context Protocol ideas:
- tools/list  → discover schemas
- tools/call  → invoke by name with JSON args

No LangChain — plain Python registry used by the agent loop.
"""

from __future__ import annotations

import json
import traceback
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[..., Any]
    annotations: dict[str, Any] = field(default_factory=dict)

    def openai_schema(self) -> dict[str, Any]:
        """OpenAI / Groq compatible function-calling schema."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.input_schema,
            },
        }

    def mcp_descriptor(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
            "annotations": self.annotations,
        }


class MCPToolServer:
    """In-process MCP-like tool host."""

    def __init__(self, name: str = "goodfoods-reservation") -> None:
        self.name = name
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def tool(
        self,
        name: str,
        description: str,
        input_schema: dict[str, Any],
        **annotations: Any,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            self.register(
                ToolSpec(
                    name=name,
                    description=description,
                    input_schema=input_schema,
                    handler=fn,
                    annotations=annotations,
                )
            )
            return fn

        return decorator

    def list_tools(self) -> list[dict[str, Any]]:
        """MCP tools/list equivalent."""
        return [t.mcp_descriptor() for t in self._tools.values()]

    def openai_tools(self) -> list[dict[str, Any]]:
        return [t.openai_schema() for t in self._tools.values()]

    def call_tool(self, name: str, arguments: dict[str, Any] | str | None = None) -> dict[str, Any]:
        """MCP tools/call equivalent."""
        if name not in self._tools:
            return {
                "isError": True,
                "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
            }

        if arguments is None:
            args: dict[str, Any] = {}
        elif isinstance(arguments, str):
            args = json.loads(arguments) if arguments.strip() else {}
        else:
            args = arguments

        try:
            result = self._tools[name].handler(**args)
            if not isinstance(result, str):
                text = json.dumps(result, ensure_ascii=False, default=str)
            else:
                text = result
            return {
                "isError": False,
                "content": [{"type": "text", "text": text}],
                "structuredContent": result if not isinstance(result, str) else {"result": result},
            }
        except TypeError as e:
            return {
                "isError": True,
                "content": [{"type": "text", "text": f"Invalid arguments for {name}: {e}"}],
            }
        except Exception as e:
            return {
                "isError": True,
                "content": [
                    {
                        "type": "text",
                        "text": f"Tool {name} failed: {e}\n{traceback.format_exc(limit=2)}",
                    }
                ],
            }

    def handle_jsonrpc(self, request: dict[str, Any]) -> dict[str, Any]:
        """Optional JSON-RPC 2.0 shim for MCP-compatible clients."""
        req_id = request.get("id")
        method = request.get("method")
        params = request.get("params") or {}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": self.list_tools()}}
        if method == "tools/call":
            result = self.call_tool(params.get("name", ""), params.get("arguments"))
            return {"jsonrpc": "2.0", "id": req_id, "result": result}
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }
