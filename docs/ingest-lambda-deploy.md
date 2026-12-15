# Ingest Lambda: deployment steps and verification (SCRUM-36)

*Last updated: 2026-12-03*
*Status: DRAFT. Steps marked "not yet run" have not been tested. Items marked TBD wait on the team (see the last section).*

> Rule for this doc: names only. Never paste a secret value, key or password.

## What this covers

How to deploy the City Air Tracker ingest Lambda (extract, load_raw, transform, load_gold) to AWS in us-east-2 and how to confirm that it wrote to the database, so a teammate can repeat it. Resources, configuration and known issues are described in `docs/deployment_notes.md`.

## Prerequisites

- Docker Desktop installed and running
- AWS CLI logged in to the team account (TBD: login method not arranged yet)
- Permission to push to the ECR repository (TBD)
- The repo on the latest SCRUM-35 code (branch feature/SCRUM-35-lambda-handler, or main once it is merged). It contains Dockerfile.lambda, requirements-lambda.txt, the handler at services/pipeline/src/pipeline/lambda_handler.py and the configuration loader load_configuration() in core/settings.py.
- Execution role `city-air-tracker-ingest-lambda-role` (created by Natalia; logging only until step 6 is done)
- The three SSM parameters in step 5 created, and the role allowed to read them (TBD: not done yet)

## 1. Build the image

Pull the latest SCRUM-35 code first, because the code is copied into the image. Then, from the repo root, in one line:

`docker build -f Dockerfile.lambda --platform linux/amd64 --provenance=false -t city-air-tracker-ingest .`

- `--platform linux/amd64` matches the Lambda architecture (x86_64). It matters on Apple Silicon Macs.
- `--provenance=false` avoids extra image metadata that Lambda can reject.

Check that the code loads inside the image (needs no secrets):

`docker run --rm --entrypoint python city-air-tracker-ingest -c "import pipeline.lambda_handler; print('imports ok')"`

Expected output: `imports ok`. (Run on this project before the SCRUM-35 configuration update: passed. Rerun after pulling the update.)

## 1b. Test the container locally (Priya's commands)

This runs the same image on your own computer with the Lambda runtime emulator. It needs a local .env file (never commit it). It talks to the real OpenWeather API and the shared Supabase database, so tell the team before you run it, and do not repeat runs without a reason. Extraction also writes a run record to Supabase, so even a failed run can leave a log row. For the exact variables the local .env needs with the new configuration loader, see the SCRUM-35 pull request.

- Build the local test image:
powershell: `docker build --platform linux/amd64 -f Dockerfile.lambda -t city-air-tracker-lambda:local .`
Run the container (leave this window open while testing):
powershell : `docker run --rm --platform linux/amd64 --env-file .env -p 9000:8080 --name city-air-tracker-lambda-test city-air-tracker-lambda:local`
Invoke it from a second window (in PowerShell use curl.exe, because curl is a different command there):
powershell : `curl.exe -X POST http://localhost:9000/2015-03-31/functions/function/invocations -H "Content-Type: application/json" -d '{}'`

An empty event {} is enough, because the handler does not use event input.

 - Results of local runs
Priya (with the new configuration loader): invoked twice, all pipeline stages completed, including raw and gold loading.

Sid, first run (before the SCRUM-35 configuration update): the container started, the handler ran, extraction succeeded (51 records), and raw loading failed at the raw_loading stage with a KeyError for SUPABASE_DB_HOST, because the local .env did not have the five PostgreSQL variables. Nothing was loaded. This was a configuration gap, not a code failure.
Sid, run with the updated code: not yet run.

## 2. Push the image to ECR (not yet run)

Repository: `fall-practicum-py-team1` in us-east-2 (Ohio). It currently has no images. It is the repository the team has been using. Tag: TBD (for example ingest).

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
Runtime and architecture come from the Dockerfile: Python 3.12, linux/amd64 (x86_64).

## 4. Set the function's settings (not yet run)

- Timeout: start at 5 minutes and adjust after the first run (the default is 3 seconds, which is too short). The enrichment Lambda uses the 15 minute maximum.
- Memory: 512 MB as proposed. The enrichment Lambda uses 1024 MB, and pandas is memory heavy.
- Neither has been validated against an AWS deployment yet. Adjust both if the first run shows they are not enough.

## 5. Configuration and secrets (not yet run)

