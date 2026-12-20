output "gke_cluster_name" {
  description = "Private management GKE cluster name."
  value       = google_container_cluster.management.name
}

output "kms_key_id" {
  description = "Cloud KMS crypto key ID."
  value       = google_kms_crypto_key.platform.id
}

output "artifact_registry_repo" {
  description = "Artifact Registry Docker repository ID."
  value       = google_artifact_registry_repository.services.repository_id
}

output "cloudsql_connection_name" {
  description = "Cloud SQL PostgreSQL connection name."
  value       = google_sql_database_instance.platform.connection_name
}

output "state_bucket_name" {
  description = "Versioned CMEK GCS bucket for reports and remote state."
  value       = google_storage_bucket.reports_and_state.name
}

output "billing_dataset_id" {
  description = "BigQuery dataset ID for billing export."
  value       = google_bigquery_dataset.billing_export.dataset_id
}

output "ci_service_account_email" {
  description = "Workload Identity CI builder service account email."
  value       = google_service_account.ci_builder.email
}
