data "aws_caller_identity" "current" {}

data "aws_iam_policy_document" "pipeline_kms" {
  #checkov:skip=CKV_AWS_109:KMS key policies scope permissions to the key itself using resources = [*]
  #checkov:skip=CKV_AWS_111:KMS key policies scope root administration to the key itself
  #checkov:skip=CKV_AWS_356:AWS KMS key policy specification requires resources = [*] referencing self
  statement {
    sid     = "AllowAccountRootKMS"
    actions = ["kms:*"]
    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${data.aws_caller_identity.current.account_id}:root"]
    }
    resources = ["*"]
  }
}

resource "aws_kms_key" "pipeline" {
  description             = "KMS CMK encrypting CodePipeline S3 artifacts and CodeBuild logs"
  deletion_window_in_days = 30
  enable_key_rotation     = true
  policy                  = data.aws_iam_policy_document.pipeline_kms.json
  tags                    = var.tags
}

resource "aws_s3_bucket" "artifacts" {
  #checkov:skip=CKV_AWS_144:Single-region CI artifact bucket
  #checkov:skip=CKV_AWS_18:Artifact logging optional on ephemeral CI artifacts
  #checkov:skip=CKV2_AWS_62:Event notifications not required on CodePipeline artifact store
  bucket = "ccp-${var.env}-codepipeline-artifacts-${data.aws_caller_identity.current.account_id}"
  tags   = var.tags
}

resource "aws_s3_bucket_public_access_block" "artifacts" {
  bucket                  = aws_s3_bucket.artifacts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.pipeline.arn
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id
  rule {
    id     = "cleanup-pipeline-artifacts"
    status = "Enabled"
    filter {}
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
    expiration {
      days = 30
    }
  }
}

resource "aws_codeconnections_connection" "github" {
  name          = "ccp-${var.env}-github-conn"
  provider_type = "GitHub"
  tags          = var.tags
}

data "aws_iam_policy_document" "codebuild_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["codebuild.amazonaws.com"]
    }
  }
}

locals {
  stages = {
    validate = "pipelines/aws/buildspec-validate.yml"
    plan     = "pipelines/aws/buildspec-plan.yml"
    apply    = "pipelines/aws/buildspec-apply.yml"
    verify   = "pipelines/aws/buildspec-verify.yml"
  }
}

resource "aws_iam_role" "codebuild_stage" {
  for_each           = local.stages
  name               = "ccp-${var.env}-cb-${each.key}-role"
  assume_role_policy = data.aws_iam_policy_document.codebuild_assume.json
  tags               = var.tags
}

data "aws_iam_policy_document" "codebuild_base" {
  statement {
    actions   = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["arn:aws:logs:${var.region}:${data.aws_caller_identity.current.account_id}:log-group:/aws/codebuild/ccp-${var.env}-*:*"]
  }
  statement {
    actions   = ["s3:GetObject", "s3:PutObject", "s3:GetObjectVersion"]
    resources = ["${aws_s3_bucket.artifacts.arn}/*"]
  }
  statement {
    actions   = ["kms:Decrypt", "kms:GenerateDataKey"]
    resources = [aws_kms_key.pipeline.arn]
  }
  statement {
    sid       = "TerraformStateBucketList"
    actions   = ["s3:ListBucket"]
    resources = ["arn:aws:s3:::${var.tf_state_bucket}"]
  }
  statement {
    sid       = "TerraformStateObjects"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["arn:aws:s3:::${var.tf_state_bucket}/envs/aws/*"]
  }
  statement {
    sid       = "TerraformStateLock"
    actions   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:DeleteItem", "dynamodb:DescribeTable"]
    resources = ["arn:aws:dynamodb:${var.region}:${data.aws_caller_identity.current.account_id}:table/${var.tf_lock_table}"]
  }
}

resource "aws_iam_role_policy" "codebuild_stage" {
  for_each = local.stages
  name     = "ccp-${var.env}-cb-${each.key}-policy"
  role     = aws_iam_role.codebuild_stage[each.key].id
  policy   = data.aws_iam_policy_document.codebuild_base.json
}

# Validate, Plan and Verify only read the estate. Apply gets the reviewed deploy policies passed in
# apply_policy_arns and nothing else, so it fails closed until those policies exist.
locals {
  stage_policy_attachments = merge(
    { for s in ["validate", "plan", "verify"] : "${s}-readonly" => { stage = s, arn = "arn:aws:iam::aws:policy/ReadOnlyAccess" } },
    { for i, arn in var.apply_policy_arns : "apply-${i}" => { stage = "apply", arn = arn } }
  )
}

resource "aws_iam_role_policy_attachment" "codebuild_stage" {
  for_each   = local.stage_policy_attachments
  role       = aws_iam_role.codebuild_stage[each.value.stage].name
  policy_arn = each.value.arn
}

