terraform {
  required_version = ">= 1.9.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }

  # Configured dynamically with bucket, key, region, and lock settings at init time.
  backend "s3" {}
}

provider "aws" {
  region = var.region
}
