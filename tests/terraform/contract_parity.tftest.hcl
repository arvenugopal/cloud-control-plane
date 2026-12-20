run "verifies_multi_cloud_sizing_symmetry" {
  command = plan

  variables {
    region       = "ap-southeast-1"
    cidr         = "10.40.0.0/16"
    cluster_size = "large"
    env          = "prod"
    owner        = "platform-core"
    cost_center  = "cc-1001"
  }

  assert {
    condition     = output.cluster_sizing.aws.desired_size >= 4 && output.cluster_sizing.azure.node_count >= 4 && output.cluster_sizing.gcp.node_count >= 4
    error_message = "Large cluster_size must scale all three clouds symmetrically"
  }
}
