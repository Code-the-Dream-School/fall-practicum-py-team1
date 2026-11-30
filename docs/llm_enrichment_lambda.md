LLM Enrichment as a Separate AWS Lambda

Overview

The LLM enrichment stage from Sprint 3 was deployed as an independent AWS Lambda function, city-air-tracker-lambda.
This separates enrichment from the ingestion process, allowing each stage to execute and fail independently.

Trigger

Amazon EventBridge Scheduler invokes the enrichment Lambda using the schedule:
Schedule name: city-air-tracker-enrichment-schedule
Frequency: Once every day (rate(1 day))
Time zone: America/Los_Angeles
State: Enabled
Target: city-air-tracker-lambda
Payload: {}
The schedule operates independently of the ingestion process.
Record Selection
The enrichment service reads observations from the air_pollution_gold table in Supabase.
It checks existing records in air_pollution_enrichment for the current prompt version.
The default batch size is 25 records per invocation.

Idempotency

The implementation preserves the idempotency behavior from Sprint 3:
Previously successful records are skipped.
Failed records can be retried.
Duplicate records within a batch are skipped.
Enrichment records are inserted or updated using an upsert operation.
The conflict key is latitude,longitude,timestamp,prompt_version.
Failed processing stops after five consecutive failures.
Deployment and Testing
The Lambda uses Python 3.12 and connects to Supabase and the OpenAI API through environment variables.
A successful AWS test execution confirmed:
25 successful enrichments.
7 skipped records.
0 failed records.
Batch limit of 25 respected.
CloudWatch logs confirmed successful completion.

Result

The LLM enrichment stage is deployed as a separate Lambda and configured with its own daily EventBridge schedule. Its record-selection and idempotency logic preserves the behavior established in Sprint 3.
