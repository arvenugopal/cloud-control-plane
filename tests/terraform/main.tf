terraform {
  required_version = ">= 1.9.0"
}

variable "region" {
  description = "Region passed to common contract module."
  type        = string
  default     = "ap-southeast-1"
}

variable "cidr" {
  description = "Base CIDR passed to common contract module."
  type        = string
  default     = "10.40.0.0/16"
}

variable "cluster_size" {
  description = "Cluster sizing tier."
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
  description = "Cost center code."
  type        = string
  default     = "cc-1001"
}

module "common" {
  source = "../../modules/common"

  region       = var.region
  cidr         = var.cidr
  cluster_size = var.cluster_size
  env          = var.env
  owner        = var.owner
  cost_center  = var.cost_center
}

output "cluster_sizing" {
  description = "Multi-cloud node sizing map produced by modules/common."
  value       = module.common.cluster_sizing
}
