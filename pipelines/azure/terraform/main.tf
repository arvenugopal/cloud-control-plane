resource "azuredevops_project" "platform" {
  name        = var.project_name
  description = "Cloud Control Plane Azure delivery project"
  visibility  = "private"
}

resource "azuredevops_serviceendpoint_azurerm" "workload" {
  project_id                             = azuredevops_project.platform.id
  service_endpoint_name                  = "ccp-azure-wif"
  service_endpoint_authentication_scheme = "WorkloadIdentityFederation"
  azurerm_spn_tenantid                   = var.tenant_id
  azurerm_subscription_id                = var.subscription_id
  azurerm_subscription_name              = var.subscription_name
}

resource "azuredevops_serviceendpoint_github" "github" {
  project_id            = azuredevops_project.platform.id
  service_endpoint_name = "github-arvenugopal"
  auth_oauth {
    oauth_configuration_id = var.github_oauth_config_id
  }
}

resource "azuredevops_variable_group" "key_vault" {
  project_id   = azuredevops_project.platform.id
  name         = "ccp-kv-secrets"
  description  = "Key Vault linked secrets for Workload Identity CI/CD"
  allow_access = false

  key_vault {
    name                = var.key_vault_name
    service_endpoint_id = azuredevops_serviceendpoint_azurerm.workload.id
    search_depth        = 20
  }

  variable {
    name = "FINOPS_DB_DSN"
  }
}

resource "azuredevops_environment" "env" {
  for_each    = toset(["dev", "stage", "prod"])
  project_id  = azuredevops_project.platform.id
  name        = each.key
  description = "AKS deployment environment ${each.key}"
}

resource "azuredevops_check_approval" "gated_envs" {
  for_each              = toset(["stage", "prod"])
  project_id            = azuredevops_project.platform.id
  target_resource_id    = azuredevops_environment.env[each.key].id
  target_resource_type  = "environment"
  requester_can_approve = false
  approvers             = [var.approver_group_id]
  instructions          = "Verify tfplan.sha256 digest before approving ${each.key} rollout."
}

resource "azuredevops_build_definition" "infra" {
  project_id = azuredevops_project.platform.id
  name       = "ccp-azure-infra"

  ci_trigger {
    use_yaml = true
  }

  repository {
    repo_type             = "GitHub"
    repo_id               = var.github_repository
    branch_name           = "refs/heads/main"
    yml_path              = "pipelines/azure/azure-pipelines-infra.yml"
    service_connection_id = azuredevops_serviceendpoint_github.github.id
  }
}

resource "azuredevops_build_definition" "services" {
  project_id = azuredevops_project.platform.id
  name       = "ccp-azure-services"

  ci_trigger {
    use_yaml = true
  }

  repository {
    repo_type             = "GitHub"
    repo_id               = var.github_repository
    branch_name           = "refs/heads/main"
    yml_path              = "pipelines/azure/azure-pipelines-services.yml"
    service_connection_id = azuredevops_serviceendpoint_github.github.id
  }
}
