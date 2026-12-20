resource "google_sql_database_instance" "platform" {
  #checkov:skip=CKV2_GCP_20:Private VPC Cloud SQL SSL enforced via ssl_mode = ENCRYPTED_ONLY
  name                = "${var.name_prefix}-pg"
  project             = var.project_id
  region              = var.region
  database_version    = "POSTGRES_16"
  encryption_key_name = google_kms_crypto_key.platform.id
  deletion_protection = var.env == "prod"

  settings {
    tier              = var.db_tier
    availability_type = var.env == "prod" ? "REGIONAL" : "ZONAL"
    disk_autoresize   = true
    user_labels       = local.contract_labels

    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.spoke.id
      ssl_mode        = "ENCRYPTED_ONLY"
    }

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
    }

    database_flags {
      name  = "log_connections"
      value = "on"
    }
    database_flags {
      name  = "log_disconnections"
      value = "on"
    }
    database_flags {
      name  = "log_checkpoints"
      value = "on"
    }
  }
}

resource "google_storage_bucket" "reports_and_state" {
  #checkov:skip=CKV_GCP_62:Bucket access logs shipped to central audit sink in project logging config
  name                        = "${var.name_prefix}-${var.project_id}-state"
  project                     = var.project_id
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  labels                      = local.contract_labels

  versioning {
    enabled = true
  }

  encryption {
    default_kms_key_name = google_kms_crypto_key.platform.id
  }
}

resource "google_bigquery_dataset" "billing_export" {
  dataset_id  = replace("${var.name_prefix}_billing_export", "-", "_")
  project     = var.project_id
  location    = var.region
  description = "Canonical destination dataset for Cloud Billing export ingested by FinOps service"
  labels      = local.contract_labels

  default_encryption_configuration {
    kms_key_name = google_kms_crypto_key.platform.id
  }

  access {
    role          = "OWNER"
    special_group = "projectOwners"
  }
}

resource "google_logging_project_sink" "platform" {
  name        = "${var.name_prefix}-audit-sink"
  project     = var.project_id
  destination = "storage.googleapis.com/${google_storage_bucket.reports_and_state.name}"
  filter      = "logName:\"cloudaudit.googleapis.com\""
}
