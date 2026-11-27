from types import SimpleNamespace

import pytest
from backend.cognition.services.tools.telegram_tool import (
    TelegramUnavailableError,
    _resolve_peer,
)


class FakeClient:
    def __init__(self, names: list[str]) -> None:
        self.dialogs = [
            SimpleNamespace(name=n, entity=SimpleNamespace(id=i))
            for i, n in enumerate(names)
        ]

    async def get_me(self, input_peer: bool = False) -> str:
        return "SELF"

    async def get_entity(self, x: object) -> object:
        if isinstance(x, str) and x == "@known":
            return "KNOWN"
        if isinstance(x, int):
            return x
        raise ValueError(x)

    async def iter_dialogs(self, limit: int = 0):
        for d in self.dialogs:
            yield d


@pytest.mark.asyncio
@pytest.mark.parametrize("peer", ["me", "Saved Messages", "saved", " SELF "])
async def test_saved_messages_aliases(peer: str) -> None:
    assert await _resolve_peer(FakeClient([]), peer) == "SELF"


@pytest.mark.asyncio
async def test_chat_name_and_ambiguity() -> None:
    c = FakeClient(["an archive of me", "Dad", "Dad work"])
    assert (await _resolve_peer(c, "An Archive of me")).id == 0
    assert (await _resolve_peer(c, "dad")).id == 1  # exact beats partial
    with pytest.raises(TelegramUnavailableError, match="several"):
        await _resolve_peer(FakeClient(["Dad home", "Dad work"]), "dad")


@pytest.mark.asyncio
async def test_ids_usernames_and_unknown() -> None:
    c = FakeClient([])
    assert await _resolve_peer(c, "-100123") == -100123
    assert await _resolve_peer(c, "known") == "KNOWN"
    with pytest.raises(TelegramUnavailableError, match="'me' for Saved"):
        await _resolve_peer(c, "nobody here")
