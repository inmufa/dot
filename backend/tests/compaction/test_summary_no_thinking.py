from backend.routing.clients.scripted import ScriptedLLM
from backend.sessions.services.compaction.summarizer import summarize
from compaction_helpers import msg


async def test_summary_calls_skip_reasoning() -> None:
    # with reasoning on, a 9B spends the whole 700-token budget thinking and the summary comes back empty
    llm = ScriptedLLM([], ["trusted", "untrusted"])
    rows = [
        msg(1, "user", "find clubs"),
        msg(2, "tool", "page text", call_id="c1", tainted=True),
    ]
    out = await summarize(llm, rows)
    assert out.trusted == "trusted"
    assert llm.complete_thinking == [False, False]
