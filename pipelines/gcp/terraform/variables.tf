variable "project_id" {
  description = "GCP project hosting Cloud Build and Cloud Deploy."
  type        = string
  default     = "ccp-platform-dev-0001"
}

variable "region" {
  description = "GCP Cloud Build and Cloud Deploy region."
  type        = string
  default     = "asia-southeast1"
}

variable "github_repository" {
  description = "GitHub owner/repo slug."
  type        = string
  default     = "arvenugopal/cloud-control-plane"
}

variable "github_app_installation_id" {
  description = "GitHub App installation ID for 2nd-gen Cloud Build connection."
  type        = number
  default     = 12345678
}

variable "github_secret_version" {
  description = "Secret Manager resource version holding GitHub Cloud Build App token."
  type        = string
  default     = "projects/ccp-platform-dev-0001/secrets/github-app-token/versions/latest"
}

variable "ci_service_account_email" {
  description = "Dedicated Cloud Build Workload Identity service account email."
  type        = string
  default     = "ccp-ci-builder@ccp-platform-dev-0001.iam.gserviceaccount.com"
}
