# Deployment notes and runtime configuration

**AWS region:** us-east-2 (Ohio)
*Last updated: 2026-12-09*

> Rule for this doc: list secret and variable **names** only. Never paste a value.

## 1. AWS resources created and what each does

- **Secrets Manager secret `production/supabase/database`**: holds the Supabase database connection details under the keys `host`, `port`, `database`, `user` and `password`.
  Ticket: SCRUM-34 | Owner: Reading | Status: created. The handler does not read it today,
   and the plan is to read secrets from SSM (see Section 4).

- **SSM Parameter Store parameters**: stores the ingestion Lambda's secrets as SecureString parameters.
  Ticket: SCRUM-36 | Owner: Sid | Status: three parameters configured and successfully retrieved by the deployed Lambda:
  `/city-air-tracker/ingest/OPENWEATHER_API_KEY`,
  `/city-air-tracker/ingest/SUPABASE_KEY`,
  `/city-air-tracker/ingest/SUPABASE_DB_PASSWORD`.

- **IAM user/role (limited) and Budgets alert**: day-to-day access without root, and a spend warning.
  Ticket: SCRUM-34 | Owner: Reading | Status: SCRUM-34 is still To Do in Jira (confirm what is done)

- **Lambda handler and packaging**: the handler is `services/pipeline/src/pipeline/lambda_handler.py`. It is packaged as a container image with   `Dockerfile.lambda` and `requirements-lambda.txt` at the repo root.
  Ticket: SCRUM-35 | Owner: Priya | Status: implementation completed and pushed to `feature/SCRUM-35-lambda-handler`; shared configuration loader added in `core/settings.py`. The implementation was subsequently used in the SCRUM-36 deployment.

- **ECR repository `fall-practicum-py-team1`**: stores Docker container images used by the project's Lambda functions. The repository already existed and was reused for SCRUM-36. Sid handled the Docker image build, tagging and push to ECR for the ingestion Lambda.
  Ticket: none | Owner: sid  | Status: existing repository reused successfully for the SCRUM-36 deployment.

- **Ingest Lambda Deployed**: `city-air-tracker-ingest-lambda` runs extraction, Raw loading and Gold transformation from a Docker container image.
  Ticket: SCRUM-36 | Owner: Sid | Status: successfully deployed and manually tested in AWS us-east-2 on December 6, 2026. Container image: `674576982056.dkr.ecr.us-east-2.amazonaws.com/fall-practicum-py-team1:ingest-2ce9e88`. Two successful manual executions verified the pipeline. SCRUM-36 has subsequently been merged into main.

- **IAM execution role `city-air-tracker-ingest-lambda-role`**: dedicated execution role for the container-based ingest Lambda. It has the AWS-managed `AWSLambdaBasicExecutionRole` policy for CloudWatch logging and the inline policy `CityAirTrackerReadIngestParameters` for retrieving the three ingestion parameters from SSM.
Ticket: SCRUM-36 | Owner: Natalia | Deployment configuration: Sid | Status: configured and verified through successful Lambda executions. The role separates the container-based ingestion Lambda's permissions from the original ZIP-based Lambda's execution role. The SSM policy grants access to the required ingestion parameters.

- **EventBridge schedule and CloudWatch logs**: EventBridge provides scheduled invocation of the ingest Lambda, while CloudWatch retains execution logs.
  Ticket: SCRUM-40 | Owner: Natalia | Status: implementation completed and in review in Jira. Automatic invocation verification remains to be confirmed.

- **A basic CloudWatch alarm**: alerts the team when the Lambda reports errors.
  Ticket: SCRUM-39 | Owner: unassigned | Status: To Do in Jira

- **LLM enrichment as a second Lambda**: (existing function `city-air-tracker-lambda`, which appears to be this one, confirm): runs LLM enrichment. Zip package, Python 3.12, handler `lambda_function.lambda_handler`, 1024 MB memory, 15 minute timeout, its own role, and environment variables named OPENAI_API_KEY, OPENAI_MODEL, SUPABASE_KEY and SUPABASE_URL.
  Ticket: SCRUM-38 | Owner: Natalia | Status: in review in Jira; the function exists, details to confirm

- **GitHub Actions workflow**: deploys on merge to main.
  Ticket: not assigned | Owner: TBD | Status: not started

### Configured Lambda permissions (least privilege review recommended)

- `logs`: CloudWatch logging through the AWS-managed `AWSLambdaBasicExecutionRole` policy.
- `ssm:GetParameter`: read access to the three ingestion parameters under `/city-air-tracker/ingest/`.
- `kms:Decrypt`: required only if the SecureString parameters use a customer-managed KMS key. Confirm the encryption key configuration.
- No additional permissions should be granted unless required by the ingestion pipeline.



## 2. Configuration and secrets

Plan (SCRUM-35, completed and pushed): one shared configuration function, `load_configuration()` in `core/settings.py`. Locally it loads the `.env` file. In AWS Lambda it reads Lambda environment variables and retrieves secrets from SSM Parameter Store. The Lambda handler calls the configuration loader before starting the pipeline.

Each line: variable name, whether it's secret, where it lives, whether it can be committed.

