terraform {
  required_version = ">= 1.9.0"
}

variable "region" {
  type    = string
  default = "ap-southeast-1"
}

variable "cidr" {
  type    = string
  default = "10.40.0.0/16"
}

variable "cluster_size" {
  type    = string
  default = "large"
}

variable "env" {
  type    = string
  default = "prod"
}

variable "owner" {
  type    = string
  default = "platform-core"
}

variable "cost_center" {
  type    = string
  default = "cc-1001"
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
  value = module.common.cluster_sizing
}
