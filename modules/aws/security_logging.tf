data "aws_caller_identity" "current" {}

data "aws_iam_policy_document" "kms" {
  #checkov:skip=CKV_AWS_109:KMS key policies scope permissions to the key itself using resources = [*]
  #checkov:skip=CKV_AWS_111:KMS key policies scope root administration to the key itself
  #checkov:skip=CKV_AWS_356:AWS KMS key policy specification requires resources = [*] referencing self
  statement {
    sid     = "EnableRootAdministration"
    actions = ["kms:*"]
    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${data.aws_caller_identity.current.account_id}:root"]
    }
    resources = ["*"]
  }

  statement {
    sid = "AllowCloudWatchLogsEncryption"
    actions = [
      "kms:Encrypt*",
      "kms:Decrypt*",
      "kms:ReEncrypt*",
      "kms:GenerateDataKey*",
      "kms:Describe*",
    ]
    principals {
      type        = "Service"
      identifiers = ["logs.${var.region}.amazonaws.com"]
    }
    resources = ["*"]
    condition {
      test     = "ArnLike"
      variable = "kms:EncryptionContext:aws:logs:arn"
      values   = ["arn:aws:logs:${var.region}:${data.aws_caller_identity.current.account_id}:*"]
    }
  }
}

resource "aws_kms_key" "platform" {
  description             = "Customer-managed key for ${var.name_prefix} platform encryption"
  deletion_window_in_days = 30
  enable_key_rotation     = true
  policy                  = data.aws_iam_policy_document.kms.json
  tags                    = var.tags
}

resource "aws_kms_alias" "platform" {
  name          = "alias/${var.name_prefix}-cmk"
  target_key_id = aws_kms_key.platform.key_id
}

resource "aws_cloudwatch_log_group" "platform" {
  name              = "/platform/${var.name_prefix}"
  retention_in_days = 365
  kms_key_id        = aws_kms_key.platform.arn
  tags              = var.tags
}

resource "aws_secretsmanager_secret" "finops_db" {
  #checkov:skip=CKV2_AWS_57:Known gap - no rotation Lambda in this reference build, see docs/known-gaps.md
  name                    = "${var.name_prefix}/finops-db-config"
  kms_key_id              = aws_kms_key.platform.arn
  recovery_window_in_days = 30
  tags                    = var.tags
}

resource "aws_iam_openid_connect_provider" "github" {
  url             = "https://token.actions.githubusercontent.com"
  client_id_list  = ["sts.amazonaws.com"]
  thumbprint_list = ["6938fd4d98bab03faadb97b34396831e3780aea1"]
  tags            = var.tags
}

data "aws_iam_policy_document" "ci_oidc_assume" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringLike"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:${var.github_repository}:ref:refs/heads/main"]
    }
  }
}

resource "aws_iam_role" "ci_oidc" {
  name               = "${var.name_prefix}-ci-oidc-role"
  assume_role_policy = data.aws_iam_policy_document.ci_oidc_assume.json
  tags               = var.tags
}