Design (SCRUM-35): load_configuration() in core/settings.py reads a local .env file when run locally. In Lambda it reads the environment variables below. For each secret, the environment variable ending in _SSM holds the SSM parameter path, and the loader fetches the secret value from SSM at that path and makes it available to the pipeline. The handler loads the configuration first and reports configuration failures (for example a missing parameter) before the pipeline starts.

- Lambda environment variables to set (Configuration tab, then Environment variables):

SUPABASE_URL: value (not secret)
SUPABASE_DB_HOST: value (not secret)
SUPABASE_DB_PORT: value. Set it explicitly: the team uses the Supabase Transaction Pooler, which uses a different port from the common default 5432.
SUPABASE_DB_NAME: value (not secret)
SUPABASE_DB_USER: value (not secret)
SUPABASE_DB_PASSWORD_SSM = /city-air-tracker/ingest/SUPABASE_DB_PASSWORD
SUPABASE_KEY_SSM = /city-air-tracker/ingest/SUPABASE_KEY
OPENWEATHER_API_KEY_SSM = /city-air-tracker/ingest/OPENWEATHER_API_KEY

- SSM parameters to create (Systems Manager, Parameter Store, Create parameter, type SecureString, region us-east-2):

/city-air-tracker/ingest/SUPABASE_DB_PASSWORD
/city-air-tracker/ingest/SUPABASE_KEY
/city-air-tracker/ingest/OPENWEATHER_API_KEY

The paths were proposed and accepted. Who creates the parameters is TBD (SCRUM-34 covers secrets in SSM). The values come from the team's secure source and are never written in this repo.

The earlier Secrets Manager secret: production/supabase/database (created by Reading) holds host, port, database, user and password. With this design the four non-secret values can go into the environment variables above and the password into SSM, so the secret may no longer be needed. Confirm with the team before retiring it.

## 6. Give the role only what it needs (TBD)

Today the role can only write CloudWatch logs. Add read access to only the pipeline's own SSM path, and nothing else:

- ssm:GetParameter on arn:aws:ssm:us-east-2:ACCOUNT_ID:parameter/city-air-tracker/ingest/*
- If the parameters use a custom KMS key, also allow decrypt on that key. With the default AWS managed key for SSM, no extra key permission is normally needed (confirm at deploy).

Someone who can edit IAM roles has to add this. The developer's user cannot.

## 7. Invoke it by hand (not yet run)

Before the first run, tell the team and note the time, because the run writes to the shared Supabase tables and a bad raw row can break later runs.

1. Open the function, then the **Test** tab.
2. Create a test event named `manual-test` with the JSON `{}` (the handler does not use the event).
3. Click **Test**.

A healthy run returns a result with `"status": "success"` and a count for each stage (extracted, loaded, fetched for transform, transformed, submitted to gold). A failed run raises an error, and the result shows `failed_stage` and `error`.

A missing environment variable, a missing SSM parameter or a missing permission shows up as a configuration failure before extraction starts.

## 8. Verify that it wrote to the database (not yet run)

1. **CloudWatch:** open the function's Monitor tab, then View CloudWatch logs (log group `/aws/lambda/city-air-tracker-ingest`), and open the newest log stream. Look for the "completed successfully" line with the counts. If INFO lines are missing, see the known issue about `logging.basicConfig` in `docs/deployment_notes.md`.
2. **Supabase:** open the table editor, then `air_pollution_raw`, and sort by the newest timestamp. Rows from the run time should be there. Do the same for `air_pollution_gold`.
3. Record the run time, the counts in the result, and the number of new rows, as evidence.

## 9. Clean up and rollback

- Remove any test rows you created if they cause problems for later runs, after telling the team.
- To stop using the function, delete it in the Lambda console. Pushed images can be deleted from the ECR repository.

## Status and what this is waiting on

- SCRUM-35: done and pushed to feature/SCRUM-35-lambda-handler: load_configuration() in core/settings.py for local .env and SSM, handler loads configuration first, boto3 added to the dependencies, 160 tests passing, Docker image invoked twice with all stages completing.
- The ingest image must be rebuilt from the updated code (not yet done for this ticket).
- SSM parameters: names agreed, not yet created (TBD who creates them).
- Role read access to the SSM path: not added yet (needs someone who can edit the role).
- AWS CLI login and ECR push permission: not arranged for the developer. The team is choosing between a login for the developer, someone else pushing the image, or deploying a zip like the enrichment Lambda.
- Execution role: created, logging only.
- Timeout and memory: 5 minutes and 512 MB proposed, not yet validated in AWS.
- Whether the Secrets Manager secret is retired: to confirm.
