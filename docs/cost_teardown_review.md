# Sprint 5 – AWS Cost and Teardown Review

**Project:** City Air Tracker  
**Date:** December 12, 2026  
**AWS Region:** US East (Ohio) – `us-east-2`  
**Purpose:** Document the AWS resources used by the project, identify potential ongoing costs, and provide a safe teardown plan after the final demonstration.

---

## 1. Purpose

This document consolidates the AWS infrastructure and cost review for the City Air Tracker practicum.

The review includes:

- The Lambda-based data pipeline and its supporting AWS services.
- The EC2 instance used to host the Streamlit dashboard.
- Storage, networking, logging, secrets management, and IAM resources.
- Budget monitoring and Cost Explorer observations.
- Recommendations for reducing costs and safely shutting down unused resources.

**Important:** No AWS resources should be deleted or permanently modified until the final demonstration is complete and the team and mentors have agreed on the teardown plan.

## 2. AWS Infrastructure Inventory

The following resources have been identified from the team's AWS deployment and documentation.

### 2.1 Lambda functions

| Resource | Configuration / Purpose | Cost considerations |
|---|---|---|
| `city-air-tracker-ingest-lambda` | Container-image Lambda used for the ingestion pipeline. | Lambda requests, execution duration, and configured memory. |
| `city-air-tracker-lambda` | Older ZIP-based Python 3.12 Lambda used for enrichment. | Lambda requests, execution duration, and configured memory. |

The ingest Lambda was configured with a 900-second timeout and 1,024 MB memory. The enrichment Lambda was also observed with a 900-second timeout and 1,024 MB memory.

Lambda is billed based on usage rather than simply remaining deployed. However, associated resources such as logs and container images may continue to incur charges.

### 2.2 EventBridge Scheduler

| Resource | Configuration / Purpose | Cost considerations |
|---|---|---|
| `city-air-tracker-enrichment-schedule` | Enabled schedule with `rate(1 days)`, using America/Los_Angeles timezone. Targets the enrichment Lambda. | Scheduled invocations and related service usage. |

The schedule was observed as enabled during the earlier AWS review.

**Verification required:** Confirm whether any additional schedule triggers the ingest Lambda. The identified enrichment schedule should not be assumed to trigger ingestion.

### 2.3 Amazon ECR

| Resource | Configuration / Purpose | Cost considerations |
|---|---|---|
| `fall-practicum-py-team1` | Container image repository for the ingest Lambda. Image tag mutability is set to immutable. | Stored image size and storage duration. |

The repository contained the ingest image and a version-specific tag. Retaining unnecessary image versions can increase storage costs.

**Recommendation:** Keep the image required for the final deployment and remove obsolete images only after confirming they are no longer needed.

### 2.4 Amazon CloudWatch

CloudWatch is used to collect Lambda execution logs.

Identified log groups:

- Ingest Lambda log group.
- Enrichment Lambda log group.

CloudWatch costs can arise from:

- Log ingestion.
- Log storage.
- Retention duration.
- Additional monitoring features or alarms, if configured.

No CloudWatch metric alarms were identified during the earlier inventory review.

**Recommendation:** Review log retention settings and avoid retaining development and test logs indefinitely.

### 2.5 AWS Systems Manager – Parameter Store

The following SecureString parameters were identified for application configuration:

- `/city-air-tracker/ingest/SUPABASE_DB_PASSWORD`
- `/city-air-tracker/ingest/SUPABASE_KEY`
- `/city-air-tracker/ingest/OPENWEATHER_API_KEY`

These parameters allow the Lambda function to retrieve sensitive configuration without storing secret values in the source code.

Standard Parameter Store parameters generally have no additional storage charge, but applicable advanced parameter and encryption features should be checked.

**Security recommendation:** Never include actual secret values in this document, GitHub, or shared screenshots.

### 2.6 IAM roles and permissions

The following project-related roles were identified:

- `city-air-tracker-ingest-lambda-role`
- `city-air-tracker-lambda-role-rqupijmi`
- `city-air-tracker-enrichment-scheduler-role`

These roles provide permissions for Lambda execution, access to required resources, and scheduled invocation.

Standard IAM role usage generally does not incur a separate charge.

**Recommendation:** Retain only the permissions and roles needed for the final deployment. Do not delete roles while their associated Lambda functions or schedules are still in use.

