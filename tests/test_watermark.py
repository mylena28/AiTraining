from pathlib import Path

from dataset_builder.eventos_csv import LoggedEvent
from dataset_builder.watermark import events_after_watermark, read_watermark, write_watermark


def _event(ts: str) -> LoggedEvent:
    return LoggedEvent(
        timestamp=ts, alerts=("no_seatbelt",), score=1.0, state="ALERT",
        snapshot_path=Path("x.jpg"), day_dir=Path("."),
    )


def test_read_watermark_defaults_to_empty(tmp_path):
    assert read_watermark(tmp_path, "seatbelt") == ""


def test_write_then_read_watermark(tmp_path):
    write_watermark(tmp_path, "seatbelt", "20260701_080000")
    assert read_watermark(tmp_path, "seatbelt") == "20260701_080000"


def test_events_after_watermark_filters_older_or_equal():
    events = [_event("20260701_080000"), _event("20260701_090000")]
    result = events_after_watermark(events, "20260701_080000")
    assert [e.timestamp for e in result] == ["20260701_090000"]
