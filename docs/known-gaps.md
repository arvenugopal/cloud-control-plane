# Known gaps

This is a reference build. The Checkov checks below are skipped on purpose because the control is
not built yet, not because it exists somewhere else. Each one is a candidate first issue.

| Check | Cloud | What is missing | What closing it looks like |
|---|---|---|---|
| CKV2_AWS_57 | AWS | Secrets Manager secret has no automatic rotation | Rotation Lambda (or RDS-managed master password) plus `aws_secretsmanager_secret_rotation` |
| CKV2_AZURE_1, CKV2_AZURE_18 | Azure | Storage account uses Microsoft-managed keys | `azurerm_storage_account_customer_managed_key` backed by the landing-zone Key Vault |
| CKV2_AZURE_32 | Azure | Key Vault reachable without a private endpoint | `azurerm_private_endpoint` in the spoke plus private DNS zone link |
| CKV2_AZURE_33 | Azure | Storage account reachable without a private endpoint | `azurerm_private_endpoint` for the blob sub-resource |
| CKV2_AZURE_21, CKV_AZURE_33 | Azure | No diagnostic logging for blob reads and queue operations | `azurerm_monitor_diagnostic_setting` to the Log Analytics workspace |
| CKV_AZURE_117 | Azure | AKS node OS disks use platform-managed keys | `azurerm_disk_encryption_set` and `disk_encryption_set_id` on the cluster |
| CKV_AZURE_165 | Azure | Container registry has no geo-replication | `georeplications` block on the Premium registry for prod |
| CKV_GCP_62 | GCP | Cost-export bucket has no access logging | `logging` block pointing at a dedicated log bucket |
| CKV_GCP_82 | GCP | KMS key ring can be destroyed by Terraform | `lifecycle { prevent_destroy = true }` and an org policy or lien in prod |
| CKV2_GCP_4 | GCP | Bucket retention policy is not locked | Set `retention_policy.is_locked = true` once the retention period is agreed |

Skips tied to `var.env == "prod"` (Multi-AZ, deletion protection, geo-redundant backup, zone
redundancy, GRS) are real: those settings switch on in prod and stay off in dev and stage to save cost.