---

## 3. EC2 Instance – Streamlit Dashboard

The latest dashboard setup documentation introduces an EC2 instance that must also be included in the cost review.

### 3.1 EC2 configuration

| Item | Documented configuration |
|---|---|
| Instance name | `City-air-tracker-streamlit-dashboard` |
| Operating system | Ubuntu Server 24.04 LTS |
| Architecture | 64-bit x86 |
| Instance type | `t3.micro` |
| AWS Region | `us-east-2` |
| Availability Zone | `us-east-2a` |
| SSH access | Port 22 |
| Streamlit access | Custom TCP port 8501 |
| Dashboard application | Streamlit |
| Swap space | 2 GB swap file |

The security group documentation specifies that SSH and Streamlit access should be restricted to the authorized user's public IP address rather than opened to the entire internet.

### 3.2 Dashboard startup

The latest instructions describe how to start the existing EC2 instance and launch the Streamlit dashboard.

The documented process is:

1. Start the existing EC2 instance from the AWS console if it is stopped.
2. Obtain its current public IPv4 address.
3. Connect using SSH and the authorized PEM key.
4. Navigate to the project repository.
5. Activate the Python virtual environment.
6. Check swap availability and enable the swap file if necessary.
7. Start Streamlit.

Documented application command:

```bash
streamlit run services/pipeline/src/pipeline/orchestration/dashboard.py --server.address 0.0.0.0
```

The dashboard is expected to be accessible through:

```text
http://PUBLIC_IP:8501
```

The public IPv4 address may change when the instance is stopped and started again unless an Elastic IP is configured.

### 3.3 EC2 cost considerations

| Resource | Cost consideration |
|---|---|
| EC2 instance | Compute charges while the instance is running. |
| EBS volume | Storage charges can continue while the instance is stopped. |
| Public IPv4 address | Applicable public IPv4 charges may apply. |
| Elastic IP | Check whether one exists and whether it is associated. |
| Security group | No separate charge for the security group itself. |
| Swap file | Uses EBS storage; it does not create a separate AWS service charge. |
| Data transfer | Applicable network data-transfer charges may apply. |

**Important:** Stopping an EC2 instance generally stops its instance compute charges, but does not automatically remove its EBS storage or every associated networking cost.

### 3.4 EC2 security and access considerations

- Do not share the private PEM key with other team members.
- Keep SSH access restricted to authorized IP addresses.
- Keep port 8501 restricted to the intended users.
- Do not expose the dashboard or SSH access broadly unless explicitly approved.
- Confirm that `.env` files and secret values are not committed to GitHub.
- Verify whether the dashboard requires the EC2 instance to remain running after the demonstration.

---

## 4. AWS Budget Monitoring

The project has an AWS Budget configured to monitor spending.

| Item | Observed configuration |
|---|---|
| Budget name | `5-Dollar-Daily-Budget` |
| Budget limit | $5 per day |
| Alert threshold | 100% of actual spend |
| Earlier observed actual spend | $0 |

The earlier review also identified a read-only AWS Budgets policy.

**Important:** A budget notification is an alert, not a spending cap. It does not automatically stop AWS resources or prevent additional charges.

The team should continue monitoring the budget until all resources have been reviewed and shut down where appropriate.

## 5. Cost Explorer Review

Cost Explorer was used to review the account's AWS spending.

The earlier review covered November 16 through December 6, 2026. The observed net unblended cost was close to zero, with small negative values that may reflect credits, refunds, or billing adjustments.

This should not be interpreted as proof that every resource is free.

Actual costs can depend on:

- AWS credits and free-tier eligibility.
- Resource runtime.
- Storage usage.
- Public IPv4 allocation.
- Log ingestion and retention.
- Data transfer.
- The billing period and applicable adjustments.

**Recommendation:** Review the latest Cost Explorer figures and the actual invoice after the final demonstration before concluding the total project cost.

## 6. Other AWS Resource Checks

The earlier inventory review did not identify the following resources:

| Resource | Earlier observation | Follow-up |
|---|---|---|
| CloudWatch metric alarms | None identified | Confirm whether any were added later. |
| EventBridge rules | None identified | Check separately from EventBridge Scheduler. |
| Lambda event source mappings | None identified | Recheck if the architecture changed. |
| Lambda resource-based policies | None identified on the two reviewed functions | Recheck before teardown. |
| SNS topics | Inventory not verified | Check whether any notification topics were created. |

