"""Act as the Java proxy against a running AI service, using only free endpoints (no chat, no LLM).

    python scripts/simulate_platform.py --base-url http://localhost:8000 --callback-port 18080

To check callbacks, start the worker with SPRING_BOOT_CALLBACK_URL=http://localhost:18080/internal/ai/callback.
Signs JWTs with INTERNAL_JWT_SECRET from the local settings and never prints them.
"""

import argparse
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.auth import create_internal_token  # noqa: E402
from app.config import get_settings  # noqa: E402

EVENTS: list[dict] = []


class CallbackHandler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        EVENTS.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        return


def client(base: str, sub: str, *roles: str) -> httpx.Client:
    token = create_internal_token(get_settings(), user_id=sub, roles=list(roles))
    return httpx.Client(base_url=base, headers={"Authorization": f"Bearer {token}"}, timeout=15)


def expect(label: str, response: httpx.Response, status: int, failures: list[str]) -> httpx.Response:
    ok = response.status_code == status
    print(f"{'OK ' if ok else 'FAIL'} {label}: {response.status_code} (expected {status})")
    if not ok:
        failures.append(label)
    return response


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--callback-port", type=int, default=0, help="0 disables the fake callback server")
    parser.add_argument("--accountant", default="3")
    parser.add_argument("--reviewer", default="5")
    parser.add_argument("--owner", default="1")
    parser.add_argument("--wait", type=float, default=30.0, help="seconds to wait for the job to finish")
    args = parser.parse_args()
    if args.callback_port:
        server = HTTPServer(("127.0.0.1", args.callback_port), CallbackHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
    failures: list[str] = []
    base = args.base_url
    with httpx.Client(base_url=base, timeout=15) as anonymous:
        expect("no token -> 401", anonymous.get("/ai/chat/sessions"), 401, failures)
    with client(base, args.accountant, "ACCOUNTANT") as ketoan:
        expect("accountant sessions", ketoan.get("/ai/chat/sessions"), 200, failures)
        expect("accountant review-queue -> 403", ketoan.get("/ai/chat/review-queue"), 403, failures)
        expect("accountant usage -> 403", ketoan.get("/ai/admin/usage"), 403, failures)
        expect("accountant chat without key -> 422",
               ketoan.post("/ai/chat", json={"session_id": "sim", "question": "?"}), 422, failures)
        job = expect("accountant tax scan", ketoan.post("/ai/tax/scan", json={"scope": "full"}), 200, failures)
        job_id = job.json().get("job_id") if job.status_code == 200 else None
        deadline = time.monotonic() + args.wait
        status = None
        while job_id and time.monotonic() < deadline:
            status = ketoan.get(f"/ai/jobs/{job_id}").json().get("status")
            if status in {"done", "partial_failed", "failed"}:
                break
            time.sleep(1)
        print(f"job {job_id}: {status} (tax_scan has no handler yet, so 'failed' is expected)")
        listed = ketoan.get("/ai/jobs").json().get("items", [])
        if job_id and job_id not in [j["job_id"] for j in listed]:
            failures.append("job missing from GET /ai/jobs")
    with client(base, args.reviewer, "TAX_REVIEWER") as reviewer:
        expect("reviewer review-queue", reviewer.get("/ai/chat/review-queue"), 200, failures)
        if job_id:
            expect("reviewer cannot see accountant job -> 404", reviewer.get(f"/ai/jobs/{job_id}"), 404, failures)
    with client(base, args.owner, "OWNER") as owner:
        expect("owner usage", owner.get("/ai/admin/usage"), 200, failures)
    if args.callback_port:
        time.sleep(2)
        hit = [e for e in EVENTS if e.get("job_id") == job_id]
        print(f"callback events for job: {len(hit)}")
        if job_id and not hit:
            failures.append("no callback received (is the worker pointed at the fake server?)")
        elif hit and not hit[0].get("event_id"):
            failures.append("callback without event_id")
    print("FAILURES:", failures or "none")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
