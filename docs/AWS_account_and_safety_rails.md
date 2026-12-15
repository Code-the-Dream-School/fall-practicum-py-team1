# AWS IAM policies and team access

## Overview

One AWS identity carries 17 IAM policies: 15 AWS managed, 1 customer managed and 1 customer inline. Together they give broad control of compute, storage, containers, scheduling, encryption, secrets and IAM itself. Everyone who uses that identity, or belongs to it if it is a group or role, gets every permission below.

## What each policy does

| Policy | What it allows | Access level |
| --- | --- | --- |
| AmazonEC2FullAccess | Launch, change and terminate EC2 instances, plus load balancing, Auto Scaling and CloudWatch | Full |
| AmazonEC2ContainerRegistryFullAccess | Create ECR repositories and push, pull and delete container images | Full |
| ecs\_push\_policy | Team-written policy, Elastic Container Registry | Limited: Read, Write |
| AWSAppRunnerServicePolicyForECRAccess | Lets App Runner pull images from ECR; normally attached to an App Runner service role, not a person | Service role |
| AWSLambda\_FullAccess | Create, update, invoke and delete Lambda functions and their triggers | Full |
| AmazonEventBridgeFullAccess | Manage EventBridge rules, buses and schedules | Full |
| CloudWatchEventsFullAccess | Older CloudWatch Events permissions; overlaps with EventBridge | Full |
| AmazonCloudWatchRUMFullAccess | Manage CloudWatch real user monitoring of the frontend | Full |
| AmazonS3FullAccess | Read, write, delete and configure every S3 bucket and object | Full |
| AmazonSSMFullAccess | Systems Manager: Parameter Store, Session Manager, Run Command | Full |
| AWSKeyManagementServicePowerUser | Create, list and manage KMS encryption keys and aliases | Power user |
| SecretsManagerReadWrite | Create, read, update and delete secrets in Secrets Manager | Read and write |
| AWSSecretsManagerClientReadOnlyAccess | Read secret values only | Read only |
| IAMFullAccess | Create and change IAM users, roles, groups and policies | Full |
| IAM-create-role (inline) | Role creation permission written directly on the identity; contents not visible in the screenshot | Unknown |
| IAMReadOnlyAccess | View IAM users, roles and policies without changing them | Read only |
| IAMUserChangePassword | Change one's own console password | Self only |

## Who on the team can access what

At the end we included the whole team in all of the permissions. At the beginning only mentor, Sid and Reading had IAMFullAccess to create roles, but due to work time clash, eventually we gave everyone IAMFullAccess to create roles suited for their use.

| Area | Can do | Cannot do |
| --- | --- | --- |
| Compute and containers | Run EC2 instances, Lambda functions and App Runner services; push and pull ECR images | Nothing blocked within these services |
| Storage | Read, write and delete all S3 data | Nothing blocked within S3 |
| Scheduling and monitoring | Create EventBridge rules and schedules; manage CloudWatch RUM | Nothing blocked within these services |
| Configuration and secrets | Read and write SSM parameters and Secrets Manager secrets | Nothing blocked within these services |
| Encryption | Create and manage KMS keys | Full key administration is not confirmed |
| Identity and access | Create users and roles, attach any policy, view all IAM settings, change own password | Nothing blocked within IAM |

Services not listed, such as RDS or billing, are not covered by these policies.

## Cautions and future references

- **IAMFullAccess is the biggest risk.** Anyone holding it can grant themselves any other permission, so the other limits are only as strong as this one. Wouldn't recommend opening to all users unless absolute necessary.
- **Full-access S3, EC2 and Lambda policies are wide.** Once the project settles, we should replace them with policies limited to the project's buckets, functions and repositories.
- **Split by job.** Give developers the compute, storage and secrets-read policies, and give IAM and KMS administration to a separate admin group if the team grows larger.
