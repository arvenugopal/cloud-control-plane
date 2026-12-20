output "cloudbuild_repo_id" {
  description = "Cloud Build 2nd-gen repository resource ID."
  value       = google_cloudbuildv2_repository.repo.id
}

output "clouddeploy_pipeline_id" {
  description = "Cloud Deploy services delivery pipeline ID."
  value       = google_clouddeploy_delivery_pipeline.services.id
}
