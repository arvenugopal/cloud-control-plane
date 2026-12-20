run "validates_common_contract_and_cidr_split" {
  command = plan

  variables {
    region       = "ap-southeast-1"
    cidr         = "10.10.0.0/16"
    cluster_size = "medium"
    env          = "stage"
    owner        = "payments-core"
    cost_center  = "cc-4210"
  }

  assert {
    condition     = output.name_prefix == "ccp-stage-cloud-control-plane"
    error_message = "Expected deterministic name_prefix ccp-stage-cloud-control-plane"
  }

  assert {
    condition     = output.network_topology.hub_cidr == "10.10.0.0/18"
    error_message = "Expected first /18 subnet for hub_cidr"
  }

  assert {
    condition     = output.tags["cost_center"] == "cc-4210" && output.tags["owner"] == "payments-core"
    error_message = "Expected mandatory tags populated from contract inputs"
  }
}

run "rejects_disallowed_region" {
  command = plan

  variables {
    region      = "ap-south-99"
    cidr        = "10.10.0.0/16"
    env         = "dev"
    owner       = "payments-core"
    cost_center = "cc-4210"
  }

  expect_failures = [var.region]
}

run "rejects_invalid_cost_center" {
  command = plan

  variables {
    region      = "ap-southeast-1"
    cidr        = "10.10.0.0/16"
    env         = "dev"
    owner       = "payments-core"
    cost_center = "finance"
  }

  expect_failures = [var.cost_center]
}
