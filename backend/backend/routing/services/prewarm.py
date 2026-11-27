"""Prime llama-server's prompt cache with the static prefix so first turns skip prefill.

Runs for the backend's lifetime: whenever llama-server becomes healthy (startup
or after a restart) it sends the core tools + byte-stable system prefix once.
"""

import asyncio
import contextlib
import logging
import time
from collections.abc import Callable
from typing import Any, Protocol

logger = logging.getLogger(__name__)
POLL_S = 5.0

Request = tuple[list[dict[str, Any]], list[dict[str, Any]]]


class Warmable(Protocol):
    async def health(self) -> bool: ...

    async def prewarm(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> bool: ...


class Prewarmer:
    def __init__(self, llm: Warmable, request: Callable[[], Request]) -> None:
        self._llm = llm
        self._request = request
        self._task: asyncio.Task[None] | None = None

    async def warm_once(self) -> bool:
        started = time.monotonic()
        ok = await self._llm.prewarm(*self._request())
        took = time.monotonic() - started
        if ok:
            logger.info("prompt prefix prewarmed in %.1fs", took)
        return ok

    async def _loop(self) -> None:
        warm = False
        while True:
            healthy = await self._llm.health()
            if healthy and not warm:
                warm = await self.warm_once()
            elif not healthy:
                warm = False  # llama restarted or is loading: warm again when back
            await asyncio.sleep(POLL_S)

    def start(self) -> None:
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
