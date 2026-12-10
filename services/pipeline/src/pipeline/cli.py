from __future__ import annotations

import argparse
from datetime import datetime, timezone

import psycopg
import requests
from prefect import flow, get_run_logger, task

from core.io import (
    create_supabase_client,
    fetch_locations,
    fetch_raw_records,
)
from core.settings import load_configuration
from pipeline.enrichment.client import EnrichmentConfigurationError
from pipeline.enrichment.config import OPENAI_MODEL, PROMPT_VERSION
from pipeline.enrichment.service import DEFAULT_BATCH_SIZE, run_enrichment
from pipeline.errors import APIError, MalformedPayloadError, RETRY_STATUSES
from pipeline.extract.extract import RawRecord, extract
from pipeline.load.raw import RawLoadError, load_raw as load_raw_to_db
from pipeline.transform.raw_to_gold import (
    load_gold,
    transform as raw_to_gold_transform,
)

NON_RETRYABLE_ERRORS = (
    ValueError,
    TypeError,
    KeyError,
    AttributeError,
    FileNotFoundError,
    PermissionError,
    ImportError,
    MalformedPayloadError,
    EnrichmentConfigurationError,
)


def is_retryable_error(exc: BaseException) -> bool:
    """Return True only for likely? transient network, HTTP, or database failures."""
    if isinstance(exc, NON_RETRYABLE_ERRORS):
        return False

    if isinstance(exc, APIError):
        return exc.status is None or exc.status in RETRY_STATUSES

    if isinstance(exc, requests.HTTPError):
        response = getattr(exc, "response", None)
        status_code = getattr(response, "status_code", None)
        return status_code in RETRY_STATUSES if status_code is not None else False

    if isinstance(exc, RawLoadError):
        if exc.__cause__ is not None:
            return is_retryable_error(exc.__cause__)
        return True

    if isinstance(exc, (psycopg.OperationalError, psycopg.InterfaceError)):
        return True

    if isinstance(exc, (requests.RequestException, TimeoutError, ConnectionError)):
        return True

    # Catch transient httpx transport/timeout errors raised by supabase-py
    exc_module = type(exc).__module__
    exc_name = type(exc).__name__
    if exc_module.startswith("httpx") and any(
        token in exc_name
        for token in ("Timeout", "Connect", "Network", "Transport", "RemoteProtocol")
    ):
        return True

    return False


def should_retry_transient_error(task_obj, task_run, state) -> bool:
    """Prefect retry_condition_fn: retry transient I/O errors, fail fast on deterministic errors."""
    try:
        exc = state.result(raise_on_failure=False)
    except Exception:
        return False

    if isinstance(exc, BaseException):
        return is_retryable_error(exc)
    return False


@task(
    name="Extract Raw Data",
    retries=2,
    retry_delay_seconds=5,
    retry_condition_fn=should_retry_transient_error,
)
def extract_task(
    kind: str,
    start_ts: datetime | None = None,
    end_ts: datetime | None = None,
) -> list[RawRecord]:
    logger = get_run_logger()
    logger.info(
        "Stage [extract] starting (mode=%s, start_ts=%s, end_ts=%s)",
        kind,
        start_ts.isoformat() if start_ts else None,
        end_ts.isoformat() if end_ts else None,
    )

    records = extract(kind=kind, start_ts=start_ts, end_ts=end_ts)

    logger.info("Stage [extract] completed: %d record(s) extracted.", len(records))
    return records


@task(
    name="Load Raw Data",
    retries=2,
    retry_delay_seconds=5,
    retry_condition_fn=should_retry_transient_error,
)
def load_raw_task(records: list[RawRecord]) -> int:
    logger = get_run_logger()
    logger.info("Stage [load_raw] starting (%d record(s) received).", len(records))

    loaded_count = load_raw_to_db(records)

    logger.info("Stage [load_raw] completed: %d record(s) upserted.", loaded_count)
    return loaded_count


@task(
    name="Fetch Transform Inputs",
    retries=2,
    retry_delay_seconds=5,
    retry_condition_fn=should_retry_transient_error,
)
def fetch_transform_inputs_task() -> tuple[list[dict], list[dict]]:
    logger = get_run_logger()
    logger.info("Stage [fetch_transform_inputs] starting.")

    client = create_supabase_client()
    raw_records = fetch_raw_records(client)
    locations = fetch_locations(client)

    logger.info(
        "Stage [fetch_transform_inputs] completed: %d raw record(s), %d location(s).",
        len(raw_records),
        len(locations),
    )
    return raw_records, locations


@task(name="Transform Raw to Gold", retries=0)
def transform_task(raw_records: list[dict], locations: list[dict]) -> list[dict]:
    """Pure in-memory transformation; deterministic, so intentionally not retried."""
    logger = get_run_logger()
    logger.info(
        "Stage [transform] starting (%d raw record(s), %d location(s)).",
        len(raw_records),
        len(locations),
    )

    gold_records = raw_to_gold_transform(raw_records, locations)

    logger.info(
        "Stage [transform] completed: %d gold record(s) produced.",
        len(gold_records),
    )
    return gold_records


@task(
    name="Load Gold Data",
    retries=2,
    retry_delay_seconds=5,
    retry_condition_fn=should_retry_transient_error,
)
def load_gold_task(gold_records: list[dict]) -> int:
    logger = get_run_logger()
    logger.info(
        "Stage [load_gold] starting (%d gold record(s) to upsert).",
        len(gold_records),
    )

    client = create_supabase_client()
    load_gold(client, gold_records)

    logger.info(
        "Stage [load_gold] completed: %d gold record(s) submitted.",
        len(gold_records),
    )
    return len(gold_records)