- **OPENWEATHER_API_KEY**: secret | lives in: AWS SSM Parameter Store at `/city-air-tracker/ingest/OPENWEATHER_API_KEY`| commit: never

- **SUPABASE_URL**: not secret, but keep out of code | lives in: Lambda environment variable | commit: never

- **SUPABASE_KEY**: secret | lives in: AWS SSM Parameter Store at `/city-air-tracker/ingest/SUPABASE_KEY` | commit: never

- **SUPABASE_DB_HOST**: not secret, but keep out of code | lives in: Lambda environment variable  | commit: never

- **SUPABASE_DB_PORT**: not secret | lives in: Lambda environment variable; set explicitly for the Supabase Transaction Pooler  | commit: only the default

- **SUPABASE_DB_NAME**: not secret, but keep out of code | lives in: Lambda environment variable | commit: never

- **SUPABASE_DB_USER**: not secret, but keep out of code | lives in:Lambda environment variable | commit: never

- **SUPABASE_DB_PASSWORD**: secret | lives in: AWS SSM Parameter Store at `/city-air-tracker/ingest/SUPABASE_DB_PASSWORD` | commit: never

The Lambda environment variables used to identify SSM parameter paths are:

- `SUPABASE_DB_PASSWORD_SSM`
- `SUPABASE_KEY_SSM`
- `OPENWEATHER_API_KEY_SSM`

These variables contain parameter paths, not secret values. The shared configuration loader retrieves the corresponding SecureString values from SSM and makes them available to the existing pipeline code.

The three SSM SecureString parameters have been created in AWS and successfully retrieved by the deployed ingest Lambda. The Lambda execution role has the required SSM read permissions.

Not needed by the ingest Lambda: OPENAI_API_KEY and OPENAI_MODEL (enrichment Lambda only).

The extract stage also writes a run record to Supabase (`log_run.py`), so Supabase credentials are needed from the first stage, not only at load time.

**What is safe to commit:** variable names, and non-sensitive defaults such as the DB port. The `.env` file is git-ignored and is never committed.

## 3. How local and cloud runs differ

**Configuration**
- Local: a `.env` file, git-ignored, one per developer. The shared `load_configuration()` function in `core/settings.py` loads it when the pipeline runs locally.
- Cloud: the same function reads the Lambda environment variables and retrieves the three secrets from AWS SSM Parameter Store. Lambda mode is selected through `AWS_LAMBDA_FUNCTION_NAME`, unless `APP_CONFIG_SOURCE` explicitly overrides it.

