"""Minimal HTTP API used as a demo project inside the Helix control centre."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Dict, List, Optional
from urllib.parse import parse_qs, urlparse


@dataclass
class Account:
    """Represents a customer account exposed by the mock service."""

    id: int
    name: str
    plan: str
    seats: int = 5
    metadata: Dict[str, str] = field(default_factory=dict)


class AccountRegistry:
    """In-memory store backing the HTTP handlers."""

    def __init__(self) -> None:
        self._accounts: Dict[int, Account] = {
            1: Account(id=1, name="Acme Robotics", plan="enterprise", seats=125),
            2: Account(id=2, name="Nova Clinics", plan="professional", seats=40),
            3: Account(id=3, name="Pulse Labs", plan="starter", seats=10),
        }
        self._next_id = max(self._accounts) + 1

    def list_accounts(self) -> List[Account]:
        return list(self._accounts.values())

    def get_account(self, account_id: int) -> Optional[Account]:
        return self._accounts.get(account_id)

    def create_account(self, payload: Dict[str, object]) -> Account:
        account = Account(
            id=self._next_id,
            name=str(payload.get("name", "Untitled")),
            plan=str(payload.get("plan", "starter")),
            seats=int(payload.get("seats", 1)),
            metadata={k: str(v) for k, v in payload.get("metadata", {}).items()},
        )
        self._accounts[self._next_id] = account
        self._next_id += 1
        return account


REGISTRY = AccountRegistry()


class AtlasApiHandler(BaseHTTPRequestHandler):
    server_version = "AtlasAPI/0.1"

    def _write_json(self, data: object, status: HTTPStatus = HTTPStatus.OK) -> None:
        payload = json.dumps(data, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _error(self, message: str, status: HTTPStatus = HTTPStatus.BAD_REQUEST) -> None:
        self._write_json({"error": message}, status=status)

    def do_GET(self) -> None:  # noqa: N802 - name required by BaseHTTPRequestHandler
        parsed = urlparse(self.path)
        if parsed.path != "/accounts":
            self._error("Not Found", status=HTTPStatus.NOT_FOUND)
            return

        query = parse_qs(parsed.query or "")
        if "id" in query:
            try:
                account_id = int(query["id"][0])
            except (KeyError, ValueError):
                self._error("Invalid account id", status=HTTPStatus.BAD_REQUEST)
                return

            account = REGISTRY.get_account(account_id)
            if account is None:
                self._error("Account not found", status=HTTPStatus.NOT_FOUND)
                return

            self._write_json(asdict(account))
        else:
            self._write_json([asdict(account) for account in REGISTRY.list_accounts()])

    def do_POST(self) -> None:  # noqa: N802 - name required by BaseHTTPRequestHandler
        parsed = urlparse(self.path)
        if parsed.path != "/accounts":
            self._error("Not Found", status=HTTPStatus.NOT_FOUND)
            return

        content_length = int(self.headers.get("Content-Length", "0"))
        payload = self.rfile.read(content_length) if content_length else b"{}"
        try:
            data = json.loads(payload)
        except json.JSONDecodeError:
            self._error("Malformed JSON payload")
            return

        account = REGISTRY.create_account(data)
        self._write_json(asdict(account), status=HTTPStatus.CREATED)


def run(host: str = "127.0.0.1", port: int = 8080) -> None:
    """Start the HTTP server until interrupted."""

    server = HTTPServer((host, port), AtlasApiHandler)
    print(f"Atlas API available at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        server.server_close()


if __name__ == "__main__":
    run()