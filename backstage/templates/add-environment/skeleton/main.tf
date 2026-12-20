module "common" {
  source = "../../../modules/common"

  region       = "${{ values.region }}"
  cidr         = "${{ values.cidr }}"
  cluster_size = "${{ values.clusterSize }}"
  env          = "${{ values.env }}"
  owner        = "${{ values.owner }}"
  cost_center  = "${{ values.costCenter }}"
}
