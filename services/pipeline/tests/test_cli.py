from datetime import datetime, timezone
import logging

import psycopg
import pytest
import requests
from prefect import flow

from pipeline import cli
from pipeline.enrichment.client import EnrichmentConfigurationError
from pipeline.errors import APIError, MalformedPayloadError
from pipeline.extract.extract import RawRecord
from pipeline.load.raw import RawLoadError


def make_raw_record() -> RawRecord:
    return RawRecord(
        city="Fremont",
        lat=37.5485,
        lon=-121.9886,
        dt=1767225600,
        aqi=2,
        co=200.0,
        no=0.1,
        no2=1.2,
        o3=30.0,
        so2=0.5,
        pm2_5=2.5,
        pm10=5.0,
        nh3=0.3,
    )


@pytest.mark.parametrize(
    "exc, expected",
    [
        (APIError("Rate limited", status=429), True),
        (APIError("Server error", status=503), True),
        (APIError("Network timeout", status=None), True),
        (APIError("Unauthorized", status=401), False),
        (APIError("Bad request", status=400), False),
        (requests.ConnectionError("connection reset"), True),
        (requests.Timeout("timed out"), True),
        (TimeoutError("socket timeout"), True),
        (ConnectionError("refused"), True),
        (psycopg.OperationalError("db unreachable"), True),
        (ValueError("invalid input"), False),
        (KeyError("SUPABASE_DB_HOST"), False),
        (MalformedPayloadError("missing list"), False),
        (EnrichmentConfigurationError("missing openai key"), False),
    ],
)
def test_is_retryable_error_classification(exc, expected):
    assert cli.is_retryable_error(exc) is expected


def test_raw_load_error_inspects_underlying_cause():
    transient_err = RawLoadError("write failed")
    transient_err.__cause__ = psycopg.OperationalError("connection dropped")
    assert cli.is_retryable_error(transient_err) is True

    config_err = RawLoadError("write failed")
    config_err.__cause__ = KeyError("SUPABASE_DB_HOST")
    assert cli.is_retryable_error(config_err) is False


def test_run_pipeline_flow_success_runs_all_stages_in_order(monkeypatch, caplog):
    call_order = []
    fake_client = object()

    monkeypatch.setattr(cli, "load_configuration", lambda: call_order.append("config"))
    monkeypatch.setattr(
        cli,
        "extract",
        lambda kind, start_ts=None, end_ts=None: (
            call_order.append(("extract", kind, start_ts, end_ts)) or [make_raw_record()]
        ),
    )
    monkeypatch.setattr(
        cli,
        "load_raw_to_db",
        lambda records: (call_order.append(("load_raw", len(records))) or len(records)),
    )
    monkeypatch.setattr(cli, "create_supabase_client", lambda: fake_client)
    monkeypatch.setattr(
        cli,
        "fetch_raw_records",
        lambda client: (call_order.append("fetch_raw") or [{"dt": 1767225600, "latitude": 37.5485, "longitude": -121.9886, "aqi": 2}]),
    )
    monkeypatch.setattr(
        cli,
        "fetch_locations",
        lambda client: (call_order.append("fetch_locations") or [{"city": "Fremont", "latitude": 37.5485, "longitude": -121.9886, "timezone": "America/Los_Angeles"}]),
    )
    monkeypatch.setattr(
        cli,
        "raw_to_gold_transform",
        lambda raw_records, locations: (call_order.append("transform") or [{"city": "Fremont", "aqi": 2}]),
    )
    monkeypatch.setattr(
        cli,
        "load_gold",
        lambda client, gold_records: call_order.append(("load_gold", len(gold_records))),
    )
    monkeypatch.setattr(
        cli,
        "run_enrichment",
        lambda model, prompt_version, batch_size: (
            call_order.append(("enrichment", batch_size))
            or {"total": 1, "skipped": 0, "succeeded": 1, "failed": 0}
        ),
    )

    test_logger = logging.getLogger("test_pipeline_success")
    monkeypatch.setattr(cli, "get_run_logger", lambda: test_logger)

    with caplog.at_level(logging.INFO, logger="test_pipeline_success"):
        result = cli.run_pipeline_flow(kind="current", enrichment_batch_size=10)

    assert result["status"] == "success"
    assert result["mode"] == "current"
    assert result["records_extracted"] == 1
    assert result["records_loaded"] == 1
    assert result["records_fetched_for_transform"] == 1
    assert result["records_transformed"] == 1
    assert result["records_loaded_to_gold"] == 1
    assert result["enrichment"] == {"total": 1, "skipped": 0, "succeeded": 1, "failed": 0}

    assert call_order == [
        "config",
        ("extract", "current", None, None),
        ("load_raw", 1),
        "fetch_raw",
        "fetch_locations",
        "transform",
        ("load_gold", 1),
        ("enrichment", 10),
    ]
    assert "PIPELINE RUN STARTED" in caplog.text
    assert "Stage [extract] completed" in caplog.text
    assert "Stage [load_raw] completed" in caplog.text
    assert "Stage [transform] completed" in caplog.text
    assert "Stage [enrichment] completed" in caplog.text
    assert "PIPELINE RUN SUCCEEDED" in caplog.text


