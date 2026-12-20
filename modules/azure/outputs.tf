output "resource_group_name" {
  description = "Azure resource group hosting the landing zone."
  value       = azurerm_resource_group.platform.name
}

output "aks_cluster_name" {
  description = "Private management AKS cluster name."
  value       = azurerm_kubernetes_cluster.management.name
}

output "aks_oidc_issuer_url" {
  description = "AKS OIDC issuer URL for Workload Identity."
  value       = azurerm_kubernetes_cluster.management.oidc_issuer_url
}

output "key_vault_id" {
  description = "Azure Key Vault resource ID."
  value       = azurerm_key_vault.platform.id
}

output "acr_login_server" {
  description = "Azure Container Registry login server."
  value       = azurerm_container_registry.services.login_server
}

output "postgres_fqdn" {
  description = "Private Azure Database for PostgreSQL FQDN."
  value       = azurerm_postgresql_flexible_server.platform.fqdn
}

output "cost_export_storage_account" {
  description = "Storage account hosting Azure Cost Management exports and remote state."
  value       = azurerm_storage_account.cost_exports.name
}

output "workload_identity_client_id" {
  description = "Entra Workload Identity user-assigned client ID."
  value       = azurerm_user_assigned_identity.workload.client_id
}
