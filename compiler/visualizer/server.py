"""Zero-dependency HTTP server for the SysY2022 Compiler Visualization Studio.

Run:
    python compiler/visualizer/server.py
    python compiler/visualizer/server.py --port 8765 --open
"""
from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlparse
import webbrowser

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler.visualizer.inspector import (
    build_stage45_trace,
    build_theory_diagrams,
    execute_ir_in_wsl,
    inspect_source,
    run_unit_tests,
    trace_token_dfa,
)
from compiler.visualizer.presets import build_catalog_payload

STATIC_DIR = Path(__file__).resolve().parent / "static"


class VisualizerHandler(SimpleHTTPRequestHandler):
    """Serves static SPA assets and live compiler inspection JSON APIs."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def log_message(self, format: str, *args) -> None:
        # Clean concise console log
        sys.stderr.write(f"[visualizer] {self.address_string()} - {format % args}\n")

    def _send_json(self, payload: dict, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        return json.loads(raw)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/catalog":
            self._send_json(build_catalog_payload())
            return
        if parsed.path == "/api/theory":
            self._send_json(build_theory_diagrams())
            return
        if parsed.path == "/api/trace45":
            qs = parse_qs(parsed.query)
            try:
                x_val = int(qs.get("x", ["5"])[0])
            except ValueError:
                x_val = 5
            self._send_json(build_stage45_trace(x_val))
            return
        if parsed.path == "/api/health":
            self._send_json({"ok": True, "service": "sysy2022-visualizer"})
            return
        if parsed.path == "/":
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            body = self._read_json_body()
        except Exception as exc:
            self._send_json({"ok": False, "error": f"Invalid JSON body: {exc}"}, HTTPStatus.BAD_REQUEST)
            return

        if parsed.path == "/api/compile":
            source = str(body.get("source", ""))
            stage = str(body.get("stage", "all"))
            self._send_json(inspect_source(source, target_stage=stage))
            return

        if parsed.path == "/api/execute":
            source = str(body.get("source", ""))
            stdin_text = str(body.get("stdin", ""))
            self._send_json(execute_ir_in_wsl(source, stdin_text=stdin_text))
            return

        if parsed.path == "/api/run-tests":
            self._send_json(run_unit_tests())
            return

        if parsed.path == "/api/dfa-trace":
            self._send_json(
                trace_token_dfa(
                    str(body.get("lexeme", "")),
                    str(body.get("kind", "")),
                    body.get("value"),
                    body.get("base"),
                    str(body.get("error_msg", "")),
                )
            )
            return

        self._send_json({"ok": False, "error": f"Unknown endpoint: {parsed.path}"}, HTTPStatus.NOT_FOUND)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SysY2022 Compiler Visualization Studio Server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")
    parser.add_argument("--open", action="store_true", help="Open browser automatically")
    args = parser.parse_args(argv)

    server = ThreadingHTTPServer((args.host, args.port), VisualizerHandler)
    url = f"http://{args.host}:{args.port}"
    print(f"SysY2022 Compiler Visualization Studio running at {url}")
    print("Press Ctrl+C to stop.")
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down visualizer server.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
