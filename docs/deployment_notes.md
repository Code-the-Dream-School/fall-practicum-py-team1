# Deployment notes and runtime configuration

**AWS region:** us-east-2 (Ohio)
*Last updated: 2026-12-03*

> Rule for this doc: list secret and variable **names** only. Never paste a value.

## 1. AWS resources created and what each does

- **Secrets Manager secret `production/supabase/database`**: holds the Supabase database connection details under the keys `host`, `port`, `database`, `user` and `password`.
  Ticket: SCRUM-34 | Owner: Reading | Status: created. The handler does not read it today,
   and the plan is to read secrets from SSM (see Section 4).

- **SSM Parameter Store parameters**: the planned home for secrets read by the Lambda handler.
  Ticket: SCRUM-34 (the ticket asks for secrets in SSM) | Owner: Reading (per the ticket, confirm) | Status: no parameters confirmed yet; SCRUM-34 is still To Do in Jira; names TBD

- **IAM user/role (limited) and Budgets alert**: day-to-day access without root, and a spend warning.
  Ticket: SCRUM-34 | Owner: Reading | Status: SCRUM-34 is still To Do in Jira (confirm what is done)

- **Lambda handler and packaging**: the handler is `services/pipeline/src/pipeline/lambda_handler.py`. It is packaged as a container image with   `Dockerfile.lambda` and `requirements-lambda.txt` at the repo root.
  Ticket: SCRUM-35 | Owner: Priya | Status: implementation completed and pushed to `feature/SCRUM-35-lambda-handler`; shared configuration loader added in `core/settings.py`.

- **ECR repository `fall-practicum-py-team1`**: stores container images for Lambda. The team has been using this repository
  Ticket: none | Owner: TBD (confirm) | Status: implementation completed and pushed to `feature/SCRUM-35-lambda-handler`; shared configuration loader added in `core/settings.py`. A small `os.getenv` issue was identified during review, and Priya confirmed the correction and will push an update.

- **Ingest Lambda Deployed**: (planned name `city-air-tracker-ingest`): runs extract, load_raw and transform from the container image.
  Ticket: SCRUM-36 | Owner: Sid | Status: deployment documentation updated; Priya's SCRUM-35 configuration changes merged locally into the SCRUM-36 branch; Docker image rebuild and AWS deployment are pending configuration verification and ECR access

- **IAM execution role `city-air-tracker-ingest-lambda-role`**: the role the ingest Lambda runs as. It has the AWS-managed AWSLambdaBasicExecutionRole policy (CloudWatch logging) and a Lambda service trust relationship.
Ticket: SCRUM-36 | Owner: Natalia (created) | Status: created; SSM read access for `/city-air-tracker/ingest/*` still needs to be added and verified.

- **EventBridge schedule and CloudWatch logs**: runs the Lambda on a schedule and keeps logs of each run.
  Ticket: SCRUM-40 | Owner: Natalia | Status: in progress in Jira; it depends on the ingest Lambda being deployed (confirm what is being scheduled)

- **A basic CloudWatch alarm**: alerts the team when the Lambda reports errors.
  Ticket: SCRUM-39 | Owner: unassigned | Status: To Do in Jira

- **LLM enrichment as a second Lambda**: (existing function `city-air-tracker-lambda`, which appears to be this one, confirm): runs LLM enrichment. Zip package, Python 3.12, handler `lambda_function.lambda_handler`, 1024 MB memory, 15 minute timeout, its own role, and environment variables named OPENAI_API_KEY, OPENAI_MODEL, SUPABASE_KEY and SUPABASE_URL.
  Ticket: SCRUM-38 | Owner: Natalia | Status: in review in Jira; the function exists, details to confirm

- **GitHub Actions workflow**: deploys on merge to main.
  Ticket: not assigned | Owner: TBD | Status: not started

### Planned Lambda permissions (least privilege, confirm at deploy)

- Write logs to CloudWatch (the basic Lambda execution permission)
- Read only this pipeline's secrets: `ssm:GetParameter` on the pipeline's SSM parameter path (plus decrypt access if the parameters use a custom key). If the team chooses Secrets Manager instead: `secretsmanager:GetSecretValue` on `production/supabase/database-*` (the `-*` is needed because AWS adds a random suffix to the ARN).
- Nothing else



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

The three SSM parameters are agreed names but their creation and access permissions are not yet confirmed.

Not needed by the ingest Lambda: OPENAI_API_KEY and OPENAI_MODEL (enrichment Lambda only).

The extract stage also writes a run record to Supabase (`log_run.py`), so Supabase credentials are needed from the first stage, not only at load time.

**What is safe to commit:** variable names, and non-sensitive defaults such as the DB port. The `.env` file is git-ignored and is never committed.

## 3. How local and cloud runs differ

**Configuration**
- Local: a `.env` file, git-ignored, one per developer. The shared `load_configuration()` function in `core/settings.py` loads it when the pipeline runs locally.
- Cloud: the same function reads the Lambda environment variables and retrieves the three secrets from AWS SSM Parameter Store. Lambda mode is selected through `AWS_LAMBDA_FUNCTION_NAME`, unless `APP_CONFIG_SOURCE` explicitly overrides it.

