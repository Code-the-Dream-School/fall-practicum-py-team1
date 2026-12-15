from datetime import datetime, timezone
import pytest
import requests
import logging
from unittest.mock import Mock

import pipeline
from pipeline.extract.extract import load_raw, extract, RawRecord

@pytest.fixture(autouse=True)
def disable_supabase(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("SUPABASE_KEY", "")


class FakeQuery:
    def __init__(self, data=None):
        self._data = data if data is not None else []
        self.filters = []

    def eq(self, col, val):
        self.filters.append(("eq", col, val))
        return self

    def lte(self, col, val):
        self.filters.append(("lte", col, val))
        return self

    def gte(self, col, val):
        self.filters.append(("gte", col, val))
        return self

    def execute(self):
        return Mock(data=self._data)


class FakeTable:
    def __init__(self, select_data=None):
        self.select_data = select_data if select_data is not None else []
        self.queries = []
        self.inserted = []

    def select(self, *args, **kwargs):
        query = FakeQuery(self.select_data)
        self.queries.append(query)
        return query

    def insert(self, payload):
        self.inserted.append(payload)
        return Mock(execute=lambda: Mock(data=[payload]))


class FakeSupabase:
    def __init__(self, select_data=None):
        self.fake_table = FakeTable(select_data)
        self.tables_called = []

    def table(self, name):
        self.tables_called.append(name)
        return self.fake_table

def test_curret_load_raw(good_payload):
    ls = good_payload.get("list")[0]
    aqi = ls.get("main").get("aqi")
    assert load_raw("Fremont", good_payload, 1, 2) == [RawRecord(
        "Fremont",
        1,
        2,
        ls.get("dt"),
        aqi,
        **ls["components"]
    )]


def test_history_load_raw(good_history_payload):
    raws = []
    ls = good_history_payload.get("list")
    for l in ls:
        aqi = l.get("main").get("aqi")
        raws.append(
            RawRecord(
                "Fremont",
                1,
                2,
                l.get("dt"),
                aqi,
                **l["components"]
            )
        )
    assert load_raw("Fremont", good_history_payload, 1, 2) == raws


def make_response(json_data=None, status=200):
    resp = Mock()
    resp.status_code = status
    resp.json.return_value = json_data if json_data is not None else {}
    if status >= 400:
        resp.raise_for_status.side_effect = requests.HTTPError(str(status))
    return resp


def test_extract_current(good_payload, scripted_get, monkeypatch):
    monkeypatch.setenv("OPENWEATHER_API_KEY", "fake")
    monkeypatch.setattr(pipeline.extract.extract, "save_run_record", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "pipeline.extract.extract.load_locations",
        lambda: [{"city": "Fremont", "lat": 1, "lon": 2}],
    )  # Only get Fremont
    get = scripted_get(make_response(good_payload))
    results = extract('current', http_get=get)
    assert len(results) == 1
    assert results[0] == load_raw("Fremont", good_payload, 1, 2)[0]


def test_extract_history(good_history_payload, scripted_get, monkeypatch):
    monkeypatch.setenv("OPENWEATHER_API_KEY", "fake")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    monkeypatch.setattr(pipeline.extract.extract, "save_run_record", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "pipeline.extract.extract.load_locations",
        lambda: [{"city": "Fremont", "lat": 1, "lon": 2}],
    )  # Only get Fremont
    get = scripted_get(make_response(good_history_payload))

    results = extract(
        'history',
        http_get=get,
        start_ts=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end_ts=datetime(2026, 1, 2, tzinfo=timezone.utc),
    )

    assert len(results) == 25
    assert results == load_raw("Fremont", good_history_payload, 1, 2)


def test_extract_history_cache_hit_trims_window_and_keeps_configured_coords(monkeypatch):
    monkeypatch.setenv("OPENWEATHER_API_KEY", "fake")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "fake-key")
    monkeypatch.setattr(pipeline.extract.extract, "save_run_record", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "pipeline.extract.extract.load_locations",
        lambda: [{"city": "Fremont", "lat": 37.5485, "lon": -121.9886}],
    )

    start_ts = datetime(2026, 1, 1, 1, 0, tzinfo=timezone.utc)
    end_ts = datetime(2026, 1, 1, 2, 0, tzinfo=timezone.utc)
    start_epoch = int(start_ts.timestamp())
    end_epoch = int(end_ts.timestamp())

    def make_entry(dt_val, aqi_val):
        return {
            "dt": dt_val,
            "main": {"aqi": aqi_val},
            "components": {
                "co": 200.0, "no": 0.1, "no2": 1.2, "o3": 30.0,
                "so2": 0.5, "pm2_5": 2.5, "pm10": 5.0, "nh3": 0.3,
            },
        }

    cached_payload = {
        "coord": {"lat": 99.9, "lon": -99.9},  # Delib differs from config coords
        "list": [
            make_entry(start_epoch - 3600, 1),  # Before window -> trimmed
            make_entry(start_epoch, 2),         # Inside window -> kept
            make_entry(end_epoch, 3),           # Inside window -> kept
            make_entry(end_epoch + 3600, 4),    # After window  -> trimmed
        ],
    }

    fake_supabase = FakeSupabase(select_data=[{"raw_response": cached_payload}])
    monkeypatch.setattr(pipeline.extract.extract, "create_client", lambda url, key: fake_supabase)

    def fail_http_get(*args, **kwargs):
        raise AssertionError("HTTP API should not be called on a cache hit")

    results = extract("history", start_ts=start_ts, end_ts=end_ts, http_get=fail_http_get)

    assert [r.dt for r in results] == [start_epoch, end_epoch]
    assert [r.aqi for r in results] == [2, 3]
    assert all(r.lat == 37.5485 and r.lon == -121.9886 for r in results)
    assert fake_supabase.fake_table.inserted == []


