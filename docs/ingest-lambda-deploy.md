# Ingest Lambda: deployment steps and verification (SCRUM-36)

*Last updated: 2026-12-02*
*Status: DRAFT. Steps marked "not yet run" have not been tested. Items marked TBD wait on the team (see the last section).*

> Rule for this doc: names only. Never paste a secret value, key or password.

## What this covers

How to deploy the City Air Tracker ingest Lambda (extract, load_raw, transform, load_gold) to AWS in us-east-2 and how to confirm that it wrote to the database, so a teammate can repeat it. Resources, configuration and known issues are described in `docs/deployment_notes.md`.

## Prerequisites

- Docker Desktop installed and running
- AWS CLI logged in to the team account (TBD: login method not arranged yet)
- Permission to push to the ECR repository (TBD)
- The repo on the latest `feature/SCRUM-35-lambda-handler` code (it contains `Dockerfile.lambda`, `requirements-lambda.txt` and the handler at `services/pipeline/src/pipeline/lambda_handler.py`)
- Execution role `city-air-tracker-ingest-lambda-role` (created by Natalia; logging only for now)

## 1. Build the image

From the repo root, in one line:

`docker build -f Dockerfile.lambda --platform linux/amd64 --provenance=false -t city-air-tracker-ingest .`

- `--platform linux/amd64` matches the Lambda architecture (x86_64). It matters on Apple Silicon Macs.
- `--provenance=false` avoids extra image metadata that Lambda can reject.

Check that the code loads inside the image (needs no secrets):

`docker run --rm --entrypoint python city-air-tracker-ingest -c "import pipeline.lambda_handler; print('imports ok')"`

Expected output: `imports ok`. (Run on this project: passed.)

Rebuild after any code change, because the code is copied into the image.

## 2. Push the image to ECR (not yet run)

Repository: `fall-practicum-py-team1` in us-east-2 (Ohio). It currently has no images. The team may choose another repository instead (TBD). Tag: TBD (for example `ingest`).

Expected commands, with `ACCOUNT_ID` standing for the team's AWS account number:

1. `aws ecr get-login-password --region us-east-2 | docker login --username AWS --password-stdin ACCOUNT_ID.dkr.ecr.us-east-2.amazonaws.com`
2. `docker tag city-air-tracker-ingest:latest ACCOUNT_ID.dkr.ecr.us-east-2.amazonaws.com/REPOSITORY:TAG`
3. `docker push ACCOUNT_ID.dkr.ecr.us-east-2.amazonaws.com/REPOSITORY:TAG`

Check afterwards: the image appears in the repository's Images list in the ECR console.

## 3. Create the function (not yet run)

In the Lambda console, region us-east-2:

1. Create function, then choose **Container image**.
2. Function name: `city-air-tracker-ingest`.
3. Container image URI: browse and select the image pushed in step 2.
4. Architecture: x86_64.
5. Change default execution role: **Use an existing role**, then select `city-air-tracker-ingest-lambda-role`.
6. Leave Function URL, VPC and other options off.
7. Create function.

The package type cannot be changed after creation. The handler name comes from the Dockerfile: `pipeline.lambda_handler.lambda_handler`.

## 4. Set the function's settings (not yet run)

- Timeout: start at 5 minutes and adjust after the first run (the default is 3 seconds, which is too short). The enrichment Lambda uses the 15 minute maximum.
- Memory: start at 1024 MB (the enrichment Lambda uses 1024 MB; pandas is memory heavy) and adjust.

## 5. Configuration and secrets (TBD)

The code reads these names (values are never written here):

OPENWEATHER_API_KEY, SUPABASE_URL, SUPABASE_KEY, SUPABASE_DB_HOST, SUPABASE_DB_PORT, SUPABASE_DB_NAME, SUPABASE_DB_USER, SUPABASE_DB_PASSWORD

- `SUPABASE_DB_PORT` must be set explicitly: the code defaults to 5432, but the team uses the Supabase Transaction Pooler, which uses a different port.
- Plan: a shared configuration function reads Lambda environment variables and SSM Parameter Store (SCRUM-35, in progress). Parameter names and who creates them are TBD.
- Where the final values live: TBD.

## 6. Give the role only what it needs (TBD)

Today the role can only write CloudWatch logs. Once the configuration home is decided, add read access to only the pipeline's own parameters (SSM path) or secret, and nothing else. This needs someone who can edit the role.

## 7. Invoke it by hand (not yet run)

Before the first run, tell the team and note the time, because the run writes to the shared Supabase tables and a bad raw row can break later runs.

1. Open the function, then the **Test** tab.
2. Create a test event named `manual-test` with the JSON `{}` (the handler does not use the event).
3. Click **Test**.

A healthy run returns a result with `"status": "success"` and a count for each stage (extracted, loaded, fetched for transform, transformed, submitted to gold). A failed run raises an error, and the result shows `failed_stage` and `error`.

## 8. Verify that it wrote to the database (not yet run)

1. **CloudWatch:** open the function's Monitor tab, then View CloudWatch logs (log group `/aws/lambda/city-air-tracker-ingest`), and open the newest log stream. Look for the "completed successfully" line with the counts. If INFO lines are missing, see the known issue about `logging.basicConfig` in `docs/deployment_notes.md`.
2. **Supabase:** open the table editor, then `air_pollution_raw`, and sort by the newest timestamp. Rows from the run time should be there. Do the same for `air_pollution_gold`.
3. Record the run time, the counts in the result, and the number of new rows, as evidence.

## 9. Clean up and rollback

- Remove any test rows you created if they cause problems for later runs, after telling the team.
- To stop using the function, delete it in the Lambda console. Pushed images can be deleted from the ECR repository.

## Status and what this is waiting on

- Image built and import-checked locally: done.
- AWS CLI login and ECR push permission: not arranged (the team is choosing between a login for the developer, someone else pushing the image, or deploying a zip like the enrichment Lambda).
- Execution role: created, logging only.
- Priya's shared configuration function (SCRUM-35): not pushed yet. The image must be rebuilt after it lands.
- SSM parameter names, the final home of the OpenWeather key, Supabase URL and Supabase key, and read access for the role: TBD.
