"""Telegram: read and send through the user's own accounts (telethon session files).

Deferred (ToolSearch "telegram"); off unless settings.telegram_dir points at a
mounted telethon project (tg.py + .env + session*.session). One client per call,
short-lived: the session files are sqlite-backed and only one process may hold
one at a time, including the user's own host scripts, so calls are kept brief
and a lock failure is reported rather than retried in a loop.
"""

from pathlib import Path
from typing import Any, Literal

from dot_contracts.tools import ToolDefinition, ToolResult
from telethon import TelegramClient
from telethon.errors import AuthKeyError

from backend.cognition.services.tools.registry import Tool, ToolContext

Account = Literal["main", "second"]
_SESSIONS: dict[Account, tuple[str, str, str]] = {
    "main": ("session", "TG_API_ID", "TG_API_HASH"),
    "second": ("session_second", "TG2_API_ID", "TG2_API_HASH"),
}
MAX_LIST = 50
MAX_TEXT = 4000
MAX_PREVIEW = 140


class TelegramUnavailableError(Exception):
    pass


def _env(telegram_dir: Path) -> dict[str, str]:
    path = telegram_dir / ".env"
    if not path.is_file():
        msg = f"No .env at {telegram_dir}"
        raise TelegramUnavailableError(msg)
    out: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


async def _client(telegram_dir: Path, account: Account) -> Any:

    name, idk, hashk = _SESSIONS[account]
    env = _env(telegram_dir)
    if hashk not in env:  # second account may reuse the main app credentials
        idk, hashk = "TG_API_ID", "TG_API_HASH"
    if idk not in env or hashk not in env:
        msg = f"{idk}/{hashk} missing from .env"
        raise TelegramUnavailableError(msg)
    session = telegram_dir / name
    if not session.with_suffix(".session").exists():
        msg = f"No session file for '{account}'; log in on the host first"
        raise TelegramUnavailableError(msg)
    client = TelegramClient(str(session), int(env[idk]), env[hashk])
    try:
        await client.connect()
    except AuthKeyError as exc:
        msg = f"Session for '{account}' is invalid: {exc}"
        raise TelegramUnavailableError(msg) from exc
    except OSError as exc:
        msg = f"Session file for '{account}' is locked by another process right now; try again shortly"
        raise TelegramUnavailableError(msg) from exc
    if not await client.is_user_authorized():
        await client.disconnect()
        msg = f"'{account}' is not logged in; run the host login script first"
        raise TelegramUnavailableError(msg)
    return client


def _accounts(a: dict[str, Any]) -> list[Account]:
    acc = str(a.get("account", "main"))
    if acc == "both":
        return ["main", "second"]
    if acc not in _SESSIONS:
        msg = f"account must be main, second or both (got '{acc}')"
        raise TelegramUnavailableError(msg)
    return [acc]  # type: ignore[list-item]


def _peer_label(d: Any) -> str:
    ent = d.entity
    name = (
        getattr(ent, "title", None)
        or " ".join(
            p
            for p in (getattr(ent, "first_name", None), getattr(ent, "last_name", None))
            if p
        )
        or "(no name)"
    )
    uname = f"@{ent.username}" if getattr(ent, "username", None) else ""
    unread = f", {d.unread_count} unread" if d.unread_count else ""
    return f"- {name} {uname} [id {ent.id}]{unread}"


async def _dialogs(client: Any, limit: int) -> str:
    out = [_peer_label(d) async for d in client.iter_dialogs(limit=limit)]
    return "\n".join(out) if out else "(no chats)"


async def _messages(client: Any, peer: str, limit: int) -> str:
    entity = await client.get_entity(_resolve_peer(peer))
    out = []
    async for m in client.iter_messages(entity, limit=limit):
        who = (
            "me"
            if m.out
            else (
                getattr(m.sender, "username", None)
                or getattr(m.sender, "first_name", None)
                or "them"
            )
        )
        text = (
            m.text or f"[{m.media.__class__.__name__}]" if m.media else m.text or ""
        ).strip()
        out.append(f"[{m.date.strftime('%Y-%m-%d %H:%M')}] {who}: {text}")
    out.reverse()
    return "\n".join(out) if out else "(no messages)"


def _resolve_peer(peer: str) -> str | int:
    p = peer.strip()
    if p.lstrip("-").isdigit():
        return int(p)
    return p if p.startswith("@") else f"@{p}"


