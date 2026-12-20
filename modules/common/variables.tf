variable "region" {
  description = "Target cloud region from the approved multi-cloud allowlist."
  type        = string

  validation {
    condition = contains([
      "ap-southeast-1",
      "us-east-1",
      "eu-west-1",
      "southeastasia",
      "eastus",
      "westeurope",
      "asia-southeast1",
      "us-central1",
      "europe-west1",
    ], var.region)
    error_message = "Region must be in the approved platform region allowlist."
  }
}

variable "cidr" {
  description = "Base /16 CIDR block partitioned into hub and spoke subnets."
  type        = string

  validation {
    condition     = can(cidrsubnet(var.cidr, 2, 0))
    error_message = "CIDR must be a valid IPv4 network prefix capable of /18 subnetting."
  }
}

variable "cluster_size" {
  description = "Standardized T-shirt cluster sizing across EKS, AKS, and GKE."
  type        = string
  default     = "small"

  validation {
    condition     = contains(["small", "medium", "large"], var.cluster_size)
    error_message = "cluster_size must be one of small, medium, or large."
  }
}

variable "env" {
  description = "Deployment environment lifecycle stage."
  type        = string

  validation {
    condition     = contains(["dev", "stage", "prod"], var.env)
    error_message = "env must be one of dev, stage, or prod."
  }
}

variable "owner" {
  description = "Owning team slug for FinOps attribution and RBAC."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$", var.owner))
    error_message = "owner must be a lowercase alphanumeric/kebab-case team identifier."
  }
}

variable "cost_center" {
  description = "Finance cost center identifier (format: cc-NNNN)."
  type        = string

  validation {
    condition     = can(regex("^cc-[0-9]{4}$", var.cost_center))
    error_message = "cost_center must match format cc-NNNN (e.g. cc-1001)."
  }
}

variable "app" {
  description = "Application or control-plane workload identifier."
  type        = string
  default     = "cloud-control-plane"

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$", var.app))
    error_message = "app must be a lowercase alphanumeric/kebab-case identifier."
  }
}
