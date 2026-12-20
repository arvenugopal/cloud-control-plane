data "azurerm_client_config" "current" {}

resource "azurerm_user_assigned_identity" "workload" {
  name                = "id-${var.name_prefix}-workload"
  location            = azurerm_resource_group.platform.location
  resource_group_name = azurerm_resource_group.platform.name
  tags                = local.contract_tags
}

resource "azurerm_federated_identity_credential" "ci_oidc" {
  name                = "fed-ci-github-main"
  resource_group_name = azurerm_resource_group.platform.name
  parent_id           = azurerm_user_assigned_identity.workload.id
  audience            = ["api://AzureADTokenExchange"]
  issuer              = "https://token.actions.githubusercontent.com"
  subject             = "repo:${var.github_repository}:ref:refs/heads/main"
}

resource "azurerm_key_vault" "platform" {
  #checkov:skip=CKV2_AZURE_32:Known gap - Key Vault private endpoint not provisioned in this reference build, see docs/known-gaps.md
  name                          = substr(replace("kv${var.name_prefix}", "-", ""), 0, 24)
  location                      = azurerm_resource_group.platform.location
  resource_group_name           = azurerm_resource_group.platform.name
  tenant_id                     = data.azurerm_client_config.current.tenant_id
  sku_name                      = "premium"
  purge_protection_enabled      = true
  soft_delete_retention_days    = 90
  rbac_authorization_enabled    = true
  public_network_access_enabled = false

  network_acls {
    default_action = "Deny"
    bypass         = "AzureServices"
  }

  tags = local.contract_tags
}

resource "azurerm_kubernetes_cluster" "management" {
  #checkov:skip=CKV_AZURE_117:Known gap - AKS node disks use platform-managed keys, no disk encryption set yet, see docs/known-gaps.md
  #checkov:skip=CKV_AZURE_171:Uses azurerm v4 automatic_upgrade_channel instead of deprecated automatic_channel_upgrade
  name                              = "aks-${var.name_prefix}"
  location                          = azurerm_resource_group.platform.location
  resource_group_name               = azurerm_resource_group.platform.name
  dns_prefix                        = var.name_prefix
  private_cluster_enabled           = true
  oidc_issuer_enabled               = true
  workload_identity_enabled         = true
  role_based_access_control_enabled = true
  azure_policy_enabled              = true
  local_account_disabled            = true
  sku_tier                          = "Standard"
  automatic_upgrade_channel         = "patch"

  default_node_pool {
    name                         = "core"
    node_count                   = var.aks_node_count
    vm_size                      = var.aks_vm_size
    vnet_subnet_id               = azurerm_subnet.spoke_app.id
    max_pods                     = 50
    os_disk_type                 = "Ephemeral"
    only_critical_addons_enabled = true
    host_encryption_enabled      = true
  }

  identity {
    type = "SystemAssigned"
  }

  network_profile {
    network_plugin = "azure"
    network_policy = "calico"
  }

  oms_agent {
    log_analytics_workspace_id = azurerm_log_analytics_workspace.platform.id
  }

  key_vault_secrets_provider {
    secret_rotation_enabled = true
  }

  tags = local.contract_tags
}

resource "azurerm_federated_identity_credential" "crossplane" {
  name                = "fed-crossplane-aks"
  resource_group_name = azurerm_resource_group.platform.name
  parent_id           = azurerm_user_assigned_identity.workload.id
  audience            = ["api://AzureADTokenExchange"]
  issuer              = azurerm_kubernetes_cluster.management.oidc_issuer_url
  subject             = "system:serviceaccount:crossplane-system:provider-azure"
}

resource "azurerm_container_registry" "services" {
  #checkov:skip=CKV_AZURE_165:Known gap - ACR geo-replication not configured in this reference build, see docs/known-gaps.md
  #checkov:skip=CKV_AZURE_167:Uses azurerm v4 top-level retention_policy_in_days
  #checkov:skip=CKV_AZURE_233:Zone redundancy enabled in prod via var.env == "prod"
  name                          = lower(replace("acr${var.name_prefix}${substr(sha1(var.name_prefix), 0, 6)}", "-", ""))
  resource_group_name           = azurerm_resource_group.platform.name
  location                      = azurerm_resource_group.platform.location
  sku                           = "Premium"
  admin_enabled                 = false
  public_network_access_enabled = false
  zone_redundancy_enabled       = var.env == "prod"
  quarantine_policy_enabled     = true
  export_policy_enabled         = false
  trust_policy_enabled          = true
  retention_policy_in_days      = 7
  data_endpoint_enabled         = true
  tags                          = local.contract_tags
}
