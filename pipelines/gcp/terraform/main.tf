resource "google_cloudbuildv2_connection" "github" {
  project  = var.project_id
  location = var.region
  name     = "github-arvenugopal"

  github_config {
    app_installation_id = var.github_app_installation_id
    authorizer_credential {
      oauth_token_secret_version = var.github_secret_version
    }
  }
}

resource "google_cloudbuildv2_repository" "repo" {
  project           = var.project_id
  location          = var.region
  name              = "cloud-control-plane"
  parent_connection = google_cloudbuildv2_connection.github.id
  remote_uri        = "https://github.com/${var.github_repository}.git"
}

resource "google_cloudbuild_trigger" "validate" {
  project         = var.project_id
  location        = var.region
  name            = "ccp-gcp-validate"
  filename        = "pipelines/gcp/cloudbuild-validate.yaml"
  service_account = "projects/${var.project_id}/serviceAccounts/${var.ci_service_account_email}"

  repository_event_config {
    repository = google_cloudbuildv2_repository.repo.id
    pull_request {
      branch = "^main$"
    }
  }
}

resource "google_cloudbuild_trigger" "plan" {
  project         = var.project_id
  location        = var.region
  name            = "ccp-gcp-plan"
  filename        = "pipelines/gcp/cloudbuild-plan.yaml"
  service_account = "projects/${var.project_id}/serviceAccounts/${var.ci_service_account_email}"

  repository_event_config {
    repository = google_cloudbuildv2_repository.repo.id
    push {
      branch = "^main$"
    }
  }
}

resource "google_cloudbuild_trigger" "apply_prod" {
  project         = var.project_id
  location        = var.region
  name            = "ccp-gcp-apply-prod"
  filename        = "pipelines/gcp/cloudbuild-apply.yaml"
  service_account = "projects/${var.project_id}/serviceAccounts/${var.ci_service_account_email}"

  approval_config {
    approval_required = true
  }

  repository_event_config {
    repository = google_cloudbuildv2_repository.repo.id
    push {
      branch = "^main$"
    }
  }
}

resource "google_clouddeploy_target" "gke" {
  for_each         = toset(["dev", "stage", "prod"])
  project          = var.project_id
  location         = var.region
  name             = "gke-${each.key}"
  description      = "GKE target ${each.key}"
  require_approval = each.key == "prod"

  gke {
    cluster = "projects/${var.project_id}/locations/${var.region}/clusters/ccp-${each.key}-cloud-control-plane-gke"
  }

  execution_configs {
    usages          = ["RENDER", "DEPLOY"]
    service_account = var.ci_service_account_email
  }
}

resource "google_clouddeploy_delivery_pipeline" "services" {
  project     = var.project_id
  location    = var.region
  name        = "ccp-services-pipeline"
  description = "Progressive GKE Cloud Deploy pipeline with prod approval"

  serial_pipeline {
    stages {
      target_id = google_clouddeploy_target.gke["dev"].name
      profiles  = ["dev"]
    }
    stages {
      target_id = google_clouddeploy_target.gke["stage"].name
      profiles  = ["stage"]
    }
    stages {
      target_id = google_clouddeploy_target.gke["prod"].name
      profiles  = ["prod"]
    }
  }
}
