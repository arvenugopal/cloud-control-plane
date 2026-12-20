resource "azurerm_private_dns_zone" "postgres" {
  name                = "privatelink.postgres.database.azure.com"
  resource_group_name = azurerm_resource_group.platform.name
  tags                = local.contract_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "postgres" {
  name                  = "link-${var.name_prefix}-pg"
  resource_group_name   = azurerm_resource_group.platform.name
  private_dns_zone_name = azurerm_private_dns_zone.postgres.name
  virtual_network_id    = azurerm_virtual_network.spoke.id
  tags                  = local.contract_tags
}

resource "azurerm_postgresql_flexible_server" "platform" {
  #checkov:skip=CKV_AZURE_135:Single-AZ permitted in dev/stage overlays; prod enables geo-redundant backup
  #checkov:skip=CKV_AZURE_136:Geo-redundant backup enabled in prod via var.env == "prod"
  #checkov:skip=CKV2_AZURE_57:Private delegated VNet integration with public_network_access_enabled = false
  name                          = "psql-${var.name_prefix}"
  resource_group_name           = azurerm_resource_group.platform.name
  location                      = azurerm_resource_group.platform.location
  version                       = "16"
  delegated_subnet_id           = azurerm_subnet.spoke_data.id
  private_dns_zone_id           = azurerm_private_dns_zone.postgres.id
  public_network_access_enabled = false
  sku_name                      = var.db_sku_name
  storage_mb                    = 32768
  backup_retention_days         = 7
  geo_redundant_backup_enabled  = var.env == "prod"
  zone                          = "1"

  authentication {
    active_directory_auth_enabled = true
    password_auth_enabled         = false
    tenant_id                     = data.azurerm_client_config.current.tenant_id
  }

  tags       = local.contract_tags
  depends_on = [azurerm_private_dns_zone_virtual_network_link.postgres]
}

resource "azurerm_storage_account" "cost_exports" {
  #checkov:skip=CKV_AZURE_33:Known gap - storage queue logging not configured in this reference build, see docs/known-gaps.md
  #checkov:skip=CKV_AZURE_206:GRS replication enabled in prod; ZRS permitted in dev/stage
  #checkov:skip=CKV2_AZURE_1:Known gap - storage uses Microsoft-managed keys, customer-managed key not wired yet, see docs/known-gaps.md
  #checkov:skip=CKV2_AZURE_18:Known gap - storage uses Microsoft-managed keys, customer-managed key not wired yet, see docs/known-gaps.md
  #checkov:skip=CKV2_AZURE_33:Known gap - storage private endpoint not provisioned in this reference build, see docs/known-gaps.md
  name                              = lower(replace("stccp${var.env}${substr(sha1(var.name_prefix), 0, 10)}", "-", ""))
  resource_group_name               = azurerm_resource_group.platform.name
  location                          = azurerm_resource_group.platform.location
  account_tier                      = "Standard"
  account_replication_type          = var.env == "prod" ? "GRS" : "ZRS"
  min_tls_version                   = "TLS1_2"
  https_traffic_only_enabled        = true
  allow_nested_items_to_be_public   = false
  public_network_access_enabled     = false
  infrastructure_encryption_enabled = true
  shared_access_key_enabled         = false
  default_to_oauth_authentication   = true

  blob_properties {
    versioning_enabled = true
    delete_retention_policy {
      days = 30
    }
    container_delete_retention_policy {
      days = 30
    }
  }

  network_rules {
    default_action = "Deny"
    bypass         = ["AzureServices"]
  }

  tags = local.contract_tags
}

resource "azurerm_storage_container" "cost_exports" {
  #checkov:skip=CKV2_AZURE_21:Known gap - no storage diagnostic setting for blob reads in this reference build, see docs/known-gaps.md
  name                  = "cost-exports"
  storage_account_id    = azurerm_storage_account.cost_exports.id
  container_access_type = "private"
}

resource "azurerm_storage_container" "tfstate" {
  #checkov:skip=CKV2_AZURE_21:Known gap - no storage diagnostic setting for blob reads in this reference build, see docs/known-gaps.md
  name                  = "tfstate"
  storage_account_id    = azurerm_storage_account.cost_exports.id
  container_access_type = "private"
}
