module "common" {
  source = "../../../modules/common"

  region       = var.region
  cidr         = var.cidr
  cluster_size = var.cluster_size
  env          = var.env
  owner        = var.owner
  cost_center  = var.cost_center
}

module "aws_landing_zone" {
  source = "../../../modules/aws"

  name_prefix       = module.common.name_prefix
  region            = var.region
  env               = var.env
  owner             = var.owner
  cost_center       = var.cost_center
  tags              = module.common.tags
  hub_cidr          = module.common.network_topology.hub_cidr
  spoke_app_cidr    = module.common.network_topology.spoke_app_cidr
  spoke_data_cidr   = module.common.network_topology.spoke_data_cidr
  eks_instance_type = module.common.cluster_sizing.aws.instance_type
  eks_min_size      = module.common.cluster_sizing.aws.min_size
  eks_desired_size  = module.common.cluster_sizing.aws.desired_size
  eks_max_size      = module.common.cluster_sizing.aws.max_size
  db_instance_class = module.common.cluster_sizing.aws.db_class
}
