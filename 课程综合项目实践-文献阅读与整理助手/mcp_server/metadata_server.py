"""Minimal MCP stdio server exposing the local paper metadata lookup tool.

Run: python mcp_server/metadata_server.py
Protocol: JSON-RPC 2.0 over stdin/stdout, one JSON object per line.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.tools import metadata  # noqa: E402

SERVER_INFO = {"name": "literature-metadata", "version": "1.0.0"}
PROTOCOL_VERSION = "2024-11-05"

TOOL = {
    "name": "lookup_paper_metadata",
    "description": "查询本地 5 篇论文的标题、作者、年份、发表信息与 arXiv 链接。支持按 arXiv ID 或关键词查询。",
    "inputSchema": {
        "type": "object",
        "properties": {
            "paper_id": {
                "type": "string",
                "description": "arXiv ID，例如 2312.07559",
            },
            "keyword": {
                "type": "string",
                "description": "标题、作者或年份关键词",
            },
        },
        "additionalProperties": False,
    },
}


def _compact(record):
    return {
        "id": record.get("id"),
        "title": record.get("title"),
        "authors": record.get("authors", []),
        "year": record.get("year"),
        "venue": record.get("venue"),
        "category": record.get("category"),
        "url": record.get("url"),
    }


def _send(payload):
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _result(request_id, result):
    _send({"jsonrpc": "2.0", "id": request_id, "result": result})


def _error(request_id, code, message):
    _send({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})


def _handle(request):
    method = request.get("method")
    request_id = request.get("id")

    if method == "initialize":
        _result(request_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        })
        return

    if method == "notifications/initialized":
        return

    if method == "ping":
        _result(request_id, {})
        return

    if method == "tools/list":
        _result(request_id, {"tools": [TOOL]})
        return

    if method == "tools/call":
        params = request.get("params") or {}
        if params.get("name") != TOOL["name"]:
            _error(request_id, -32602, f"unknown tool: {params.get('name')}")
            return
        arguments = params.get("arguments") or {}
        try:
            records = metadata.lookup(
                paper_id=arguments.get("paper_id"),
                keyword=arguments.get("keyword"),
            )
            payload = {
                "query": arguments,
                "matches": [_compact(record) for record in records],
            }
            _result(request_id, {
                "content": [{
                    "type": "text",
                    "text": json.dumps(payload, ensure_ascii=False, indent=2),
                }],
                "isError": False,
            })
        except Exception as error:  # noqa: BLE001 - MCP must return a tool error
            _result(request_id, {
                "content": [{"type": "text", "text": f"查询失败：{error}"}],
                "isError": True,
            })
        return

    _error(request_id, -32601, f"method not found: {method}")


def main():
    print("literature-metadata MCP server ready", file=sys.stderr, flush=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError as error:
            _error(None, -32700, f"parse error: {error}")
            continue
        if "id" not in request or request.get("id") is None:
            if request.get("method") == "notifications/initialized":
                continue
        _handle(request)


if __name__ == "__main__":
    main()