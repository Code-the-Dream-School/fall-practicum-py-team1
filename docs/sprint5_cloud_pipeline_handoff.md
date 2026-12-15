# City Air Tracker: Sprint 5 Cloud Pipeline Handoff

## 1. Project Overview

City Air Tracker is a data pipeline that collects air quality data from the OpenWeather API, stores it in a PostgreSQL database hosted on Supabase, processes and enriches the data, and makes the results available for analysis and visualization.

The project evolved from a locally executed Python pipeline into a cloud-based architecture using AWS Lambda, Amazon EventBridge, and Amazon CloudWatch.

The goal of the cloud deployment was to automate pipeline execution, reduce dependency on a developer's local computer, and make the system easier to operate and monitor.

## 2. Before and After: Local Pipeline vs. Cloud Pipeline

### End of Sprint 3: Local Pipeline

At the end of Sprint 3, the pipeline ran primarily in a local development environment.

The workflow included:

1. Collecting air quality data from the OpenWeather API.
2. Loading raw data into Supabase PostgreSQL.
3. Transforming and processing the collected data.
4. Enriching air quality records using an OpenAI model.
5. Storing enriched results in the database.
6. Using the processed data for the project dashboard.

Pipeline execution depended on the local Python environment, installed dependencies, configuration variables, and manual execution or local orchestration.

### Sprint 5: Cloud Pipeline

By Sprint 5, the project had moved toward automated cloud execution using AWS.

The cloud architecture includes:

- AWS Lambda for serverless pipeline execution.
- A separate Lambda function for LLM enrichment.
- Amazon EventBridge for scheduled execution.
- Amazon CloudWatch for execution logs and monitoring.
- Supabase PostgreSQL as the persistent database.
- OpenWeather API as the air quality data source.
- OpenAI API for LLM-based enrichment.

The cloud deployment allows scheduled execution without requiring a developer's laptop to remain running.

## 3. What Changed and What Stayed the Same

### What Changed

Moving the pipeline to AWS required several modifications:

- Packaging Python dependencies for the AWS Lambda runtime.
- Configuring Lambda handlers and execution settings.
- Configuring environment variables and AWS permissions.
- Providing IAM roles for Lambda execution and scheduled invocation.
- Configuring EventBridge to trigger automated execution.
- Using CloudWatch logs to inspect execution and troubleshoot errors.
- Adjusting the execution workflow to work within Lambda timeout and resource limits.

### What Stayed the Same

The core business logic and purpose of the pipeline remained unchanged:

- OpenWeather remained the source of air quality data.
- Supabase PostgreSQL remained the persistent data store.
- Python continued to implement the pipeline logic.
- OpenAI continued to provide LLM-based enrichment.
- The enrichment process continued to use database records and store generated results.
- The dashboard continued to use processed project data.

## 4. Challenges, Surprises, and Solutions

The migration from local execution to AWS introduced several deployment challenges.

### Python Dependency Packaging

One challenge was packaging Python dependencies so that they could run correctly in the AWS Lambda environment.

The initial deployment packages were missing required dependencies, resulting in errors such as missing Supabase-related modules.

The issue was resolved by rebuilding the deployment package with the required dependencies and verifying the package in AWS.

### OpenAI API and Lambda Execution Timeout

Another challenge involved running LLM enrichment in AWS Lambda.

Although the OpenAI API integration was working correctly, processing a large number of database records caused the Lambda function to reach its maximum execution timeout of 15 minutes.

The issue was related to the amount of processing performed during a single Lambda invocation rather than an OpenAI API connectivity or authentication failure.

This highlighted the importance of controlling batch sizes, prioritizing records for enrichment, and managing execution time within Lambda resource limits.

### Lambda Configuration

The team had to configure Lambda runtime settings, execution roles, permissions, environment variables, and timeout limits.

For the LLM enrichment Lambda, the execution timeout was increased to accommodate batch processing.

### Database and API Configuration

The cloud functions needed access to the Supabase database and external API services. Configuration had to be supplied securely through Lambda environment variables or AWS-managed parameters, depending on the function.

### Scheduled Execution

EventBridge was configured to invoke the enrichment Lambda automatically, removing the need for manual daily execution.

### Lessons Learned

The team learned that successful local execution does not guarantee successful cloud deployment. Dependencies, permissions, runtime compatibility, configuration, and execution limits must all be considered when moving Python applications to AWS.

## 5. Cloud Costs and Free-Tier Considerations

The project uses AWS serverless services to minimize infrastructure costs.

The main AWS services include:

- AWS Lambda for serverless execution.
- Amazon EventBridge Scheduler for scheduled invocations.
- Amazon CloudWatch for execution logs and monitoring.
- AWS IAM for access control.

The project also uses external services:

- Supabase for PostgreSQL database hosting.
- OpenWeather for air quality data.
- OpenAI for LLM-based enrichment.

### Cost Management

The team limits infrastructure usage through:

- Scheduled rather than continuously running Lambda functions.
- Controlled Lambda execution frequency.
- Batch limits for LLM enrichment.
- Appropriate Lambda memory and timeout settings.
- Monitoring execution logs and AWS billing information.
- Avoiding unnecessary repeated API calls.

AWS usage must be checked against the applicable Free Tier or free-plan allowances. External API and database costs are subject to their respective providers' pricing policies.

Actual project costs should be verified in AWS Billing and Cost Management rather than assumed to be zero.

## 6. Current Capabilities and Limitations

### What the Project Can Do Today

The current project can:

- Collect air quality data from OpenWeather.
- Store raw and processed data in Supabase PostgreSQL.
- Transform and process air quality records.
- Generate LLM-based summaries, pollutant analysis, and recommendations.
- Store enrichment results in the database.
- Execute cloud-based processing using AWS Lambda.
- Schedule automated execution using EventBridge.
- Provide execution logs through CloudWatch.
- Make processed information available to the project dashboard.

