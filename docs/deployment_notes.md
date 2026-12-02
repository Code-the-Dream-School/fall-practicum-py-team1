# Deployment notes and runtime configuration

**AWS region:** us-east-2 (Ohio)
*Last updated: 2026-12-01*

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
  Ticket: SCRUM-35 | Owner: Priya | Status: in progress (config loading changes planned, see Section 4)

- **ECR repository `fall-practicum-py-team1`**: stores container images for Lambda. It exists and is empty.
  Ticket: none | Owner: TBD (confirm) | Status: which repository and tag the ingest image uses is TBD

- **Ingest Lambda Deployed**: (planned name `city-air-tracker-ingest`): runs extract, load_raw and transform from the container image.
  Ticket: SCRUM-36 | Owner: Sid | Status: image built locally, not pushed to ECR; function not created (waiting on ECR access and on SCRUM-35 changes)

- **IAM execution role `city-air-tracker-ingest-lambda-role`**: the role the ingest Lambda runs as. It has the AWS-managed AWSLambdaBasicExecutionRole policy (CloudWatch logging) and a Lambda service trust relationship. It cannot read secrets yet.
Ticket: SCRUM-36 | Owner: Natalia (created) | Status: created; read access to the pipeline's config to be added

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

Plan (SCRUM-35, in progress, agreed in the team thread): one shared configuration function. Locally it loads the `.env` file. In Lambda it reads the Lambda environment variables and gets secrets from SSM Parameter Store. Each entry point calls it once before starting the pipeline. The exact split between environment variables and SSM, and the parameter names, are TBD.

Each line: variable name, whether it's secret, where it lives, whether it can be committed.

- **OPENWEATHER_API_KEY**: secret | lives in: TBD (not in the AWS secret) | commit: never
- **SUPABASE_URL**: not secret, but keep out of code | lives in: TBD (the enrichment Lambda holds it as an environment variable) | commit: never
- **SUPABASE_KEY**: secret | lives in: TBD (the enrichment Lambda holds it as an environment variable) | commit: never
- **SUPABASE_DB_HOST**: not secret, but keep out of code | lives in: currently in Secrets Manager key `host`  | commit: never
- **SUPABASE_DB_PORT**: not secret | lives in:  currently in Secrets Manager key `port`. The code's default is 5432, but the team uses the  Supabase Transaction Pooler, which uses a different port, so set it explicitly  | commit: only the default
- **SUPABASE_DB_NAME**: not secret, but keep out of code | lives in:  currently in Secrets Manager key `database` | commit: never
- **SUPABASE_DB_USER**: not secret, but keep out of code | lives in: currently in Secrets Manager key `user` | commit: never
- **SUPABASE_DB_PASSWORD**: secret | lives in: currently in Secrets Manager key `password` | commit: never

The secret's key names differ from the variable names the code reads, so the handler must map them (for example `host` to SUPABASE_DB_HOST).

Not needed by the ingest Lambda: OPENAI_API_KEY and OPENAI_MODEL (enrichment Lambda only).

The extract stage also writes a run record to Supabase (`log_run.py`), so Supabase credentials are needed from the first stage, not only at load time.

**What is safe to commit:** variable names, and non-sensitive defaults such as the DB port. The `.env` file is git-ignored and is never committed.

## 3. How local and cloud runs differ

**Configuration**
- Local: a `.env` file, git-ignored, one per developer. The shared configuration function loads it when the pipeline runs locally.
- Cloud: the same function reads the Lambda environment variables and SSM Parameter Store when it runs in Lambda.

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
- Timeout: the default is 3 seconds, which is too short for an API call plus database writes. The enrichment Lambda uses 15 minutes (the maximum).
- Memory: TBD. The enrichment Lambda uses 1024 MB, and pandas is memory heavy.

## 4. Known issues and open questions

- **SSM vs Secrets Manager:** the ticket and the handler plan say SSM Parameter Store, but the database secret was created in Secrets Manager. The team needs to choose one, agree on the parameter names, and decide who creates the values.

- **Where do OPENWEATHER_API_KEY, SUPABASE_URL and SUPABASE_KEY live?** They are not in the AWS secret.

- **Shared configuration function (SCRUM-35, in progress):** the team agreed on one function that loads `.env` locally and reads Lambda environment variables and SSM in Lambda. Every entry point calls it once before starting the pipeline, so scripts that need `.env` (the local runner, the dashboard, seed_locations) must call it too. The ingest image must be rebuilt after these changes land, including the `extract.py` change below.

- **Coordinate mismatch (resolved by Priya):** raw records now use the configured coordinates from `locations.json`, not the ones OpenWeather returns. The Supabase `locations` table must match `locations.json` exactly, or the transform step fails, so anyone who edits one must edit the other. Six old test rows were deleted from `air_pollution_raw`.

- **Deployment access (as of <2026-12-01>):** the first attempt to create the function failed with `iam:CreateRole` not authorized. Natalia then created the logging-only execution role `city-air-tracker-ingest-lambda-role`, and creating a function with "Use an existing role" now works. Still blocked: the container image cannot be pushed to ECR, because the AWS CLI login for the team account is not set up (saved keys are rejected, the IAM user's access-key page is denied, and CloudShell is not permitted). 
The team is deciding between
 (A) a CLI login plus ECR push permission for the developer. 
 (B) someone with push access pushing the image.
 (C) deploying the ingest function as a zip, like the enrichment function. 
 The role will also need read access to the pipeline's SSM parameters once the parameter names are agreed.

- **Credentials sharing:** real credentials are stored in a shared team document. The mentor should decide whether to move them and rotate the password and keys. Never copy values into this repo or into pull requests.

- **Test data in the shared database:** a Lambda test run writes to the shared Supabase tables (`air_pollution_raw` and `air_pollution_gold`), and a bad raw row can break later runs. Tell the team before a test run and note the time so test rows can be found.
- `logging.basicConfig` may hide INFO logs in Lambda. Check after the first run.
- The README does not document how to run the pipeline locally.
- `.gitignore` has no `*.zip` rule, so a zip could be committed by accident. `.env.*` is ignored, which would also hide a `.env.example` file unless an exception (`!.env.example`) is added.
- Sprint 4 ended 2026-11-25, and these tickets are still listed in Sprint 4 in Jira. Confirm how unfinished tickets carry over.

- **Other Sprint 4 tickets in review** (SCRUM-8 API cache, SCRUM-27 orchestrated flow, SCRUM-29 ML classifier): the current Lambda handler does not call them. Confirm whether any of them should be part of the deployed pipeline.