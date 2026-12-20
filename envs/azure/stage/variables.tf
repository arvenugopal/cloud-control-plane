variable "subscription_id" {
  description = "Target Azure subscription ID (overridden in CI environment)."
  type        = string
  default     = "00000000-0000-0000-0000-000000000000"
}

variable "region" {
  description = "Azure location."
  type        = string
  default     = "southeastasia"
}

variable "cidr" {
  description = "Base CIDR for Azure stage landing zone."
  type        = string
  default     = "10.21.0.0/16"
}

variable "cluster_size" {
  description = "AKS sizing tier."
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