**How it starts**
- Local: `run_pipeline.py` in `services/pipeline` (calls `pipeline.cli`)
- Cloud: `lambda_handler`, invoked manually through AWS CLI. EventBridge scheduling is tracked separately under SCRUM-40 and is currently in review. Manual Lambda invocation has been verified successfully. Automatic EventBridge-triggered execution must be verified separately before considering scheduled ingestion fully operational. The handler is set by the Dockerfile as `pipeline.lambda_handler.lambda_handler`.
- Manual AWS Lambda invocation : The deployed ingestion Lambda can be invoked manually using the AWS CLI:
  aws lambda invoke `
  --function-name city-air-tracker-ingest-lambda `
  --region us-east-2 `
  --cli-binary-format raw-in-base64-out `
  --payload '{}' `
  response.json


**Libraries**
- Local: the full `requirements.txt` (17 libraries)
- Cloud: a container image built from `Dockerfile.lambda` (AWS Lambda Python 3.12 base image) with `requirements-lambda.txt`: requests, python-dotenv, psycopg[binary], numpy, pandas, supabase

**Logs**
- Local: terminal
- Cloud: CloudWatch

**Locations file**
- Local: read from disk
- Cloud: inside the image at `pipeline/extract/locations.json`, because the Dockerfile copies all of `services/pipeline/src`. The code finds the file relative to its own location (`Path(__file__).parent`), so no path setting is needed.

### Packaging:  container image (Priya's approach)
Build from the repo root (Windows PowerShell or Mac Terminal, same command, one line). Docker Desktop must be running:

`docker build -f Dockerfile.lambda --platform linux/amd64 --provenance=false -t city-air-tracker-ingest .`
- `--platform linux/amd64` matches the Lambda architecture x86_64. This matters on Apple Silicon Macs, which would otherwise build for arm64.
- `--provenance=false` stops newer Docker versions from adding extra metadata that Lambda can reject.
- Quick check that the code loads in the image (no secrets needed):
  `docker run --rm --entrypoint python city-air-tracker-ingest -c "import pipeline.lambda_handler; print('imports ok')"`
- Pushing to ECR requires AWS CLI authentication to the team account and permission to push. For SCRUM-36, the image was pushed to `674576982056.dkr.ecr.us-east-2.amazonaws.com/fall-practicum-py-team1:ingest-2ce9e88`. The Lambda function was deployed using this image with package type Container image and architecture x86_64.
- Rebuild and push again after any change to the handler or other code, because the code is copied into the image.


### Packaging: zip (alternative, not the chosen route)

A zip also works as a fallback. Install the libraries with Linux options so they run on Lambda (`pip install -r <requirements file> --target build --platform manylinux2014_x86_64 --python-version 3.12 --implementation cp --only-binary=:all: --upgrade`), copy the contents of `src` (not the folder itself) into `build` so `core/` and `pipeline/` sit at the top, and zip it with Python (`shutil.make_archive`) rather than PowerShell's `Compress-Archive`, which can write backslash paths that break on Lambda. A zip over 50 MB must be uploaded through S3. The Python version must match the function's runtime.

### Lambda runtime configuration (deployed)

Package type: Container image
Function name: city-air-tracker-ingest-lambda
Python version: 3.12
Architecture: x86_64
AWS region: us-east-2 (Ohio)
Memory: 1024 MB
Timeout: 900 seconds (15 minutes)
Container image: 674576982056.dkr.ecr.us-east-2.amazonaws.com/fall-practicum-py-team1:ingest-2ce9e88
Execution role: city-air-tracker-ingest-lambda-role

The deployed configuration was manually tested successfully. An observed execution took approximately 73 seconds and used a maximum of 644 MB of memory.
These settings may be adjusted following future performance testing.


## 4. Known issues and open questions

- **SSM vs Secrets Manager:** SCRUM-35 uses AWS SSM Parameter Store for the ingest Lambda secrets. Three SecureString parameters have been configured and successfully retrieved by the deployed Lambda. The existing Secrets Manager secret production/supabase/database was created under SCRUM-34. Confirm with the team whether it is still needed by other project components.

- **Configuration locations:** OPENWEATHER_API_KEY, SUPABASE_KEY and SUPABASE_DB_PASSWORD are stored as SecureString parameters in AWS SSM Parameter Store. SUPABASE_URL, SUPABASE_DB_HOST, SUPABASE_DB_PORT, SUPABASE_DB_NAME and SUPABASE_DB_USER are supplied through Lambda environment variables. The three SSM parameters have been configured and the deployed Lambda has successfully retrieved them.


- **Shared configuration function (SCRUM-35, completed):** Priya implemented load_configuration() in core/settings.py. It supports local .env loading and AWS SSM Parameter Store retrieval. The Lambda handler loads configuration before starting the pipeline. The updated implementation was included in the SCRUM-36 deployment and has subsequently been merged into the repository's main branch. It was included in the Docker container image and successfully tested through two manual AWS Lambda executions.

- **Coordinate mismatch (resolved by Priya):** raw records now use the configured coordinates from `locations.json`, not the ones OpenWeather returns. The Supabase `locations` table must match `locations.json` exactly, or the transform step fails, so anyone who edits one must edit the other. Six old test rows were deleted from `air_pollution_raw`.

- **Deployment access (as of 2026-12-06):** the ingest Lambda `city-air-tracker-ingest-lambda` was successfully deployed to AWS region `us-east-2` using a Docker container image stored in the ECR repository `fall-practicum-py-team1`.

Deployment verification completed:

- AWS CLI access and ECR image push.
- Lambda container deployment.
- Dedicated IAM execution role and SSM read permissions.
- Three SSM SecureString parameters configured.
- Two successful manual Lambda executions.
- Supabase Raw and Gold pipeline loading verified.
- CloudWatch logging verified.
- SCRUM-36 deployment changes successfully merged into `main`.

The Lambda execution role is `city-air-tracker-ingest-lambda-role`. Its inline policy is `CityAirTrackerReadIngestParameters`.


- **Credentials sharing:** credentials were shared in a team document during development. Rotate any credentials exposed during development, including API keys and database passwords. Store active credentials securely in AWS SSM Parameter Store and never commit secret values to this repository or include them in pull requests.

- **Test data in the shared database:** a successful ingestion Lambda run writes to the shared Supabase tables (`air_pollution_raw` and `air_pollution_gold`). Coordinate with the team before testing against the shared database and record execution times so test data can be identified. The deployed Lambda has completed two successful manual executions. The latest observed execution processed 51 extracted records and successfully submitted transformed records to Gold. Independent SQL verification of Raw and Gold records remains a useful additional validation step. Avoid introducing test data that could affect subsequent pipeline runs.

- **CloudWatch logging:** Lambda execution logs have been verified in `/aws/lambda/city-air-tracker-ingest-lambda`. START, END and REPORT entries were observed. Review application-level INFO logging if additional diagnostic detail is needed.

- **Local developer documentation:** The README does not yet document how to run the pipeline locally. Adding local setup instructions remains a documentation improvement.

- **Git ignore rules:**  Confirm that generated deployment ZIP files and local AWS test outputs are excluded from Git. Review whether `*.zip` should be added to `.gitignore` to prevent accidental commits of deployment packages. The `.env.*` rule also ignores `.env.example`; add `!.env.example` if the project needs a committed example configuration file.
- Sprint 4 ended 2026-11-25, and these tickets are still listed in Sprint 4 in Jira. Confirm how unfinished tickets carry over.

- **Other Sprint 4 tickets in review** (SCRUM-8 API cache, SCRUM-27 orchestrated flow, SCRUM-29 ML classifier): the current Lambda handler does not call them. Confirm whether any of them should be part of the deployed pipeline.