These are inventory observations, not confirmation that the resources do not exist today.

## 7. Cost-Control and Teardown Recommendations

The following steps are recommended after the final demonstration and with team approval.

### 7.1 EC2 dashboard

- Stop the EC2 instance when the dashboard is not required.
- Check whether an Elastic IP or other public IPv4 allocation remains associated.
- Review the EBS volume and snapshot storage.
- Do not delete the EBS volume until the team confirms that the dashboard and any required files have been backed up.
- Terminate the instance only after the team approves permanent teardown.

### 7.2 Lambda functions and EventBridge

- Disable the EventBridge schedule if scheduled executions are no longer required.
- Confirm that the schedule is no longer invoking its target.
- Retain the Lambda functions until the team confirms that the final deployment no longer needs them.
- Remove unused functions only after confirming that no schedule or other resource depends on them.

### 7.3 ECR

- Review stored container images.
- Retain the image required for redeployment or final project review.
- Remove obsolete images only after checking their dependencies and retention requirements.

### 7.4 CloudWatch

- Review log groups and retention periods.
- Retain logs required for the final demonstration, troubleshooting, or project evidence.
- Avoid indefinite retention of unnecessary test logs.

### 7.5 Systems Manager and IAM

- Retain required SecureString parameters while the deployment is active.
- Do not expose or copy secret values during teardown.
- Remove unused IAM permissions and roles only after dependent resources have been retired.
- Confirm that no other project component relies on a role or parameter before deleting it.

### 7.6 AWS Budget

- Keep the budget and billing notifications active while resources remain in the account.
- Review the final charges after shutdown.
- Do not assume that disabling a schedule or stopping EC2 removes all ongoing charges.

---

## 8. Teardown Checklist

Complete this checklist only after the final demonstration and team approval.

- [ ] Confirm with the team and mentors that teardown is approved.
- [ ] Record the final AWS resource inventory.
- [ ] Stop the EC2 dashboard instance when it is no longer needed.
- [ ] Review and confirm the EBS volume and snapshot requirements.
- [ ] Review public IPv4 and Elastic IP allocations.
- [ ] Disable unused EventBridge schedules.
- [ ] Confirm that no scheduled Lambda executions are still required.
- [ ] Review and retire unused Lambda functions, if approved.
- [ ] Review and clean up obsolete ECR images.
- [ ] Review CloudWatch log retention.
- [ ] Review unused SSM parameters and IAM permissions.
- [ ] Confirm whether any SNS topics or other resources need cleanup.
- [ ] Review the final Cost Explorer and billing information.
- [ ] Record the resources retained and the resources removed.

## 9. Redeployment Considerations

If the project needs to be demonstrated or redeployed later, the team should retain:

- The GitHub repository and deployment documentation.
- The required Lambda deployment image in ECR.
- The configuration and SSM parameter path documentation.
- The Lambda handler and environment configuration instructions.
- The EventBridge schedule configuration.
- The EC2 dashboard setup and startup instructions.
- The required IAM role and permission documentation.

The EC2 dashboard can be restarted if the instance and its storage are retained. Its public IPv4 address should be checked after startup.

The Lambda functions and their supporting resources can be redeployed or re-enabled according to the team's deployment instructions.

Private keys and secret values must remain securely managed and must not be committed to the repository.

## 10. Final Observations

The City Air Tracker deployment uses a combination of serverless processing and a small EC2 instance for the Streamlit dashboard.

The main resources to monitor for ongoing costs are:

1. EC2 compute while the dashboard instance is running.
2. EBS storage, including storage attached to stopped instances.
3. Public IPv4 addresses.
4. ECR container image storage.
5. CloudWatch log ingestion and retention.
6. Lambda and EventBridge usage.
7. Any additional resources identified during the final inventory.

The most immediate cost-control measure is to stop the EC2 dashboard instance when it is not needed. The team should then review persistent storage, public IP allocations, schedules, logs, and container images before considering permanent deletion.

**Final status:** This document consolidates the earlier AWS cost review with the latest documented EC2 dashboard setup and startup instructions. The final resource status, current billing, and completion of teardown actions must be verified in the AWS console. No teardown action is recorded as completed by this document.