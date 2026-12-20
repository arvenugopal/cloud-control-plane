output "gke_cluster_name" {
  description = "GCP prod GKE cluster name."
  value       = module.gcp_landing_zone.gke_cluster_name
}

output "billing_dataset_id" {
  description = "GCP prod BigQuery billing export dataset."
  value       = module.gcp_landing_zone.billing_dataset_id
}
