variable "project_id" {
  description = "Target Google Cloud project ID for prod."
  type        = string
  default     = "ccp-platform-prod-0001"
}

variable "region" {
  description = "GCP region."
  type        = string
  default     = "asia-southeast1"
}

variable "cidr" {
  description = "Base CIDR for GCP prod landing zone."
  type        = string
  default     = "10.32.0.0/16"
}

variable "cluster_size" {
  description = "GKE sizing tier."
  type        = string
  default     = "large"
}

variable "env" {
  description = "Environment name."
  type        = string
  default     = "prod"
}

variable "owner" {
  description = "Owning team slug."
  type        = string
  default     = "platform-core"
}

variable "cost_center" {
  description = "Finance cost center."
  type        = string
  default     = "cc-1001"
}
