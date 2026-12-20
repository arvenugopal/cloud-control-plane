variable "name_prefix" {
  description = "Deterministic resource prefix computed by modules/common."
  type        = string
}

variable "project_id" {
  description = "Target Google Cloud project ID."
  type        = string
}

variable "region" {
  description = "Target GCP region."
  type        = string
}

variable "env" {
  description = "Deployment environment lifecycle stage."
  type        = string
}

variable "owner" {
  description = "Owning team slug."
  type        = string
}

variable "cost_center" {
  description = "Finance cost center identifier."
  type        = string
}

variable "app" {
  description = "Application workload identifier."
  type        = string
  default     = "cloud-control-plane"
}

variable "gcp_labels" {
  description = "Mandatory governance labels formatted for GCP."
  type        = map(string)
}

variable "hub_cidr" {
  description = "Hub VPC subnet CIDR block."
  type        = string
}

variable "spoke_app_cidr" {
  description = "Application spoke subnet CIDR block hosting GKE."
  type        = string
}

variable "spoke_data_cidr" {
  description = "Data spoke subnet CIDR block."
  type        = string
}

variable "gke_machine_type" {
  description = "Compute Engine machine type for GKE core node pool."
  type        = string
  default     = "e2-standard-2"
}

variable "gke_node_count" {
  description = "Node count per zone for GKE core node pool."
  type        = number
  default     = 2
}

variable "db_tier" {
  description = "Cloud SQL PostgreSQL machine tier."
  type        = string
  default     = "db-custom-2-7680"
}

variable "github_repository" {
  description = "GitHub owner/repo allowed for Workload Identity Federation."
  type        = string
  default     = "arvenugopal/cloud-control-plane"
}