**How it starts**
- Local: `run_pipeline.py` in `services/pipeline` (calls `pipeline.cli`)
- Cloud: `lambda_handler`, by manual invoke now and EventBridge later. The handler name is set by the Dockerfile as `pipeline.lambda_handler.lambda_handler`.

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
- Pushing to ECR needs the AWS CLI logged in to the team account and permission to push. Create the function from the pushed image with package type Container image and architecture x86_64.
- Rebuild and push again after any change to the handler or other code, because the code is copied into the image.


### Packaging: zip (alternative, not the chosen route)

A zip also works as a fallback. Install the libraries with Linux options so they run on Lambda (`pip install -r <requirements file> --target build --platform manylinux2014_x86_64 --python-version 3.12 --implementation cp --only-binary=:all: --upgrade`), copy the contents of `src` (not the folder itself) into `build` so `core/` and `pipeline/` sit at the top, and zip it with Python (`shutil.make_archive`) rather than PowerShell's `Compress-Archive`, which can write backslash paths that break on Lambda. A zip over 50 MB must be uploaded through S3. The Python version must match the function's runtime.

### Lambda settings to decide at deploy

- Runtime and Python version: 3.12 (from the base image), final confirmation with Priya
- Architecture: x86_64
- Timeout: proposed 5 minutes. The default is 3 seconds, which is too short for an API call plus database writes. The enrichment Lambda uses 15 minutes (the maximum). The proposed setting has not yet been validated in AWS.
- Memory: proposed 512 MB, to be adjusted after testing. The enrichment Lambda uses 1024 MB, and pandas is memory heavy.

## 4. Known issues and open questions

- **SSM vs Secrets Manager:** SCRUM-35 now uses AWS SSM Parameter Store for the ingest Lambda secrets. The three SSM parameter paths have been agreed with Priya. The existing Secrets Manager secret `production/supabase/database` was created under SCRUM-34, but whether it is still needed for other project components must be confirmed with the team. SSM parameter creation and Lambda role permissions are still pending.

- **Configuration locations:** `OPENWEATHER_API_KEY` and `SUPABASE_KEY` are planned to be retrieved from SSM Parameter Store. `SUPABASE_URL` is supplied through the Lambda environment variables. The three SSM parameter paths are agreed, but parameter creation and access permissions are still pending.

- **Shared configuration function (SCRUM-35, completed):** Priya implemented and pushed `load_configuration()` in `core/settings.py`. It supports local `.env` loading and AWS SSM Parameter Store retrieval. The Lambda handler loads configuration before starting the pipeline. The updated SCRUM-35 implementation has been merged into the local SCRUM-36 branch. The ingest Docker image still needs to be rebuilt and tested using the corrected configuration loader before deployment.

- **Coordinate mismatch (resolved by Priya):** raw records now use the configured coordinates from `locations.json`, not the ones OpenWeather returns. The Supabase `locations` table must match `locations.json` exactly, or the transform step fails, so anyone who edits one must edit the other. Six old test rows were deleted from `air_pollution_raw`.

- **Deployment access (as of 2026-12-03):** the ingest Lambda execution role `city-air-tracker-ingest-lambda-role` has been created with basic CloudWatch logging permissions. Deployment is still blocked by AWS access requirements. CLI login and ECR push permission are not confirmed for anyone yet. The team has been using the ECR repository `fall-practicum-py-team1`, according to Priya, but the image tag is still TBD.

  Remaining requirements:
  
  (A) Obtain AWS CLI login access and ECR push permission for the developer.
  (B) Have someone with push access push the image (Priya has not confirmed her own ECR permission yet).
  (C) Confirm whether ZIP deployment is an acceptable alternative.

  The Lambda execution role still needs `ssm:GetParameter` access to `/city-air-tracker/ingest/*`. The three SSM SecureString parameters also need to be created. The proposed timeout is 5 minutes and memory is 512 MB; both remain subject to AWS testing.

- **Credentials sharing:** real credentials are stored in a shared team document. The mentor should decide whether to move them and rotate the password and keys. Never copy values into this repo or into pull requests.

- **Test data in the shared database:** a successful ingestion Lambda run writes to the shared Supabase tables (`air_pollution_raw` and `air_pollution_gold`). A bad raw row can break later runs. Coordinate with the team before testing against the shared database and record the run time so test data can be identified. The initial local test extracted 51 records but failed during raw loading because `SUPABASE_DB_HOST` was missing. Priya subsequently reported two successful local Docker invocations with all pipeline stages completing. Sid's updated-code test and AWS deployment verification are still pending.
- `logging.basicConfig` may hide INFO logs in Lambda. Check after the first run.
- The README does not document how to run the pipeline locally.
- `.gitignore` has no `*.zip` rule, so a zip could be committed by accident. `.env.*` is ignored, which would also hide a `.env.example` file unless an exception (`!.env.example`) is added.
- Sprint 4 ended 2026-11-25, and these tickets are still listed in Sprint 4 in Jira. Confirm how unfinished tickets carry over.

- **Other Sprint 4 tickets in review** (SCRUM-8 API cache, SCRUM-27 orchestrated flow, SCRUM-29 ML classifier): the current Lambda handler does not call them. Confirm whether any of them should be part of the deployed pipeline.