def test_run_pipeline_flow_reports_failed_stage_and_reraises(monkeypatch, caplog):
    monkeypatch.setattr(cli, "load_configuration", lambda: None)
    monkeypatch.setattr(cli, "extract", lambda **kwargs: [make_raw_record()])
    monkeypatch.setattr(cli, "load_raw_to_db", lambda records: len(records))
    monkeypatch.setattr(cli, "create_supabase_client", lambda: object())
    monkeypatch.setattr(cli, "fetch_raw_records", lambda client: [{"dt": 1}])
    monkeypatch.setattr(cli, "fetch_locations", lambda client: [])

    def boom_transform(raw_records, locations):
        raise ValueError("The locations table is empty.")

    monkeypatch.setattr(cli, "raw_to_gold_transform", boom_transform)

    test_logger = logging.getLogger("test_pipeline_failure")
    monkeypatch.setattr(cli, "get_run_logger", lambda: test_logger)

    with caplog.at_level(logging.ERROR, logger="test_pipeline_failure"):
        with pytest.raises(ValueError, match="locations table is empty"):
            cli.run_pipeline_flow(kind="current")

    assert "PIPELINE RUN FAILED" in caplog.text
    assert "Failed stage: 'transform'" in caplog.text
    assert "The locations table is empty." in caplog.text


def test_extract_task_retries_transient_error_then_succeeds(monkeypatch):
    attempts = {"count": 0}

    def flaky_extract(kind, start_ts=None, end_ts=None):
        attempts["count"] += 1
        if attempts["count"] < 2:
            raise APIError("Temporary 503", status=503)
        return [make_raw_record()]

    monkeypatch.setattr(cli, "extract", flaky_extract)
    monkeypatch.setattr(cli, "get_run_logger", lambda: logging.getLogger("test_retry"))

    fast_extract_task = cli.extract_task.with_options(retry_delay_seconds=0)

    @flow(name="test-retry-transient")
    def runner():
        return fast_extract_task(kind="current")

    records = runner()
    assert len(records) == 1
    assert attempts["count"] == 2


def test_extract_task_does_not_retry_deterministic_error(monkeypatch):
    attempts = {"count": 0}

    def auth_error_extract(kind, start_ts=None, end_ts=None):
        attempts["count"] += 1
        raise APIError("Invalid API key", status=401)

    monkeypatch.setattr(cli, "extract", auth_error_extract)
    monkeypatch.setattr(cli, "get_run_logger", lambda: logging.getLogger("test_no_retry"))

    fast_extract_task = cli.extract_task.with_options(retry_delay_seconds=0)

    @flow(name="test-no-retry-deterministic")
    def runner():
        return fast_extract_task(kind="current")

    with pytest.raises(APIError, match="Invalid API key"):
        runner()

    assert attempts["count"] == 1


def test_transform_task_has_zero_retries():
    assert cli.transform_task.retries == 0


def test_cli_main_requires_dates_for_history_mode():
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--mode", "history"])
    assert exc_info.value.code == 2


def test_cli_main_passes_parsed_history_arguments(monkeypatch):
    captured = {}

    def fake_flow(**kwargs):
        captured.update(kwargs)
        return {"status": "success"}

    monkeypatch.setattr(cli, "run_pipeline_flow", fake_flow)

    cli.main([
        "--mode", "history",
        "--start", "2026-01-01",
        "--end", "2026-01-31",
        "--enrichment-batch-size", "5",
        "--skip-enrichment",
    ])

    assert captured == {
        "kind": "history",
        "start_ts": datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc),
        "end_ts": datetime(2026, 1, 31, 0, 0, tzinfo=timezone.utc),
        "enrichment_batch_size": 5,
        "skip_enrichment": True,
    }