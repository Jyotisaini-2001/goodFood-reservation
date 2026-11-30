"""Minimal MCP-inspired tool protocol: list tools + call tool."""

from .server import MCPToolServer, ToolSpec

__all__ = ["MCPToolServer", "ToolSpec"]
