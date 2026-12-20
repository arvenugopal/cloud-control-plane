locals {
  contract_labels = merge({
    owner       = replace(lower(var.owner), "/[^a-z0-9_-]/", "-")
    cost_center = replace(lower(var.cost_center), "/[^a-z0-9_-]/", "-")
    env         = replace(lower(var.env), "/[^a-z0-9_-]/", "-")
    app         = replace(lower(var.app), "/[^a-z0-9_-]/", "-")
  }, var.gcp_labels)
}

resource "google_compute_network" "hub" {
  name                    = "${var.name_prefix}-hub-vpc"
  project                 = var.project_id
  auto_create_subnetworks = false
}

resource "google_compute_network" "spoke" {
  name                    = "${var.name_prefix}-spoke-vpc"
  project                 = var.project_id
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "hub_private" {
  name                     = "${var.name_prefix}-hub-subnet"
  project                  = var.project_id
  region                   = var.region
  network                  = google_compute_network.hub.id
  ip_cidr_range            = var.hub_cidr
  private_ip_google_access = true

  log_config {
    aggregation_interval = "INTERVAL_5_SEC"
    flow_sampling        = 0.5
    metadata             = "INCLUDE_ALL_METADATA"
  }
}

resource "google_compute_subnetwork" "spoke_app" {
  name                     = "${var.name_prefix}-spoke-app-subnet"
  project                  = var.project_id
  region                   = var.region
  network                  = google_compute_network.spoke.id
  ip_cidr_range            = var.spoke_app_cidr
  private_ip_google_access = true

  log_config {
    aggregation_interval = "INTERVAL_5_SEC"
    flow_sampling        = 0.5
    metadata             = "INCLUDE_ALL_METADATA"
  }
}

resource "google_compute_subnetwork" "spoke_data" {
  name                     = "${var.name_prefix}-spoke-data-subnet"
  project                  = var.project_id
  region                   = var.region
  network                  = google_compute_network.spoke.id
  ip_cidr_range            = var.spoke_data_cidr
  private_ip_google_access = true

  log_config {
    aggregation_interval = "INTERVAL_5_SEC"
    flow_sampling        = 0.5
    metadata             = "INCLUDE_ALL_METADATA"
  }
}

resource "google_compute_network_peering" "hub_to_spoke" {
  name         = "${var.name_prefix}-hub-to-spoke"
  network      = google_compute_network.hub.self_link
  peer_network = google_compute_network.spoke.self_link
}

resource "google_compute_network_peering" "spoke_to_hub" {
  name         = "${var.name_prefix}-spoke-to-hub"
  network      = google_compute_network.spoke.self_link
  peer_network = google_compute_network.hub.self_link
}

resource "google_compute_firewall" "hub_deny_ingress" {
  name          = "${var.name_prefix}-hub-deny-all-ingress"
  project       = var.project_id
  network       = google_compute_network.hub.id
  direction     = "INGRESS"
  priority      = 65534
  source_ranges = ["0.0.0.0/0"]

  deny {
    protocol = "all"
  }
}

resource "google_compute_firewall" "spoke_deny_ingress" {
  name          = "${var.name_prefix}-spoke-deny-all-ingress"
  project       = var.project_id
  network       = google_compute_network.spoke.id
  direction     = "INGRESS"
  priority      = 65534
  source_ranges = ["0.0.0.0/0"]

  deny {
    protocol = "all"
  }
}
