"""WebFetch: fetch a public URL through the SSRF guard and return markdown."""

import asyncio
import re
import time
from typing import Any
from urllib.parse import urlsplit

from dot_contracts.tools import ToolDefinition, ToolResult

from backend.cognition.services.tools.registry import Tool, ToolContext
from backend.cognition.services.tools.web.browser_client import BrowserClient
from backend.cognition.services.tools.web.errors import one_line, web_error
from backend.cognition.services.tools.web.fetch_http import FETCH_FAILED, SafeFetcher
from backend.cognition.services.tools.web.page_text import TtlCache, to_text
from backend.core.exceptions import DomainException
from backend.core.text import strip_control_tags

# Page text cap plus header lines. Each char fetched becomes prompt-cache prefill
# next turn (~215 tok/s on the RX 580), so keep it tight: the summarizer keeps the
# head and tail, and the model re-fetches or searches if it needs more.
OUTPUT_CHARS = 14_000
BROWSER_CHARS = 20_000
# one hidden worker context for all fallbacks, apart from the visible agent browser
BROWSER_SESSION = "webfetch"
CHALLENGE_WAIT_S = 5.0
_WALL_STATUS = re.compile(
    r"HTTP (401|403|429|503)\b|RemoteProtocolError|stdlib fallback"
)
# bot-check interstitials served with a 200
_CHALLENGE = re.compile(
    r"verify (that )?you('| a)re (not a robot|human)|enable javascript and"
    r"|javascript is disabled|just a moment\.\.\.|checking your browser"
    r"|attention required|access denied|are you a robot|captcha",
    re.IGNORECASE,
)


def _walled(exc: DomainException) -> bool:
    return exc.code == FETCH_FAILED and bool(
        _WALL_STATUS.search(str(exc.ctx.get("detail", "")))
    )


def _challenge(text: str) -> bool:
    # real articles can mention captchas; a wall is short
    return len(text) < 3000 and bool(_CHALLENGE.search(text))  # noqa: PLR2004


async def _via_browser(b: BrowserClient, url: str) -> str | None:
    """Page text from real Chromium, or None when that is blocked too."""
    try:
        await b.post(BROWSER_SESSION, "/nav", {"url": url})
        d = await b.post(BROWSER_SESSION, "/extract", {})
        md = str(d.get("markdown", ""))
        if _challenge(md):  # JS challenges usually clear themselves in a few seconds
            await asyncio.sleep(CHALLENGE_WAIT_S)
            d = await b.post(BROWSER_SESSION, "/extract", {})
            md = str(d.get("markdown", ""))
    except DomainException:
        return None
    if not md.strip() or _challenge(md):
        return None
    title = one_line(str(d.get("title", "")), 200)
    return f"Title: {title}\n{strip_control_tags(md)[:BROWSER_CHARS]}"


BLOCKED_TTL_S = 900.0


class BlockedHosts:
    """Sites that walled off both plain fetches and the browser, remembered for a while
    so the next fetch to them fails at once instead of costing another slow round."""

    def __init__(self, ttl: float = BLOCKED_TTL_S) -> None:
        self._ttl = ttl
        self._until: dict[str, float] = {}

    @staticmethod
    def host(url: str) -> str:
        try:
            return (urlsplit(url).hostname or "").removeprefix("www.")
        except ValueError:
            return ""

    def add(self, url: str) -> None:
        if h := self.host(url):
            self._until[h] = time.monotonic() + self._ttl

    def blocked(self, url: str) -> bool:
        h = self.host(url)
        return bool(h) and self._until.get(h, 0.0) > time.monotonic()


def _wall_error(text: str) -> ToolResult:
    return ToolResult(call_id="", output=text, is_error=True)


async def _read(
    fetcher: SafeFetcher,
    browser: BrowserClient | None,
    walls: BlockedHosts,
    url: str,
) -> str | ToolResult:
    """Page text with its URL header, or the error result for the model."""
    if walls.blocked(url):
        return _wall_error(
            f"WebFetch: {walls.host(url)} blocked automated readers a few minutes "
            "ago. Use a different site."
        )
    body: str | None = None
    moved, failure = "", None
    try:
        page = await fetcher.get(url)
        body = await to_text(page)
        if page.redirected:
            moved = f"\nRedirected to: {one_line(page.url, 500)}"
    except DomainException as exc:
        if not (browser and _walled(exc)):
            return web_error("WebFetch", exc)
        failure = exc
    if browser and (body is None or _challenge(body)):
        via = await _via_browser(browser, url)
        if via is None:
            walls.add(url)
            if failure is None:
                return _wall_error(
                    "WebFetch: the site served a bot check instead of the page, "
                    "a browser too. Use another source."
                )
            out = web_error("WebFetch", failure)
            out.output += "\nThe site blocks automated readers, a browser too. Use another source."
            return out
        body, moved = via, "\n(read with a browser: the site blocks plain fetches)"
    return f"URL: {one_line(url, 500)}{moved}\n---\n{body}"


def make_fetch_tool(
    fetcher: SafeFetcher,
    cache: TtlCache | None = None,
    browser: BrowserClient | None = None,
    blocked: BlockedHosts | None = None,
) -> Tool:
    cache = cache or TtlCache()
    walls = blocked or BlockedHosts()

    async def run(_ctx: ToolContext, a: dict[str, Any]) -> ToolResult:
        url = str(a["url"]).strip()
        text = cache.get(url)
        if text is None:
            got = await _read(fetcher, browser, walls, url)
            if isinstance(got, ToolResult):
                return got
            text = got
            cache.put(url, text)
        prompt = a.get("prompt")
        if isinstance(prompt, str) and prompt.strip():
            text = f"Looking for: {one_line(prompt, 200)}\n{text}"
        return ToolResult(call_id="", output=text, tainted=True)

    definition = ToolDefinition(
        name="WebFetch",
        mutating=False,
        description=(
            "Read a public http(s) page as markdown (first 20000 chars): articles, "
            "docs, search results, raw files, JSON APIs. Default for reading any "
            "page; falls back to a real browser by itself when a site blocks "
            "plain fetches. If it still fails, use another source, do not retry "
            "the same site. 'prompt' says what you look for; read the result "
            "yourself. Cached for 15 minutes."
        ),
        input_schema={
            "type": "object",
            "properties": {"url": {"type": "string"}, "prompt": {"type": "string"}},
            "required": ["url"],
        },
    )
    return Tool(definition, run, max_chars=OUTPUT_CHARS)
