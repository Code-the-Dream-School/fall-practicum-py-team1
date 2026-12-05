# AWS EventBridge Schedule and CloudWatch Logs

## Overview

The City Air Tracker project uses Amazon EventBridge Scheduler to trigger the Lambda function automatically on a recurring daily schedule. CloudWatch Logs is used to monitor Lambda execution and troubleshoot failures.

## AWS Configuration

| Resource                 | Configuration                                |
| ------------------------ | -------------------------------------------- |
| AWS Region               | `us-east-2` (Ohio)                           |
| EventBridge schedule     | `city-air-tracker-enrichment-schedule`       |
| Schedule status          | Enabled                                      |
| Schedule expression      | `rate(1 day)`                                |
| Time zone                | `America/Los_Angeles`                        |
| Target Lambda            | `city-air-tracker-lambda`                    |
| Target payload           | `{}`                                         |
| Scheduler execution role | `city-air-tracker-enrichment-scheduler-role` |
| Retry configuration      | None configured                              |
| Dead-letter queue        | None configured                              |

The schedule triggers the Lambda independently of a laptop or manual invocation.

## Lambda Invocation Permissions

EventBridge Scheduler uses the execution role `city-air-tracker-enrichment-scheduler-role` to invoke the target Lambda.

The Lambda's execution role is separate from the Scheduler execution role. The Lambda execution role provides the permissions required by the function during execution.

## CloudWatch Logs

The Lambda's CloudWatch log group is:

`/aws/lambda/city-air-tracker-lambda`

Lambda execution logs are available in CloudWatch Logs in the AWS region `us-east-2`.

### How to Check Logs

1. Open AWS Console.
2. Select region **US East (Ohio) — us-east-2**.
3. Open CloudWatch.
4. Select **Logs → Log groups**.
5. Open `/aws/lambda/city-air-tracker-lambda`.
6. Open the latest log stream.
7. Review the execution messages, processing results, and any errors.

### Successful Execution

A successful Lambda execution should show:

- Lambda invocation started.
- Enrichment processing completed.
- Processing counts, including successful, skipped, and failed records.
- Lambda invocation completed without an unhandled exception.

### Failed Execution

A failed execution may contain:

- Configuration or missing environment variable errors.
- Database connection or Supabase errors.
- OpenAI API errors.
- Timeout errors.
- Dependency or import errors.

Review the relevant log stream to identify the failure.

## Execution Verification

The Lambda was manually tested in AWS and successfully processed enrichment records.

The successful test processed 25 records, with 0 failures and 7 skipped records.

The EventBridge schedule is enabled and configured to invoke the Lambda daily. Automatic scheduled invocation should be verified separately by reviewing CloudWatch logs after a scheduled execution.

## Manual vs. Scheduled Execution

Both manual and scheduled invocations execute the same Lambda handler and enrichment logic.

- **Manual invocation:** Initiated from the AWS Lambda console or another authorized caller.
- **Scheduled invocation:** Initiated automatically by EventBridge Scheduler according to the configured schedule. The Lambda does not require a laptop to be running.

## Managing the Schedule

### To pause the schedule

1. Open Amazon EventBridge Scheduler in AWS Console.
2. Select **Schedules**.
3. Open `city-air-tracker-enrichment-schedule`.
4. Disable the schedule.

To resume automatic execution, enable the schedule again.

### To remove the schedule

Select the schedule in EventBridge Scheduler and delete it. Deleting the schedule stops future automatic invocations but does not delete the Lambda function.

## Notes

- The schedule uses `rate(1 day)`, which represents a recurring 24-hour interval rather than a fixed local clock time.
- The schedule is enabled.
- The enrichment Lambda retains its record-selection and idempotency behavior, preventing successful records from being unnecessarily enriched again.
- The schedule is configured without retries or a dead-letter queue.
