module "common" {
  source = "../../../modules/common"

  region       = var.region
  cidr         = var.cidr
  cluster_size = var.cluster_size
  env          = var.env
  owner        = var.owner
  cost_center  = var.cost_center
}

module "azure_landing_zone" {
  source = "../../../modules/azure"

  name_prefix     = module.common.name_prefix
  region          = var.region
  env             = var.env
  owner           = var.owner
  cost_center     = var.cost_center
  tags            = module.common.tags
  hub_cidr        = module.common.network_topology.hub_cidr
  spoke_app_cidr  = module.common.network_topology.spoke_app_cidr
  spoke_data_cidr = module.common.network_topology.spoke_data_cidr
  aks_vm_size     = module.common.cluster_sizing.azure.vm_size
  aks_node_count  = module.common.cluster_sizing.azure.node_count
  db_sku_name     = module.common.cluster_sizing.azure.db_sku
}
