mock_provider "azurerm" {
  mock_data "azurerm_client_config" {
    defaults = {
      tenant_id       = "11111111-1111-1111-1111-111111111111"
      subscription_id = "00000000-0000-0000-0000-000000000000"
      object_id       = "22222222-2222-2222-2222-222222222222"
    }
  }
}

run "azure_landing_zone_security_defaults" {
  command = plan

  variables {
    name_prefix     = "ccp-prod-cloud-control-plane"
    region          = "southeastasia"
    env             = "prod"
    owner           = "platform-core"
    cost_center     = "cc-1001"
    tags            = { owner = "platform-core", cost_center = "cc-1001", env = "prod", app = "cloud-control-plane" }
    hub_cidr        = "10.22.0.0/18"
    spoke_app_cidr  = "10.22.64.0/18"
    spoke_data_cidr = "10.22.128.0/18"
  }

  assert {
    condition     = azurerm_kubernetes_cluster.management.private_cluster_enabled == true && azurerm_kubernetes_cluster.management.workload_identity_enabled == true
    error_message = "AKS cluster must run private with Entra Workload Identity enabled"
  }

  assert {
    condition     = azurerm_storage_account.cost_exports.allow_nested_items_to_be_public == false && azurerm_storage_account.cost_exports.min_tls_version == "TLS1_2"
    error_message = "Azure cost export storage must disable public items and require TLS 1.2"
  }

  assert {
    condition     = azurerm_postgresql_flexible_server.platform.public_network_access_enabled == false
    error_message = "Azure PostgreSQL Flexible Server must disable public network access"
  }
}
