import json
import logging

from pipeline.enrichment.service import run_enrichment


logger = logging.getLogger()
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    """AWS Lambda entry point for LLM enrichment."""

    logger.info("Starting City Air Tracker LLM enrichment")

    summary = run_enrichment()

    logger.info("LLM enrichment completed: %s", summary)

    return {
        "statusCode": 200,
        "body": json.dumps({
            "message": "LLM enrichment completed",
            "summary": summary,
        }),
    }