async def run_telegram(
    ctx: ToolContext, a: dict[str, Any], telegram_dir: Path
) -> ToolResult:
    action = a.get("action")
    limit = min(int(a.get("limit", 20)), MAX_LIST)
    sections = []
    try:
        accounts = _accounts(a)
        for acc in accounts:
            client = await _client(telegram_dir, acc)
            try:
                if action == "whoami":
                    me = await client.get_me()
                    body = f"@{me.username} ({me.first_name}, id {me.id})"
                elif action == "dialogs":
                    body = await _dialogs(client, limit)
                elif action == "messages":
                    if "peer" not in a:
                        return ToolResult(
                            call_id="", output="messages needs 'peer'", is_error=True
                        )
                    body = await _messages(client, str(a["peer"]), limit)
                else:
                    return ToolResult(
                        call_id="", output=f"unknown action '{action}'", is_error=True
                    )
            finally:
                await client.disconnect()
            sections.append(f"[{acc}]\n{body}" if len(accounts) > 1 else body)
    except TelegramUnavailableError as exc:
        return ToolResult(call_id="", output=f"Telegram: {exc}", is_error=True)
    return ToolResult(call_id="", output="\n\n".join(sections))


async def run_telegram_send(
    ctx: ToolContext, a: dict[str, Any], telegram_dir: Path
) -> ToolResult:
    peer, text = a.get("peer"), a.get("text")
    if not peer or not text:
        return ToolResult(
            call_id="", output="send needs 'peer' and 'text'", is_error=True
        )
    try:
        accounts = _accounts(a)
        if len(accounts) > 1:
            return ToolResult(
                call_id="", output="send needs one account, not 'both'", is_error=True
            )
        client = await _client(telegram_dir, accounts[0])
        try:
            entity = await client.get_entity(_resolve_peer(str(peer)))
            msg = await client.send_message(entity, str(text)[:MAX_TEXT])
        finally:
            await client.disconnect()
    except TelegramUnavailableError as exc:
        return ToolResult(call_id="", output=f"Telegram: {exc}", is_error=True)
    return ToolResult(call_id="", output=f"Sent to {peer} (message id {msg.id}).")


async def describe_send(a: dict[str, Any]) -> str | None:
    peer, text = a.get("peer", "?"), str(a.get("text", ""))
    preview = text if len(text) <= MAX_PREVIEW else text[:MAX_PREVIEW] + "..."
    return f"Send on Telegram ({a.get('account', 'main')}) to {peer}:\n{preview}"


def make_telegram_tools(telegram_dir: Path) -> list[Tool]:
    account_prop = {
        "type": "string",
        "enum": ["main", "second", "both"],
        "description": "which account; default main. 'both' runs whoami/dialogs on each",
    }
    read = Tool(
        ToolDefinition(
            name="Telegram",
            mutating=False,
            deferred=True,
            description=(
                "Read the user's own Telegram: whoami, dialogs (recent chats), or "
                "messages (a chat's history, 'peer' = @username or numeric id). "
                "Two accounts: 'main' (default) and 'second'; 'account':'both' runs "
                "whoami/dialogs on each and labels the results. Use TelegramSend to "
                "send. Read-only by default per the user's own rule: do not send or "
                "delete unless asked."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["whoami", "dialogs", "messages"],
                    },
                    "account": account_prop,
                    "peer": {
                        "type": "string",
                        "description": "for 'messages': @username or chat id",
                    },
                    "limit": {
                        "type": "integer",
                        "description": f"max items, default 20, cap {MAX_LIST}",
                    },
                },
                "required": ["action"],
            },
        ),
        lambda c, a: run_telegram(c, a, telegram_dir),
    )
    send = Tool(
        ToolDefinition(
            name="TelegramSend",
            mutating=True,
            deferred=True,
            description=(
                "Send a Telegram message as the user, from 'main' (default) or "
                "'second'. 'peer' = @username or numeric chat id. Only when the "
                "user actually asked for a message to be sent."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "account": {"type": "string", "enum": ["main", "second"]},
                    "peer": {"type": "string"},
                    "text": {"type": "string"},
                },
                "required": ["peer", "text"],
            },
        ),
        lambda c, a: run_telegram_send(c, a, telegram_dir),
    )
    return [read, send]
