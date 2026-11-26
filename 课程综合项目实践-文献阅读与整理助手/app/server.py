"""HTTP API and static file server built on the Python standard library."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import config, llm
from .agent import executor, tracer
from .rag import pipeline, retriever
from .tools import metadata

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}
MAX_BODY_BYTES = 1024 * 1024


class Handler(BaseHTTPRequestHandler):
    server_version = "LitAssistant/1.0"

    def log_message(self, format_string, *args):
        pass

    def _send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _serve_static(self, path):
        relative = "index.html" if path in ("", "/") else path.lstrip("/")
        root = config.STATIC_DIR.resolve()
        target = (config.STATIC_DIR / relative).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            self._send_json({"error": "not found"}, 404)
            return
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", CONTENT_TYPES.get(target.suffix.lower(), "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        if length > MAX_BODY_BYTES:
            raise ValueError("请求体过大")
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw or "{}")

    def do_GET(self):
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/api/"):
            self._serve_static(parsed.path)
            return

        query = parse_qs(parsed.query)
        try:
            if parsed.path == "/api/health":
                self._send_json({
                    "ok": True,
                    "papers": len(pipeline.get_papers()),
                    "index": pipeline.index_stats(),
                    "llm_enabled": llm.is_enabled(),
                })
            elif parsed.path == "/api/papers":
                self._send_json({"papers": pipeline.get_papers()})
            elif parsed.path == "/api/metadata":
                paper_id = (query.get("id") or [""])[0]
                if paper_id:
                    record = metadata.lookup_one(paper_id)
                    self._send_json({"paper": record}, 200 if record else 404)
                else:
                    self._send_json({"papers": metadata.lookup()})
            elif parsed.path == "/api/traces":
                self._send_json({"traces": tracer.list_traces(20)})
            elif parsed.path == "/api/trace":
                trace_id = (query.get("id") or [""])[0]
                trace = tracer.load_trace(trace_id)
                if trace:
                    self._send_json({"trace": trace})
                else:
                    self._send_json({"error": "trace not found"}, 404)
            elif parsed.path == "/api/search":
                question = (query.get("q") or [""])[0]
                results = retriever.search(pipeline.get_index(), question)
                self._send_json({
                    "query": question,
                    "results": [
                        {**item, "text": item["text"][:500]}
                        for item in results
                    ],
                })
            else:
                self._send_json({"error": "not found"}, 404)
        except Exception as error:  # noqa: BLE001 - API must return JSON on failure
            self._send_json({"error": str(error)}, 500)

    def do_POST(self):
        parsed = urlparse(self.path)
        try:
            body = self._read_json()
        except (ValueError, json.JSONDecodeError) as error:
            self._send_json({"error": f"请求解析失败：{error}"}, 400)
            return

        try:
            if parsed.path == "/api/ask":
                question = str(body.get("question", "")).strip()
                if not question:
                    self._send_json({"error": "question 不能为空"}, 400)
                    return
                paper_ids = body.get("paper_ids") or []
                self._send_json(executor.handle(question, paper_ids))
            elif parsed.path == "/api/skim":
                paper_id = str(body.get("paper_id", "")).strip()
                self._send_json(executor.handle("生成速读卡", [paper_id] if paper_id else [], action="skim"))
            elif parsed.path == "/api/compare":
                paper_ids = body.get("paper_ids") or []
                self._send_json(executor.handle("对比选中的论文", paper_ids, action="compare"))
            else:
                self._send_json({"error": "not found"}, 404)
        except Exception as error:  # noqa: BLE001
            self._send_json({"error": str(error)}, 500)


def create_server(host=None, port=None):
    """Build the index and return a configured HTTP server."""
    pipeline.ensure_index()
    return ThreadingHTTPServer((host or config.HOST, port or config.PORT), Handler)