resource "aws_codebuild_project" "stage" {
  for_each       = local.stages
  name           = "ccp-${var.env}-${each.key}"
  service_role   = aws_iam_role.codebuild_stage[each.key].arn
  encryption_key = aws_kms_key.pipeline.arn
  tags           = var.tags

  artifacts {
    type = "CODEPIPELINE"
  }

  environment {
    compute_type    = "BUILD_GENERAL1_SMALL"
    image           = "aws/codebuild/standard:7.0"
    type            = "LINUX_CONTAINER"
    privileged_mode = false

    environment_variable {
      name  = "TARGET_ENV"
      value = "envs/aws/${var.env}"
    }

    environment_variable {
      name  = "TF_STATE_BUCKET"
      value = var.tf_state_bucket
    }

    environment_variable {
      name  = "TF_LOCK_TABLE"
      value = var.tf_lock_table
    }
  }

  source {
    type      = "CODEPIPELINE"
    buildspec = each.value
  }
}

data "aws_iam_policy_document" "codepipeline_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["codepipeline.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "codepipeline" {
  name               = "ccp-${var.env}-codepipeline-role"
  assume_role_policy = data.aws_iam_policy_document.codepipeline_assume.json
  tags               = var.tags
}

data "aws_iam_policy_document" "codepipeline_policy" {
  statement {
    actions   = ["codeconnections:UseConnection", "codestar-connections:UseConnection"]
    resources = [aws_codeconnections_connection.github.arn]
  }
  statement {
    actions   = ["s3:GetObject", "s3:PutObject", "s3:GetBucketVersioning"]
    resources = [aws_s3_bucket.artifacts.arn, "${aws_s3_bucket.artifacts.arn}/*"]
  }
  statement {
    actions   = ["codebuild:BatchGetBuilds", "codebuild:StartBuild"]
    resources = [for p in aws_codebuild_project.stage : p.arn]
  }
  statement {
    actions   = ["kms:Decrypt", "kms:GenerateDataKey"]
    resources = [aws_kms_key.pipeline.arn]
  }
}

resource "aws_iam_role_policy" "codepipeline" {
  name   = "ccp-${var.env}-codepipeline-policy"
  role   = aws_iam_role.codepipeline.id
  policy = data.aws_iam_policy_document.codepipeline_policy.json
}

resource "aws_codepipeline" "infra" {
  name           = "ccp-${var.env}-infra-pipeline"
  role_arn       = aws_iam_role.codepipeline.arn
  pipeline_type  = "V2"
  execution_mode = "QUEUED"
  tags           = var.tags

  artifact_store {
    location = aws_s3_bucket.artifacts.bucket
    type     = "S3"
    encryption_key {
      id   = aws_kms_key.pipeline.arn
      type = "KMS"
    }
  }

  stage {
    name = "Source"
    action {
      name             = "GitHub_Source"
      category         = "Source"
      owner            = "AWS"
      provider         = "CodeStarSourceConnection"
      version          = "1"
      output_artifacts = ["SourceArtifact"]
      configuration = {
        ConnectionArn        = aws_codeconnections_connection.github.arn
        FullRepositoryId     = var.github_repository
        BranchName           = var.branch_name
        OutputArtifactFormat = "CODE_ZIP"
      }
    }
  }

  stage {
    name = "Validate"
    action {
      name            = "Validate_Terraform_OPA"
      category        = "Build"
      owner           = "AWS"
      provider        = "CodeBuild"
      input_artifacts = ["SourceArtifact"]
      version         = "1"
      configuration = {
        ProjectName = aws_codebuild_project.stage["validate"].name
      }
    }
  }

  stage {
    name = "Plan"
    action {
      name             = "Plan_And_Hash"
      category         = "Build"
      owner            = "AWS"
      provider         = "CodeBuild"
      input_artifacts  = ["SourceArtifact"]
      output_artifacts = ["PlanArtifact"]
      namespace        = "PlanVars"
      version          = "1"
      configuration = {
        ProjectName = aws_codebuild_project.stage["plan"].name
      }
    }
  }

  stage {
    name = "Approve"
    action {
      name     = "Manual_Plan_Hash_Approval"
      category = "Approval"
      owner    = "AWS"
      provider = "Manual"
      version  = "1"
      configuration = {
        CustomData = "Review tfplan.summary.txt in PlanArtifact. Approving authorises exactly the plan with SHA-256 #{PlanVars.PLAN_SHA256}; Apply refuses any other plan file."
      }
    }
  }

  stage {
    name = "Apply"
    action {
      name            = "Apply_Verified_Plan_Hash"
      category        = "Build"
      owner           = "AWS"
      provider        = "CodeBuild"
      input_artifacts = ["SourceArtifact", "PlanArtifact"]
      version         = "1"
      configuration = {
        ProjectName   = aws_codebuild_project.stage["apply"].name
        PrimarySource = "SourceArtifact"

        EnvironmentVariables = jsonencode([{
          name  = "APPROVED_PLAN_SHA256"
          value = "#{PlanVars.PLAN_SHA256}"
          type  = "PLAINTEXT"
        }])
      }
    }
  }

  stage {
    name = "Verify"
    action {
      name            = "Verify_Smoke_And_Drift"
      category        = "Build"
      owner           = "AWS"
      provider        = "CodeBuild"
      input_artifacts = ["SourceArtifact"]
      version         = "1"
      configuration = {
        ProjectName = aws_codebuild_project.stage["verify"].name
      }
    }
  }
}
