from pathlib import Path

from dataset_builder.eventos_csv import events_for_behavior, parse_day_dir, scan_backup_path

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_day_dir_reads_all_rows():
    events = parse_day_dir(FIXTURES / "2026-07-01")
    assert len(events) == 3


def test_parse_day_dir_missing_csv_returns_empty(tmp_path):
    assert parse_day_dir(tmp_path) == []


def test_row_fields_are_parsed():
    first = parse_day_dir(FIXTURES / "2026-07-01")[0]
    assert first.timestamp == "20260701_080000"
    assert first.alerts == ("no_seatbelt",)
    assert first.score == 72.5
    assert first.snapshot_path == FIXTURES / "2026-07-01" / "20260701_080000_no_seatbelt.jpg"


def test_events_for_behavior_filters_by_tag():
    events = parse_day_dir(FIXTURES / "2026-07-01")
    seatbelt_events = events_for_behavior(events, "no_seatbelt")
    assert [e.timestamp for e in seatbelt_events] == ["20260701_080000"]


def test_scan_backup_path_walks_day_dirs():
    assert len(scan_backup_path(FIXTURES)) == 3
