mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = {
      account_id = "123456789012"
      arn        = "arn:aws:iam::123456789012:root"
      user_id    = "AIDAMOCKEXAMPLE"
    }
  }
  mock_data "aws_iam_policy_document" {
    defaults = {
      json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}"
    }
  }
}

run "aws_landing_zone_security_defaults" {
  command = plan

  variables {
    name_prefix     = "ccp-prod-cloud-control-plane"
    region          = "ap-southeast-1"
    env             = "prod"
    owner           = "platform-core"
    cost_center     = "cc-1001"
    tags            = { owner = "platform-core", cost_center = "cc-1001", env = "prod", app = "cloud-control-plane" }
    hub_cidr        = "10.12.0.0/18"
    spoke_app_cidr  = "10.12.64.0/18"
    spoke_data_cidr = "10.12.128.0/18"
  }

  assert {
    condition     = aws_db_instance.platform.storage_encrypted == true && aws_db_instance.platform.publicly_accessible == false
    error_message = "RDS instance must be private and KMS-encrypted"
  }

  assert {
    condition     = aws_kms_key.platform.enable_key_rotation == true
    error_message = "KMS customer-managed key must enable automatic rotation"
  }

  assert {
    condition     = aws_s3_bucket_public_access_block.cur_exports.block_public_acls == true && aws_s3_bucket_public_access_block.cur_exports.restrict_public_buckets == true
    error_message = "CUR S3 bucket must block all public access"
  }

  assert {
    condition     = aws_eks_cluster.management.vpc_config[0].endpoint_private_access == true && aws_eks_cluster.management.vpc_config[0].endpoint_public_access == false
    error_message = "Management EKS endpoint must remain private"
  }
}
