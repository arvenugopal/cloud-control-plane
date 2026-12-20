output "azuredevops_project_id" {
  description = "Azure DevOps project UUID."
  value       = azuredevops_project.platform.id
}

output "infra_pipeline_id" {
  description = "Azure Pipelines infrastructure definition ID."
  value       = azuredevops_build_definition.infra.id
}
