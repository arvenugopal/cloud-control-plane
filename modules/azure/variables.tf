variable "name_prefix" {
  description = "Deterministic resource prefix computed by modules/common."
  type        = string
}

variable "region" {
  description = "Target Azure location."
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
  description = "Hub VNet CIDR block."
  type        = string
}

variable "spoke_app_cidr" {
  description = "Application spoke VNet CIDR block hosting AKS."
  type        = string
}

variable "spoke_data_cidr" {
  description = "Data CIDR block delegated to PostgreSQL Flexible Server."
  type        = string
}

variable "aks_vm_size" {
  description = "Azure VM size for AKS default node pool."
  type        = string
  default     = "Standard_D2s_v5"
}

variable "aks_node_count" {
  description = "Initial node count for AKS default node pool."
  type        = number
  default     = 2
}

variable "db_sku_name" {
  description = "SKU name for Azure Database for PostgreSQL Flexible Server."
  type        = string
  default     = "GP_Standard_D2s_v3"
}

variable "github_repository" {
  description = "GitHub owner/repo permitted for federated CI OIDC."
  type        = string
  default     = "arvenugopal/cloud-control-plane"
}