def test_extract_history_cache_miss_fetches_and_inserts(good_history_payload, scripted_get, monkeypatch):
    monkeypatch.setenv("OPENWEATHER_API_KEY", "fake")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "fake-key")
    monkeypatch.setattr(pipeline.extract.extract, "save_run_record", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "pipeline.extract.extract.load_locations",
        lambda: [{"city": "Fremont", "lat": 37.5485, "lon": -121.9886}],
    )

    fake_supabase = FakeSupabase(select_data=[])
    monkeypatch.setattr(pipeline.extract.extract, "create_client", lambda url, key: fake_supabase)
    get = scripted_get(make_response(good_history_payload))

    start_ts = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
    end_ts = datetime(2026, 1, 2, 0, 0, tzinfo=timezone.utc)

    results = extract("history", start_ts=start_ts, end_ts=end_ts, http_get=get)

    assert len(results) == len(good_history_payload["list"])
    assert len(fake_supabase.fake_table.inserted) == 1
    inserted = fake_supabase.fake_table.inserted[0]
    assert inserted["city"] == "Fremont"
    assert inserted["latitude"] == 37.5485
    assert inserted["longitude"] == -121.9886
    assert inserted["start_time"] == "2026-01-01T00:00:00+00:00"
    assert inserted["end_time"] == "2026-01-02T00:00:00+00:00"
    assert inserted["raw_response"] == good_history_payload


def test_extract_current_bypasses_cache(good_payload, scripted_get, monkeypatch):
    monkeypatch.setenv("OPENWEATHER_API_KEY", "fake")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "fake-key")
    monkeypatch.setattr(pipeline.extract.extract, "save_run_record", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "pipeline.extract.extract.load_locations",
        lambda: [{"city": "Fremont", "lat": 1, "lon": 2}],
    )

    def fail_create_client(*args, **kwargs):
        raise AssertionError("Cache client should not be initialized in current mode")

    monkeypatch.setattr(pipeline.extract.extract, "create_client", fail_create_client)
    get = scripted_get(make_response(good_payload))

    results = extract("current", http_get=get)

    assert len(results) == 1
    assert results[0] == load_raw("Fremont", good_payload, 1, 2)[0]


@pytest.mark.parametrize("fake_output, should_log", [
    (["temp missing"], True),
    ([], False),
    (None, False),
])
def test_extract_warning_logging(caplog, fake_output, should_log, scripted_get, monkeypatch, good_payload):
    monkeypatch.setenv("OPENWEATHER_API_KEY", "fake")
    monkeypatch.setattr(pipeline.extract.extract, "save_run_record", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "pipeline.extract.extract.load_locations",
        lambda: [{"city": "Fremont", "lat": 1, "lon": 2}],
    )  # Only get Fremont
    get = scripted_get(make_response(good_payload))
    # Patching the save_run_record to prevent actually logging to database
    monkeypatch.setattr(
        "pipeline.extract.extract.save_run_record",
        lambda *args, **kwargs: None,
    )
    with caplog.at_level(logging.WARNING):
        extract("current", validator=lambda r: fake_output, http_get=get)
    assert ("WARNING" in caplog.text) == should_log
    assert (str(fake_output) in caplog.text) == should_log


# Test save_run_record
@pytest.mark.parametrize("kind, start_ts, end_ts", [
    ("current", None, None),
    ("history", datetime.strptime("2026-01-01", "%Y-%m-%d").replace(tzinfo=timezone.utc), datetime.strptime("2026-01-31", "%Y-%m-%d").replace(tzinfo=timezone.utc)),
])
def test_audit_row_on_success(monkeypatch, scripted_get, good_payload, good_history_payload, kind, start_ts, end_ts):
    saved = {}
    monkeypatch.setattr(pipeline.extract.extract, "save_run_record", lambda **r: saved.update(r))
    monkeypatch.setenv("OPENWEATHER_API_KEY", "fake")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    monkeypatch.setattr(
        "pipeline.extract.extract.load_locations",
        lambda: [{"city": "Fremont", "lat": 1, "lon": 2}],
    )  # Only get Fremont
    if kind == "current":
        get = scripted_get(make_response(good_payload))
    else:
        get = scripted_get(make_response(good_history_payload))
    extract(kind, start_ts=start_ts, end_ts=end_ts, http_get=get)

    assert saved["status"] == "success"
    assert saved["error_message"] == ""
    assert saved["records_extracted"] == (1 if kind == "current" else len(good_history_payload["list"]))


def test_audit_row_on_failure_and_error_propagates(monkeypatch, scripted_get, good_payload):
    saved = {}
    monkeypatch.setattr(pipeline.extract.extract, "save_run_record", lambda **r: saved.update(r))
    monkeypatch.setattr(
        "pipeline.extract.extract.load_locations",
        lambda: [{"city": "Fremont", "lat": 1, "lon": 2}],
    )  # Only get Fremont
    get = scripted_get(make_response(good_payload))

    def boom():
        raise RuntimeError("no key")
    monkeypatch.setattr(pipeline.extract.extract, "get_api_key", boom)

    with pytest.raises(RuntimeError):  # still re
        extract('current', http_get=get)

    assert saved["status"] == "failed"
    assert "no key" in saved["error_message"]