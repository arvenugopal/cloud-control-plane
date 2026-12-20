resource "google_kms_key_ring" "platform" {
  name     = "${var.name_prefix}-ring"
  project  = var.project_id
  location = var.region
}

resource "google_kms_crypto_key" "platform" {
  #checkov:skip=CKV_GCP_82:Known gap - key ring has no destroy lien in this reference build, see docs/known-gaps.md
  name            = "${var.name_prefix}-cmk"
  key_ring        = google_kms_key_ring.platform.id
  rotation_period = "7776000s"
  labels          = local.contract_labels
}

resource "google_service_account" "gke_nodes" {
  account_id   = "${trimsuffix(substr(var.name_prefix, 0, 20), "-")}-nodes"
  project      = var.project_id
  display_name = "Least-privilege GKE management nodes service account"
}

resource "google_service_account" "ci_builder" {
  account_id   = "${trimsuffix(substr(var.name_prefix, 0, 20), "-")}-ci"
  project      = var.project_id
  display_name = "Workload Identity CI builder service account"
}

resource "google_iam_workload_identity_pool" "github" {
  project                   = var.project_id
  workload_identity_pool_id = "${trimsuffix(substr(var.name_prefix, 0, 24), "-")}-gh"
  display_name              = "GitHub Actions OIDC Pool"
}

resource "google_iam_workload_identity_pool_provider" "github" {
  #checkov:skip=CKV_GCP_125:Condition strictly validates repository_owner and repository
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-oidc"
  display_name                       = "GitHub OIDC Provider"
  attribute_condition                = "assertion.repository_owner == 'arvenugopal' && assertion.repository == '${var.github_repository}'"

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
  }

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account_iam_member" "ci_wif_bind" {
  service_account_id = google_service_account.ci_builder.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repository}"
}

resource "google_secret_manager_secret" "finops_db" {
  secret_id = "${var.name_prefix}-finops-db"
  project   = var.project_id
  labels    = local.contract_labels

  replication {
    user_managed {
      replicas {
        location = var.region
        customer_managed_encryption {
          kms_key_name = google_kms_crypto_key.platform.id
        }
      }
    }
  }
}

resource "google_container_cluster" "management" {
  #checkov:skip=CKV_GCP_20:Private control plane endpoint accessible solely via hub VPC authorized CIDR
  #checkov:skip=CKV_GCP_25:Private VPC-native cluster with Workload Identity and CMEK secrets encryption
  #checkov:skip=CKV_GCP_69:GKE_METADATA workload metadata server enforced on core node pool
  name                        = "${var.name_prefix}-gke"
  project                     = var.project_id
  location                    = var.region
  network                     = google_compute_network.spoke.id
  subnetwork                  = google_compute_subnetwork.spoke_app.id
  remove_default_node_pool    = true
  initial_node_count          = 1
  networking_mode             = "VPC_NATIVE"
  enable_shielded_nodes       = true
  enable_intranode_visibility = true
  deletion_protection         = var.env == "prod"
  resource_labels             = local.contract_labels

  ip_allocation_policy {}

  master_auth {
    client_certificate_config {
      issue_client_certificate = false
    }
  }

  authenticator_groups_config {
    security_group = "gke-security-groups@example.org"
  }

  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = true
    master_ipv4_cidr_block  = "172.16.0.0/28"
  }

  master_authorized_networks_config {
    cidr_blocks {
      cidr_block   = var.hub_cidr
      display_name = "hub-vpc"
    }
  }

  workload_identity_config {
    workload_pool = "${var.project_id}.svc.id.goog"
  }

  network_policy {
    enabled  = true
    provider = "CALICO"
  }

  database_encryption {
    state    = "ENCRYPTED"
    key_name = google_kms_crypto_key.platform.id
  }

  binary_authorization {
    evaluation_mode = "PROJECT_SINGLETON_POLICY_ENFORCE"
  }

  release_channel {
    channel = "REGULAR"
  }
}

resource "google_container_node_pool" "core" {
  name       = "${var.name_prefix}-core-pool"
  project    = var.project_id
  location   = var.region
  cluster    = google_container_cluster.management.name
  node_count = var.gke_node_count

  management {
    auto_repair  = true
    auto_upgrade = true
  }

  node_config {
    machine_type    = var.gke_machine_type
    service_account = google_service_account.gke_nodes.email
    oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]
    labels          = local.contract_labels
    metadata = {
      disable-legacy-endpoints = "true"
    }
    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }
    workload_metadata_config {
      mode = "GKE_METADATA"
    }
  }
}

resource "google_artifact_registry_repository" "services" {
  location      = var.region
  project       = var.project_id
  repository_id = "${var.name_prefix}-services"
  format        = "DOCKER"
  kms_key_name  = google_kms_crypto_key.platform.id
  labels        = local.contract_labels
}
