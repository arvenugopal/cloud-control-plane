mock_provider "google" {}

run "gcp_landing_zone_security_defaults" {
  command = plan

  variables {
    name_prefix     = "ccp-prod-cloud-control-plane"
    project_id      = "ccp-platform-prod-0001"
    region          = "asia-southeast1"
    env             = "prod"
    owner           = "platform-core"
    cost_center     = "cc-1001"
    gcp_labels      = { owner = "platform-core", cost_center = "cc-1001", env = "prod", app = "cloud-control-plane" }
    hub_cidr        = "10.32.0.0/18"
    spoke_app_cidr  = "10.32.64.0/18"
    spoke_data_cidr = "10.32.128.0/18"
  }

  assert {
    condition     = google_container_cluster.management.private_cluster_config[0].enable_private_nodes == true && google_container_cluster.management.private_cluster_config[0].enable_private_endpoint == true
    error_message = "GKE management cluster must keep both nodes and endpoint private"
  }

  assert {
    condition     = google_storage_bucket.reports_and_state.public_access_prevention == "enforced" && google_storage_bucket.reports_and_state.uniform_bucket_level_access == true
    error_message = "GCS bucket must enforce public_access_prevention and uniform access"
  }

  assert {
    condition     = google_sql_database_instance.platform.settings[0].ip_configuration[0].ipv4_enabled == false
    error_message = "Cloud SQL must disable public IPv4 access"
  }
}
