"""The loop guard must block a tool that keeps failing with fresh arguments."""

from backend.cognition.services.engine.tool_runner import (
    _MAX_SAME_FAILS,
    _MAX_TOOL_FAILS,
    ToolRunner,
    _loop_note,
)
from backend.cognition.services.engine.turn import Turn
from backend.routing.clients.llm_types import ParsedToolCall
from dot_contracts.tools import ToolResult


def _runner() -> ToolRunner:
    r = object.__new__(ToolRunner)
    r.call_gates = []
    r._agent = None

    class _Reg:
        def get(self, _name: str) -> None:
            return None

    r._registry = _Reg()
    return r


def _err(name: str, i: int) -> ToolResult:
    return ToolResult(call_id=f"c{i}", output="boom", is_error=True)


def test_repeated_tool_failures_block_even_with_new_args() -> None:
    turn = Turn(pk=1, public_id="S1")
    # Each call fails with different arguments: the exact-call counter never trips.
    for i in range(_MAX_TOOL_FAILS):
        args = {"command": f"run-{i}"}
        assert turn.fail_counts.get(f"Bash{args}") is None  # distinct keys
        _loop_note(turn, "Bash", args, _err("Bash", i))
    runner = _runner()
    call = ParsedToolCall(id="next", name="Bash", arguments={"command": "run-new"})
    refusal = runner._refusal(turn, call, call.arguments)
    assert refusal is not None
    assert "blocked for the rest of this turn" in refusal


def test_a_success_resets_the_per_tool_streak() -> None:
    turn = Turn(pk=1, public_id="S1")
    for i in range(_MAX_TOOL_FAILS):
        _loop_note(turn, "Bash", {"command": f"run-{i}"}, _err("Bash", i))
    _loop_note(turn, "Bash", {"command": "ok"}, ToolResult(call_id="ok", output="done"))
    runner = _runner()
    call = ParsedToolCall(id="next", name="Bash", arguments={"command": "again"})
    assert runner._refusal(turn, call, call.arguments) is None


def test_exact_repeat_still_blocks() -> None:
    turn = Turn(pk=1, public_id="S1")
    args = {"command": "same"}
    for i in range(_MAX_SAME_FAILS):
        _loop_note(turn, "Bash", args, _err("Bash", i))
    runner = _runner()
    call = ParsedToolCall(id="next", name="Bash", arguments=args)
    refusal = runner._refusal(turn, call, args)
    assert refusal is not None
    assert "already failed repeatedly" in refusal


def test_loop_refusals_are_counted() -> None:
    turn = Turn(pk=1, public_id="S1")
    for i in range(_MAX_TOOL_FAILS):
        _loop_note(turn, "Bash", {"command": f"run-{i}"}, _err("Bash", i))
    runner = _runner()
    for i in range(2):
        call = ParsedToolCall(id=f"n{i}", name="Bash", arguments={"command": f"x{i}"})
        assert runner._refusal(turn, call, call.arguments) is not None
    assert turn.refusals == 2