@task(
    name="Enrich Gold Data",
    retries=2,
    retry_delay_seconds=5,
    retry_condition_fn=should_retry_transient_error,
)
def enrich_task(
    batch_size: int = DEFAULT_BATCH_SIZE,
    model: str = OPENAI_MODEL,
    prompt_version: str = PROMPT_VERSION,
) -> dict:
    logger = get_run_logger()
    logger.info(
        "Stage [enrichment] starting (batch_size=%d, model=%s, prompt_version=%s).",
        batch_size,
        model,
        prompt_version,
    )

    summary = run_enrichment(
        model=model,
        prompt_version=prompt_version,
        batch_size=batch_size,
    )

    logger.info("Stage [enrichment] completed: %s", summary)
    return summary


@flow(name="City Air Tracker ETL", log_prints=True)
def run_pipeline_flow(
    kind: str = "current",
    start_ts: datetime | None = None,
    end_ts: datetime | None = None,
    enrichment_batch_size: int = DEFAULT_BATCH_SIZE,
    enrichment_model: str = OPENAI_MODEL,
    prompt_version: str = PROMPT_VERSION,
    skip_enrichment: bool = False,
) -> dict:
    logger = get_run_logger()

    result = {
        "status": "failed",
        "mode": kind,
        "start_ts": start_ts.isoformat() if start_ts else None,
        "end_ts": end_ts.isoformat() if end_ts else None,
        "records_extracted": 0,
        "records_loaded": 0,
        "records_fetched_for_transform": 0,
        "records_transformed": 0,
        "records_loaded_to_gold": 0,
        "enrichment": None,
    }

    current_stage = "input_validation"

    logger.info(
        "--- PIPELINE RUN STARTED --- mode=%s, start_ts=%s, end_ts=%s, skip_enrichment=%s, enrichment_batch_size=%d",
        kind,
        result["start_ts"],
        result["end_ts"],
        skip_enrichment,
        enrichment_batch_size,
    )

    try:
        if kind not in ("current", "history"):
            raise ValueError(f"Invalid mode '{kind}'. Expected 'current' or 'history'.")

        if kind == "history" and (start_ts is None or end_ts is None):
            raise ValueError("History mode requires both start_ts and end_ts.")

        current_stage = "configuration_loading"
        logger.info("Stage [configuration_loading] starting.")
        load_configuration()
        logger.info("Stage [configuration_loading] completed.")

        # Stage 1: Extract
        current_stage = "extract"
        raw_records = extract_task(kind=kind, start_ts=start_ts, end_ts=end_ts)
        result["records_extracted"] = len(raw_records)

        # Stage 2: Load Raw
        current_stage = "load_raw"
        loaded_count = load_raw_task(raw_records)
        result["records_loaded"] = loaded_count

        # Stage 3: Transform (Fetch -> Transform -> Load Gold)
        current_stage = "fetch_transform_inputs"
        db_raw_records, locations = fetch_transform_inputs_task()
        result["records_fetched_for_transform"] = len(db_raw_records)

        current_stage = "transform"
        gold_records = transform_task(db_raw_records, locations)
        result["records_transformed"] = len(gold_records)

        current_stage = "load_gold"
        gold_loaded_count = load_gold_task(gold_records)
        result["records_loaded_to_gold"] = gold_loaded_count

        # Stage 4: Enrich
        current_stage = "enrichment"
        if skip_enrichment:
            logger.info("Stage [enrichment] skipped by configuration.")
            result["enrichment"] = {"status": "skipped"}
        else:
            result["enrichment"] = enrich_task(
                batch_size=enrichment_batch_size,
                model=enrichment_model,
                prompt_version=prompt_version,
            )

        result["status"] = "success"
        logger.info("--- PIPELINE RUN SUCCEEDED --- Result: %s", result)
        return result

    except Exception as exc:
        result["failed_stage"] = current_stage
        result["error"] = str(exc)
        logger.error(
            "--- PIPELINE RUN FAILED --- Failed stage: '%s' | Error (%s): %s | Partial result: %s",
            current_stage,
            type(exc).__name__,
            exc,
            result,
        )
        raise


def parse_iso_timestamp(value: str) -> datetime:
    """Parse an ISO-8601 date or timestamp into a timezone-aware UTC datetime."""
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the City Air Tracker ETL Pipeline")
    parser.add_argument(
        "--mode",
        choices=["current", "history"],
        default="current",
        help="Extraction mode (current or history)",
    )
    parser.add_argument(
        "--start",
        dest="start_ts",
        type=parse_iso_timestamp,
        default=None,
        help="Start timestamp in ISO-8601 format (required for history mode, e.g. 2026-01-01)",
    )
    parser.add_argument(
        "--end",
        dest="end_ts",
        type=parse_iso_timestamp,
        default=None,
        help="End timestamp in ISO-8601 format (required for history mode, e.g. 2026-01-31)",
    )
    parser.add_argument(
        "--enrichment-batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help="Maximum number of Gold records to enrich per run",
    )
    parser.add_argument(
        "--skip-enrichment",
        action="store_true",
        help="Skip the LLM enrichment stage",
    )
    return parser


def main(argv: list[str] | None = None) -> dict:
    """CLI entry point executed by run_pipeline.py."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.mode == "history" and (args.start_ts is None or args.end_ts is None):
        parser.error("--mode history requires both --start and --end.")

    return run_pipeline_flow(
        kind=args.mode,
        start_ts=args.start_ts,
        end_ts=args.end_ts,
        enrichment_batch_size=args.enrichment_batch_size,
        skip_enrichment=args.skip_enrichment,
    )