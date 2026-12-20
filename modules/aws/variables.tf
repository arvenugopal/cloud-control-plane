variable "name_prefix" {
  description = "Deterministic resource prefix computed by modules/common."
  type        = string
}

variable "region" {
  description = "Target AWS region."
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

variable "tags" {
  description = "Mandatory governance tags from modules/common."
  type        = map(string)
}

variable "hub_cidr" {
  description = "Hub VPC CIDR block."
  type        = string
}

variable "spoke_app_cidr" {
  description = "Application spoke VPC CIDR block hosting EKS."
  type        = string
}

variable "spoke_data_cidr" {
  description = "Data subnet CIDR carved from spoke VPC."
  type        = string
}

variable "eks_instance_type" {
  description = "EC2 instance type for EKS managed node group."
  type        = string
  default     = "t3.medium"
}

variable "eks_min_size" {
  description = "Minimum node count in EKS node group."
  type        = number
  default     = 2
}

variable "eks_desired_size" {
  description = "Desired node count in EKS node group."
  type        = number
  default     = 2
}

variable "eks_max_size" {
  description = "Maximum node count in EKS node group."
  type        = number
  default     = 4
}

variable "db_instance_class" {
  description = "RDS PostgreSQL instance class."
  type        = string
  default     = "db.t4g.medium"
}

variable "github_repository" {
  description = "GitHub owner/repo allowed to assume CI OIDC role."
  type        = string
  default     = "arvenugopal/cloud-control-plane"
}
