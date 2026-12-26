"""Regression tests for Jarvis Drive. No screen access, network or real OS input."""
import asyncio
from unittest.mock import patch, Mock
from freefall.act.executor import Executor
from freefall.clock import SessionClock
from freefall.commands import Command
from freefall.types import DisplayGeometry, Frame


def drive_click(stop=False):
    events = []
    executor = Executor(Mock(), SessionClock(), live=True)
    executor.move_duration = .12

    def post(event):
        events.append(event)
        if stop:
            executor.killswitch.trigger("takeover")

    executor.backend.post = post
    frame = Frame(b"", 200, 150, 0, display=DisplayGeometry(1, 100, 50, 400, 300, 1))
    command = Command("click", {"x": 50, "y": 60}, "click 50 60")
    with patch("freefall.capture.displays.cursor_position", return_value=(0, 0)):
        result = asyncio.run(executor.execute(command, frame))
    return events, result


def test_drive_interpolates_and_hits_target_once():
    events, result = drive_click()
    assert result.injected and not result.error
    assert len(events) > 4
    assert [e.kind for e in events[-3:]] == ["mouse_move", "mouse_down", "mouse_up"]
    assert [(e.x, e.y) for e in events[-3:]] == [(201, 171)] * 3
    assert all(0 < e.x < 201 for e in events[:-3])


def test_takeover_mid_glide_never_clicks():
    events, result = drive_click(stop=True)
    assert not result.injected and result.error
    assert [e.kind for e in events] == ["mouse_move"]



def test_drive_list_verifies_every_task():
    from freefall.brain.loop import RunResult
    from freefall.jarvis_prompt import drive_outcome

    last = RunResult("done", verified_p=.99, turns=2)
    for earlier in (RunResult("error"), RunResult("done"), RunResult("done", verified_p=.5)):
        outcome = drive_outcome([earlier, last], 2, last)
        assert outcome["status"] == "unverified" and outcome["probability"] is None
    assert drive_outcome([last], 2, last)["status"] == "unverified"
    first = RunResult("done", verified_p=.85, turns=3)
    outcome = drive_outcome([first, last], 2, last)
    assert outcome["status"] == "done" and outcome["probability"] == .85 and outcome["turns"] == 5