### Unfinished Work and Out-of-Scope Items

The project has limitations and areas for future improvement.

Examples to verify with the team:

- Additional automated testing of cloud deployments.
- More comprehensive alerting and failure notifications.
- Further optimization of API usage and cloud costs.
- Expanded monitoring and operational dashboards.
- Additional scalability and performance testing.

Features not implemented should be clearly identified rather than presented as completed.

## 7. AWS Runtime and Deployment Configuration

### LLM Enrichment Lambda

#### Lambda Configuration

| Setting | Configuration |
|---|---|
| AWS Region | `us-east-2` |
| Lambda Function | `city-air-tracker-lambda` |
| Runtime | Python 3.12 |
| Architecture | x86_64 |
| Handler | `lambda_function.lambda_handler` |
| Memory | 1024 MB |
| Ephemeral Storage | 512 MB |
| Timeout | 15 minutes |
| Execution Role | `city-air-tracker-lambda-role-rqupijmi` |

#### Environment Variables

The LLM enrichment Lambda uses the following environment variables:

| Variable | Configuration |
|---|---|
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_KEY` | Stored securely in Lambda environment variables |
| `OPENAI_API_KEY` | Stored securely in Lambda environment variables |
| `OPENAI_MODEL` | `gpt-4o-mini` |

### Data Ingestion Lambda

#### Lambda Configuration

| Setting | Configuration |
|---|---|
| Lambda Function | `city-air-tracker-ingest-lambda` |
| Deployment Type | Container image |
| Architecture | `x86_64` |
| Runtime | Defined by container image |
| Handler | Defined by container image configuration |
| Memory | 1024 MB |
| Timeout | 15 minutes |
| Execution Role | `city-air-tracker-ingest-lambda-role` |

#### Environment Variables

| Variable | Configuration |
|---|---|
| `APP_CONFIG_SOURCE` | `aws` |
| `OPENWEATHER_API_KEY_SSM` | `/city-air-tracker/ingest/OPENWEATHER_API_KEY` |
| `SUPABASE_DB_HOST` | `aws-0-us-east-2.pooler.supabase.com` |
| `SUPABASE_DB_NAME` | `postgres` |
| `SUPABASE_DB_PASSWORD_SSM` | `/city-air-tracker/ingest/SUPABASE_DB_PASSWORD` |
| `SUPABASE_DB_PORT` | `5432` |
| `SUPABASE_DB_USER` | `postgres.mjsrptjlyqrvmiylnxhp` |
| `SUPABASE_KEY_SSM` | `/city-air-tracker/ingest/SUPABASE_KEY` |
| `SUPABASE_URL` | `https://mjsrptjlyqrvmiylnxhp.supabase.co` |

#### Configuration Notes

- `APP_CONFIG_SOURCE=aws` enables AWS-based configuration.
- API keys and database passwords are stored in AWS Systems Manager Parameter Store.
- Lambda environment variables reference SSM parameter paths instead of storing secret values directly.
- The Lambda uses Supabase PostgreSQL for data storage.

### EventBridge Schedule

| Setting | Configuration |
|---|---|
| Schedule Name | `city-air-tracker-enrichment-schedule` |
| Schedule Type | Rate-based |
| Expression | `rate(1 day)` |
| Time Zone | `America/Los_Angeles` |
| Target | `city-air-tracker-lambda` |
| State | Enabled |

The schedule uses a one-day rate expression to invoke the enrichment Lambda at regular 24-hour intervals. A fixed local wall-clock execution time would require a cron-based schedule.

### External Configuration

The Lambda function uses configuration variables for:

- Supabase URL
- Supabase API key
- OpenAI API key
- OpenAI model

Secrets must not be committed to the repository.

## 8. Runbook: Triggering and Verifying a Pipeline Run

### Prerequisites

Before running the pipeline, make sure:

- The AWS Lambda functions are deployed.
- Required environment variables or SSM parameters are configured.
- Lambda execution roles have the necessary permissions.
- Supabase and external API credentials are valid.
- The EventBridge schedule is enabled.

### Step 1: Trigger a Lambda Execution

1. Sign in to the AWS Management Console.
2. Open AWS Lambda.
3. Select the appropriate pipeline Lambda function.
4. Open the Test tab.
5. Create a test event using an empty JSON object if the handler supports it.
6. Select Test to invoke the function.

For scheduled execution, open Amazon EventBridge Scheduler and verify that the enrichment schedule is enabled.

### Step 2: Verify Lambda Execution

1. Open the Lambda function.
2. Select the Monitor tab.
3. Open CloudWatch Logs.
4. Select the latest log stream.
5. Review the execution messages.
6. Check for successful completion or error messages.

### Step 3: Verify Database Results

1. Open the Supabase project.
2. Navigate to the Table Editor.
3. Inspect the relevant tables.
4. Verify that new records or enrichment results were stored successfully.

For LLM enrichment, check the air_pollution_enrichment table.

### Step 4: View the Project Results

Open the City Air Tracker dashboard and verify that processed air quality information and enrichment results are available.

### Step 5: Troubleshooting

If execution fails:

- Check the Lambda execution logs in CloudWatch.
- Verify environment variables and API credentials.
- Check IAM permissions.
- Verify database connectivity.
- Check Lambda timeout and memory settings.
- Review missing dependency or import errors.

A successful walkthrough should demonstrate Lambda execution, successful database writes, and the availability of processed results.

## 9. Additional Technical Documentation

The following documents provide more detailed implementation information:

- [LLM Enrichment Lambda](llm_enrichment_lambda.md)
- [AWS EventBridge and CloudWatch](deployment/aws_eventbridge_cloudwatch.md)
