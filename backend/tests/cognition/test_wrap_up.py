"""A model that keeps calling blocked tools is made to answer instead of looping to max_iterations."""

from backend.cognition.services.engine.react_engine import _WRAP_FALLBACK, _WRAP_UP
from backend.routing.clients.scripted import ScriptedLLM, reply
from helpers import new_session, parse_sse, start_chat
from httpx import AsyncClient


async def test_blocked_tool_spiral_ends_with_an_answer(
    authed: AsyncClient, llm: ScriptedLLM
) -> None:
    # every call reads a missing file with fresh args: 4 failures, then refusals
    llm.scripts = [
        reply(calls=[("Read", {"file_path": f"/nope/{i}.txt"})]) for i in range(20)
    ]
    sid = await new_session(authed, "bypass")
    ev = parse_sse((await start_chat(authed, sid, "read them")).text)
    done = [e for e in ev if e["type"] == "done"]
    assert done
    assert done[-1]["stop_reason"] == "end_turn"
    last = llm.requests[-1]["messages"]
    assert last[-1]["content"] == _WRAP_UP
    text = "".join(
        e.get("text", "") for e in ev if e["type"] == "token" and not e.get("thinking")
    )
    assert _WRAP_FALLBACK in text
    assert len(llm.requests) < 12  # stopped well before running out of scripted calls
