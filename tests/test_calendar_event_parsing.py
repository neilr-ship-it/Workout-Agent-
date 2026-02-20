from trainpilot.calendar_ingestion import _parse_event_time


def test_parse_timed_event() -> None:
    event = {
        "start": {"dateTime": "2026-02-25T17:00:00Z"},
        "end": {"dateTime": "2026-02-25T18:00:00Z"},
    }
    parsed = _parse_event_time(event, "America/Los_Angeles")
    assert parsed is not None
    start, end = parsed
    assert start.hour == 9
    assert end.hour == 10


def test_parse_all_day_event() -> None:
    event = {
        "start": {"date": "2026-02-25"},
        "end": {"date": "2026-02-26"},
    }
    parsed = _parse_event_time(event, "America/Los_Angeles")
    assert parsed is not None
    start, end = parsed
    assert start.day == 25
    assert end.day == 26
