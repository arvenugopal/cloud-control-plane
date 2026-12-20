module "common" {
  source = "../../../modules/common"

  region       = var.region
  cidr         = var.cidr
  cluster_size = var.cluster_size
  env          = var.env
  owner        = var.owner
  cost_center  = var.cost_center
}

module "gcp_landing_zone" {
  source = "../../../modules/gcp"

  name_prefix      = module.common.name_prefix
  project_id       = var.project_id
  region           = var.region
  env              = var.env
  owner            = var.owner
  cost_center      = var.cost_center
  gcp_labels       = module.common.gcp_labels
  hub_cidr         = module.common.network_topology.hub_cidr
  spoke_app_cidr   = module.common.network_topology.spoke_app_cidr
  spoke_data_cidr  = module.common.network_topology.spoke_data_cidr
  gke_machine_type = module.common.cluster_sizing.gcp.machine_type
  gke_node_count   = module.common.cluster_sizing.gcp.node_count
  db_tier          = module.common.cluster_sizing.gcp.db_tier
}
