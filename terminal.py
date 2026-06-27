"""ORISON Backdoor Terminal starter client."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import requests


SESSION_FILE = Path(__file__).with_name(".orison_session.json")
REQUEST_TIMEOUT_SECONDS = 15


class TerminalError(RuntimeError):
    """Player-readable terminal failure."""


def normalize_base_url(base_url: str) -> str:
    value = (base_url or "").strip()
    if not value:
        raise TerminalError("No base URL provided. Use --base-url or ORISON_BASE_URL.")
    return value.rstrip("/")


def print_error(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)


def format_json(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=False)


def load_session() -> dict[str, Any]:
    try:
        with SESSION_FILE.open("r", encoding="utf-8") as handle:
            session = json.load(handle)
    except FileNotFoundError as exc:
        raise TerminalError("No local session found. Run login first.") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise TerminalError("Local session could not be read. Run login again.") from exc

    if not isinstance(session, dict):
        raise TerminalError("Local session is invalid. Run login again.")
    return session


def save_session(session: dict[str, Any]) -> None:
    SESSION_FILE.write_text(format_json(session) + "\n", encoding="utf-8")


def clear_session() -> bool:
    try:
        SESSION_FILE.unlink()
        return True
    except FileNotFoundError:
        return False


def team_headers() -> dict[str, str]:
    team = os.environ.get("DEAD_ORBIT_TEAM", "").strip()
    password = os.environ.get("DEAD_ORBIT_TEAM_PASSWORD", "").strip()
    if not team or not password:
        raise TerminalError(
            "Team signal is not configured. Set DEAD_ORBIT_TEAM and DEAD_ORBIT_TEAM_PASSWORD before contacting Lazarus Gate."
        )
    return {
        "X-Dead-Orbit-Team": team,
        "X-Dead-Orbit-Team-Password": password,
    }


def _response_error(response: requests.Response) -> TerminalError:
    try:
        payload = response.json()
    except ValueError:
        payload = {}

    message = payload.get("message") or payload.get("error") or "Request was rejected."
    return TerminalError(str(message))


def api_request(
    method: str,
    path: str,
    *,
    session: dict[str, Any] | None = None,
    base_url: str | None = None,
    json_body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    resolved_base_url = normalize_base_url(base_url or (session or {}).get("base_url", ""))
    url = urljoin(f"{resolved_base_url}/", path.lstrip("/"))
    headers: dict[str, str] = team_headers()

    if session is not None:
        token = session.get("sessionToken")
        if not token:
            raise TerminalError("Local session is missing a token. Run login again.")
        headers["Authorization"] = f"Bearer {token}"

    try:
        response = requests.request(
            method,
            url,
            json=json_body,
            headers=headers,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise TerminalError("Could not reach Lazarus Gate. Check the base URL and try again.") from exc

    if response.status_code >= 400:
        raise _response_error(response)

    try:
        payload = response.json()
    except ValueError as exc:
        raise TerminalError("Lazarus Gate returned an unreadable response.") from exc

    if not isinstance(payload, dict):
        raise TerminalError("Lazarus Gate returned an unexpected response.")
    if payload.get("ok") is False:
        raise TerminalError(str(payload.get("message") or payload.get("error") or "Request failed."))
    return payload


def cmd_login(args: argparse.Namespace) -> int:
    base_url = args.base_url or os.environ.get("ORISON_BASE_URL", "")
    password = args.password if args.password is not None else getpass.getpass("password: ")
    payload = api_request(
        "POST",
        "/api/login",
        base_url=base_url,
        json_body={"username": args.username, "password": password},
    )

    required = {"sessionToken", "role", "message"}
    if not required.issubset(payload):
        raise TerminalError("Lazarus Gate returned an incomplete login response.")

    save_session(
        {
            "base_url": normalize_base_url(base_url),
            "sessionToken": payload["sessionToken"],
            "role": payload["role"],
            "team": os.environ.get("DEAD_ORBIT_TEAM", "").strip(),
            "loginTimestamp": datetime.now(timezone.utc).isoformat(),
        }
    )

    print(f"role: {payload['role']}")
    print(payload["message"])
    print(f"session cached: {SESSION_FILE.name}")
    return 0


def cmd_logs(args: argparse.Namespace) -> int:
    session = load_session()
    payload = api_request("GET", "/api/logs", session=session)
    if "logName" not in payload or "content" not in payload:
        raise TerminalError("Lazarus Gate returned an incomplete log response.")

    print(f"== {payload['logName']} ==")
    print(payload["content"])
    return 0


def cmd_contract(args: argparse.Namespace) -> int:
    session = load_session()
    payload = api_request("GET", "/api/contract", session=session)
    contract = payload.get("contract")
    if not contract:
        raise TerminalError("Lazarus Gate returned an incomplete contract response.")
    print(format_json(contract))
    return 0


def cmd_logout(args: argparse.Namespace) -> int:
    removed = clear_session()
    if removed:
        print("local session cleared")
    else:
        print("no active local session found")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ORISON Backdoor Terminal")
    subparsers = parser.add_subparsers(dest="command", required=True)

    login_parser = subparsers.add_parser("login", help="authenticate and cache a session")
    login_parser.add_argument("--base-url", help="Lazarus Gate base URL")
    login_parser.add_argument("--username", required=True, help="identity token")
    login_parser.add_argument("--password", help=argparse.SUPPRESS)
    login_parser.set_defaults(func=cmd_login)

    logs_parser = subparsers.add_parser("logs", help="retrieve the backdoor log")
    logs_parser.set_defaults(func=cmd_logs)

    contract_parser = subparsers.add_parser("contract", help="retrieve the current contract")
    contract_parser.set_defaults(func=cmd_contract)

    logout_parser = subparsers.add_parser("logout", help="clear the cached session")
    logout_parser.set_defaults(func=cmd_logout)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except TerminalError as exc:
        print_error(str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
