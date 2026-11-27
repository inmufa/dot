import asyncio
from typing import Any

import pytest
from backend.routing.services import prewarm
from backend.routing.services.prewarm import Prewarmer


class FakeLLM:
    def __init__(self, health: list[bool]) -> None:
        self.health_seq = health
        self.warms: list[Any] = []

    async def health(self) -> bool:
        return self.health_seq.pop(0) if self.health_seq else True

    async def prewarm(self, messages: Any, tools: Any) -> bool:
        self.warms.append((messages, tools))
        return True


@pytest.mark.asyncio
async def test_warms_once_per_healthy_period(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(prewarm, "POLL_S", 0)
    llm = FakeLLM([False, True, True, False, True, True])
    p = Prewarmer(llm, lambda: (["m"], ["t"]))
    p.start()
    for _ in range(50):
        await asyncio.sleep(0)
    await p.stop()
    assert llm.warms == [(["m"], ["t"]), (["m"], ["t"])]
