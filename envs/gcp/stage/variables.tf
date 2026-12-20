variable "project_id" {
  description = "Target Google Cloud project ID for stage."
  type        = string
  default     = "ccp-platform-stage-0001"
}

variable "region" {
  description = "GCP region."
  type        = string
  default     = "asia-southeast1"
}

variable "cidr" {
  description = "Base CIDR for GCP stage landing zone."
  type        = string
  default     = "10.31.0.0/16"
}

variable "cluster_size" {
  description = "GKE sizing tier."
  type        = string
  default     = "medium"
}

variable "env" {
  description = "Environment name."
  type        = string
  default     = "stage"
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
