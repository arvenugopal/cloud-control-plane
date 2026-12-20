variable "project_name" {
  description = "Azure DevOps project name."
  type        = string
  default     = "cloud-control-plane"
}

variable "tenant_id" {
  description = "Entra ID tenant UUID."
  type        = string
  default     = "11111111-1111-1111-1111-111111111111"
}

variable "subscription_id" {
  description = "Azure target subscription UUID."
  type        = string
  default     = "00000000-0000-0000-0000-000000000000"
}

variable "subscription_name" {
  description = "Azure subscription display name."
  type        = string
  default     = "ccp-platform-sub"
}

variable "key_vault_name" {
  description = "Azure Key Vault name backing variable group secrets."
  type        = string
  default     = "kvccpdev"
}

variable "github_repository" {
  description = "GitHub repository owner/name."
  type        = string
  default     = "arvenugopal/cloud-control-plane"
}

variable "github_oauth_config_id" {
  description = "Azure DevOps GitHub OAuth configuration UUID."
  type        = string
  default     = "22222222-2222-2222-2222-222222222222"
}

variable "approver_group_id" {
  description = "Azure DevOps group UUID authorized to approve stage and prod environments."
  type        = string
  default     = "33333333-3333-3333-3333-333333333333"
}
