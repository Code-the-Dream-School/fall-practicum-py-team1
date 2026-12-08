# Sprint 5 – AWS Cost and Teardown Review

**Project:** City Air Tracker  
**Review date:** December 7, 2026  
**AWS account:** 674576982056  
**Project region:** us-east-2

## 1. Objective

Review the AWS resources created for the City Air Tracker project, understand the current spending, verify budget safeguards, and identify resources that can be retained or cleaned up after the final demo.

No AWS resources were deleted, stopped, or modified during this review. Teardown is deferred until after the final demo and team/mentor approval.

## 2. AWS resource inventory

The following project-related resources were identified in `us-east-2`.

| Resource | Current status | Recommendation |
|---|---|---|
| `city-air-tracker-ingest-lambda` | Active; container image deployment; 1024 MB memory; 900-second timeout | Retain for demo |
| `city-air-tracker-lambda` | Active; Python 3.12 ZIP deployment; 1024 MB memory; 900-second timeout | Retain for demo |
| `city-air-tracker-enrichment-schedule` | Enabled; runs daily; invokes enrichment Lambda | Retain until demo; disable after approval if no longer needed |
| ECR repository `fall-practicum-py-team1` | One image; approximately 263 MiB | Retain while ingestion Lambda is needed |
| `/aws/lambda/city-air-tracker-ingest-lambda` | CloudWatch log group; no retention period configured | Consider setting 30-day retention after demo |
| `/aws/lambda/city-air-tracker-lambda` | CloudWatch log group; no retention period configured | Consider setting 30-day retention after demo |
| Three SSM parameters | SecureString parameters for OpenWeather and Supabase credentials | Retain until deployment is retired |
| `city-air-tracker-ingest-lambda-role` | IAM role for ingestion Lambda | Retain while function is active |
| `city-air-tracker-lambda-role-rqupijmi` | IAM role for enrichment Lambda | Retain while function is active |
| `city-air-tracker-enrichment-scheduler-role` | IAM role used by EventBridge Scheduler | Retain while schedule is enabled |

### SSM parameters identified

- `/city-air-tracker/ingest/OPENWEATHER_API_KEY`
- `/city-air-tracker/ingest/SUPABASE_DB_PASSWORD`
- `/city-air-tracker/ingest/SUPABASE_KEY`

All three are `SecureString` parameters. Their values were not retrieved or exposed during this review.

### Additional resource checks

- No CloudWatch metric alarms were returned in `us-east-2`.
- No EventBridge rules were returned in `us-east-2`.
- One EventBridge Scheduler schedule was found and is enabled.
- No Lambda event source mappings were found for the two functions.
- Both Lambda functions have no resource-based policy attached.
- Three project-related IAM roles were identified.
- SNS topic inventory could not be verified because the current IAM user does not have `sns:ListTopics` permission. Mentor/team confirmation is needed.

## 3. Budget and spending review

### AWS Budget

The existing budget was verified:

- **Budget name:** `5-Dollar-Daily-Budget`
- **Budget limit:** $5 USD per day
- **Budget type:** Cost
- **Actual spend shown by Budget:** $0.00
- **Budget health:** HEALTHY

### Budget notification

One actual-spend notification was found:

- Comparison: GREATER_THAN
- Threshold: 100%
- Notification state: OK
- Subscribers: Two email subscribers

The notification is configured to alert when actual spending exceeds the $5 daily budget limit.

### Cost Explorer

Cost Explorer was queried for November 16 through December 6, 2026, using daily UnblendedCost.

- Most daily values were $0.
- A few days showed extremely small negative amounts.
- Recent daily values were marked as estimated and may change.

**Conclusion:** The reported net unblended costs were approximately $0 for the reviewed period. Small negative values may reflect credits, refunds, or billing adjustments. Recent estimates are not final.

## 4. Teardown recommendations

The following cleanup actions are recommended after the demo has been recorded or presented and the team has approved teardown.

| Resource | Recommended action after demo |
|---|---|
| EventBridge Scheduler | Disable the daily schedule if recurring execution is no longer required |
| Ingestion Lambda | Delete only if the team has decided to retire the deployment |
| Enrichment Lambda | Delete only if no longer required |
| ECR repository and image | Remove after confirming no deployed Lambda depends on the image |
| CloudWatch log groups | Retain useful logs, then consider a 30-day retention policy or deletion after approval |
| SSM parameters | Delete only after the corresponding deployments are retired |
| IAM roles and policies | Review dependencies and remove unused roles/policies after their associated resources are retired |

**Important:** The ingestion Lambda currently references an image in the ECR repository. The repository/image must not be deleted while that Lambda is still needed.

The enrichment schedule currently invokes the enrichment Lambda daily. Disabling the schedule should be coordinated with the team.

No teardown actions have been performed.

## 5. Redeployment considerations

If the team wants to recreate the deployment later:

1. Review the project's AWS deployment documentation and the Lambda packaging instructions.
2. Build the ingestion Lambda container image using the documented Docker build process.
3. Push the image to the ECR repository in `us-east-2`.
4. Configure the required Lambda environment variables and SSM parameter references.
5. Ensure the Lambda execution roles have the required permissions for SSM, KMS, CloudWatch Logs, and the relevant services.
6. Deploy the ingestion and enrichment Lambda functions.
7. Recreate or enable the EventBridge Scheduler schedule after confirming the correct target and execution role.
8. Run a test invocation and verify CloudWatch logs and database updates.

The exact deployment commands and configuration should follow the team's existing deployment documentation rather than relying on this summary alone.

## 6. Final observations

- The project-related AWS resources identified in this review are still active or retained.
- The budget and notification configuration are in place.
- Cost Explorer reports approximately zero net unblended costs for the reviewed period.
- CloudWatch logs are available, but no metric alarms were identified.
- The daily enrichment schedule remains enabled.
- SNS inventory remains unverified due to insufficient permissions.
- No AWS resources were removed or modified during this review.

**Final recommendation:** Keep the resources required for the final demo. After the demo, coordinate with the team and mentor to disable the schedule and perform an approved cleanup of unused resources. Verify that no remaining deployment depends on any resource before deleting it.