"""Zero-dependency HTTP server & REST API for the AgentNet Live Dashboard.

Run:  python server.py
Open: http://localhost:8000
"""

from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict
from urllib.parse import parse_qs, urlparse

from agentnet.agents import bootstrap_core_network, run_teamwork_pipeline
from agentnet.models import AgentStatus
from attacks.bad_work import run_bad_work_attack
from attacks.fake_reviews import run_fake_reviews_attack
from attacks.impersonation import run_impersonation_attack


WEB_INDEX = Path(__file__).resolve().parent / "web" / "index.html"
STATE_LOCK = threading.Lock()
NET, CREDS = bootstrap_core_network()
LAST_ACTION_RESULT: Dict[str, Any] = {}


def reset_state() -> None:
    global NET, CREDS, LAST_ACTION_RESULT
    NET, CREDS = bootstrap_core_network()
    LAST_ACTION_RESULT = {}


class AgentNetHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return  # Keep console clean

    def _send_json(self, code: int, payload: Dict[str, Any]) -> None:
        raw = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            if not WEB_INDEX.exists():
                self.send_error(404, "Dashboard UI not found")
                return
            html = WEB_INDEX.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if parsed.path == "/api/state":
            with STATE_LOCK:
                snap = NET.snapshot()
                snap["last_result"] = LAST_ACTION_RESULT
            self._send_json(200, snap)
            return

        if parsed.path == "/api/health":
            self._send_json(200, {"ok": True, "service": "AgentNet"})
            return

        if parsed.path == "/api/discover":
            qs = parse_qs(parsed.query)
            cap = (qs.get("capability") or ["brief_drafting"])[0]
            perm = (qs.get("permission") or [None])[0]
            with STATE_LOCK:
                matches = NET.registry.discover(required_capability=cap, required_permission=perm)
            self._send_json(200, {"capability": cap, "permission": perm, "matches": matches})
            return

        self.send_error(404, "Not found")

    def do_POST(self) -> None:  # noqa: N802
        global LAST_ACTION_RESULT
        parsed = urlparse(self.path)
        body = self._read_json_body()

        with STATE_LOCK:
            if parsed.path == "/api/teamwork":
                topic = str(body.get("topic", "ev_adoption"))
                if topic not in ("ev_adoption", "ai_energy", "all"):
                    topic = "ev_adoption"
                result = run_teamwork_pipeline(NET, CREDS, topic=topic)
                LAST_ACTION_RESULT = {"type": "teamwork", "data": result}
                snap = NET.snapshot()
                snap["last_result"] = LAST_ACTION_RESULT
                self._send_json(200, snap)
                return

            if parsed.path == "/api/attack/impersonation":
                result = run_impersonation_attack(NET, CREDS)
                LAST_ACTION_RESULT = {"type": "attack", "data": result}
                snap = NET.snapshot()
                snap["last_result"] = LAST_ACTION_RESULT
                self._send_json(200, snap)
                return

            if parsed.path == "/api/attack/fake-reviews":
                result = run_fake_reviews_attack(NET, CREDS)
                LAST_ACTION_RESULT = {"type": "attack", "data": result}
                snap = NET.snapshot()
                snap["last_result"] = LAST_ACTION_RESULT
                self._send_json(200, snap)
                return

            if parsed.path == "/api/attack/bad-work":
                result = run_bad_work_attack(NET, CREDS)
                LAST_ACTION_RESULT = {"type": "attack", "data": result}
                snap = NET.snapshot()
                snap["last_result"] = LAST_ACTION_RESULT
                self._send_json(200, snap)
                return

            if parsed.path == "/api/control/kill-switch":
                halt = bool(body.get("halt", True))
                reason = str(body.get("reason", "Triggered from human operator dashboard"))
                if halt:
                    NET.emergency_stop_all(reason)
                else:
                    NET.resume_all(reason)
                snap = NET.snapshot()
                snap["last_result"] = LAST_ACTION_RESULT
                self._send_json(200, snap)
                return

            if parsed.path == "/api/control/agent-status":
                agent_id = str(body.get("agent_id", ""))
                status_str = str(body.get("status", "active"))
                reason = str(body.get("reason", "Updated by human operator"))
                try:
                    new_status = AgentStatus(status_str)
                except ValueError:
                    self._send_json(400, {"error": f"Invalid status '{status_str}'"})
                    return
                ok = NET.set_agent_status(agent_id, new_status, reason)
                if not ok:
                    self._send_json(404, {"error": f"Agent '{agent_id}' not found"})
                    return
                snap = NET.snapshot()
                snap["last_result"] = LAST_ACTION_RESULT
                self._send_json(200, snap)
                return

            if parsed.path == "/api/reset":
                reset_state()
                snap = NET.snapshot()
                snap["last_result"] = LAST_ACTION_RESULT
                self._send_json(200, snap)
                return

        self.send_error(404, "Endpoint not found")


def main() -> None:
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), AgentNetHandler)
    print(f"AgentNet Dashboard running at http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down AgentNet server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
