output "aks_cluster_name" {
  description = "Azure prod AKS cluster name."
  value       = module.azure_landing_zone.aks_cluster_name
}

output "cost_export_storage_account" {
  description = "Azure prod cost export storage account."
  value       = module.azure_landing_zone.cost_export_storage_account
}
