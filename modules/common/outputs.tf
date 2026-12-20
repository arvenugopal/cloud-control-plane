output "name_prefix" {
  description = "Deterministic naming prefix across clouds."
  value       = local.name_prefix
}

output "tags" {
  description = "Mandatory governance tags for AWS and Azure resources."
  value       = local.tags
}

output "gcp_labels" {
  description = "Mandatory governance labels formatted for GCP resources."
  value       = local.gcp_labels
}

output "cluster_sizing" {
  description = "Provider-specific node and database sizing derived from cluster_size."
  value       = local.sizing_matrix[var.cluster_size]
}

output "network_topology" {
  description = "Partitioned hub, application spoke, and data spoke CIDR blocks."
  value = {
    hub_cidr        = local.hub_cidr
    spoke_app_cidr  = local.spoke_app_cidr
    spoke_data_cidr = local.spoke_data_cidr
  }
}

output "region" {
  description = "Validated deployment region from the shared contract."
  value       = var.region
}
