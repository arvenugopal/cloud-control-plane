variable "region" {
  description = "AWS deployment region."
  type        = string
  default     = "ap-southeast-1"
}

variable "cidr" {
  description = "Base CIDR for AWS dev landing zone."
  type        = string
  default     = "10.10.0.0/16"
}

variable "cluster_size" {
  description = "EKS sizing tier."
  type        = string
  default     = "small"
}

variable "env" {
  description = "Environment name."
  type        = string
  default     = "dev"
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
