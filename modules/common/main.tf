locals {
  name_prefix = "ccp-${var.env}-${var.app}"

  tags = {
    owner       = var.owner
    cost_center = var.cost_center
    env         = var.env
    app         = var.app
    managed_by  = "terraform"
  }

  # GCP labels permit lowercase letters, digits, underscores, and hyphens.
  gcp_labels = {
    owner       = replace(lower(var.owner), "/[^a-z0-9_-]/", "-")
    cost_center = replace(lower(var.cost_center), "/[^a-z0-9_-]/", "-")
    env         = replace(lower(var.env), "/[^a-z0-9_-]/", "-")
    app         = replace(lower(var.app), "/[^a-z0-9_-]/", "-")
    managed_by  = "terraform"
  }

  sizing_matrix = {
    small = {
      aws   = { instance_type = "t3.medium", min_size = 2, desired_size = 2, max_size = 4, db_class = "db.t4g.medium" }
      azure = { vm_size = "Standard_D2s_v5", node_count = 2, db_sku = "GP_Standard_D2s_v3" }
      gcp   = { machine_type = "e2-standard-2", node_count = 2, db_tier = "db-custom-2-7680" }
    }
    medium = {
      aws   = { instance_type = "m6i.large", min_size = 3, desired_size = 3, max_size = 6, db_class = "db.m6g.large" }
      azure = { vm_size = "Standard_D4s_v5", node_count = 3, db_sku = "GP_Standard_D4s_v3" }
      gcp   = { machine_type = "e2-standard-4", node_count = 3, db_tier = "db-custom-4-16384" }
    }
    large = {
      aws   = { instance_type = "m6i.xlarge", min_size = 4, desired_size = 5, max_size = 10, db_class = "db.m6g.xlarge" }
      azure = { vm_size = "Standard_D8s_v5", node_count = 4, db_sku = "GP_Standard_D8s_v3" }
      gcp   = { machine_type = "e2-standard-8", node_count = 4, db_tier = "db-custom-8-32768" }
    }
  }

  hub_cidr        = cidrsubnet(var.cidr, 2, 0)
  spoke_app_cidr  = cidrsubnet(var.cidr, 2, 1)
  spoke_data_cidr = cidrsubnet(var.cidr, 2, 2)
}
