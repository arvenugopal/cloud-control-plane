resource "aws_db_subnet_group" "platform" {
  name       = "${var.name_prefix}-db-subnets"
  subnet_ids = aws_subnet.spoke_data[*].id
  tags       = var.tags
}

resource "aws_security_group" "postgres" {
  name        = "${var.name_prefix}-rds-sg"
  description = "Allow PostgreSQL access strictly from EKS application subnets"
  vpc_id      = aws_vpc.spoke.id

  ingress {
    description = "PostgreSQL from spoke application subnets"
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = [var.spoke_app_cidr]
  }

  egress {
    description = "PostgreSQL outbound restricted to spoke VPC"
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = [var.spoke_app_cidr]
  }

  tags = var.tags
}

data "aws_iam_policy_document" "rds_monitoring_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["monitoring.rds.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "rds_monitoring" {
  name               = "${var.name_prefix}-rds-monitoring-role"
  assume_role_policy = data.aws_iam_policy_document.rds_monitoring_assume.json
  tags               = var.tags
}

resource "aws_iam_role_policy_attachment" "rds_monitoring" {
  role       = aws_iam_role.rds_monitoring.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonRDSEnhancedMonitoringRole"
}

resource "aws_db_parameter_group" "postgres" {
  name        = "${var.name_prefix}-pg16"
  family      = "postgres16"
  description = "Audit and query logging parameters for PostgreSQL 16"

  parameter {
    name  = "log_statement"
    value = "ddl"
  }

  parameter {
    name  = "log_min_duration_statement"
    value = "1000"
  }

  parameter {
    name  = "rds.force_ssl"
    value = "1"
  }

  tags = var.tags
}

resource "aws_db_instance" "platform" {
  #checkov:skip=CKV_AWS_157:Multi-AZ is enabled via var.env == "prod" and disabled in dev/stage
  #checkov:skip=CKV_AWS_293:Deletion protection is enabled via var.env == "prod"
  identifier                          = "${var.name_prefix}-pg"
  engine                              = "postgres"
  engine_version                      = "16.4"
  instance_class                      = var.db_instance_class
  parameter_group_name                = aws_db_parameter_group.postgres.name
  allocated_storage                   = 50
  max_allocated_storage               = 200
  db_name                             = "controlplane"
  username                            = "ccpadmin"
  manage_master_user_password         = true
  storage_encrypted                   = true
  kms_key_id                          = aws_kms_key.platform.arn
  publicly_accessible                 = false
  multi_az                            = var.env == "prod"
  vpc_security_group_ids              = [aws_security_group.postgres.id]
  db_subnet_group_name                = aws_db_subnet_group.platform.name
  iam_database_authentication_enabled = true
  backup_retention_period             = 7
  copy_tags_to_snapshot               = true
  auto_minor_version_upgrade          = true
  monitoring_interval                 = 60
  monitoring_role_arn                 = aws_iam_role.rds_monitoring.arn
  performance_insights_enabled        = true
  performance_insights_kms_key_id     = aws_kms_key.platform.arn
  enabled_cloudwatch_logs_exports     = ["postgresql", "upgrade"]
  deletion_protection                 = var.env == "prod"
  skip_final_snapshot                 = var.env != "prod"
  final_snapshot_identifier           = var.env == "prod" ? "${var.name_prefix}-final" : null
  tags                                = var.tags
}

resource "aws_s3_bucket" "access_logs" {
  #checkov:skip=CKV_AWS_144:Single-region access log target bucket
  #checkov:skip=CKV_AWS_18:Access log destination bucket does not self-log
  #checkov:skip=CKV2_AWS_62:Event notifications optional on access logs bucket
  bucket = "${var.name_prefix}-access-logs-${data.aws_caller_identity.current.account_id}"
  tags   = var.tags
}

resource "aws_s3_bucket_public_access_block" "access_logs" {
  bucket                  = aws_s3_bucket.access_logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "access_logs" {
  bucket = aws_s3_bucket.access_logs.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "access_logs" {
  bucket = aws_s3_bucket.access_logs.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.platform.arn
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "access_logs" {
  bucket = aws_s3_bucket.access_logs.id
  rule {
    id     = "expire-old-logs"
    status = "Enabled"
    filter {}
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
    expiration {
      days = 365
    }
  }
}

resource "aws_s3_bucket" "cur_exports" {
  #checkov:skip=CKV_AWS_144:Single-region CUR 2.0 export landing zone
  #checkov:skip=CKV2_AWS_62:CUR 2.0 ingestion runs on FinOps schedule
  bucket = "${var.name_prefix}-cur-exports-${data.aws_caller_identity.current.account_id}"
  tags   = var.tags
}

resource "aws_s3_bucket_public_access_block" "cur_exports" {
  bucket                  = aws_s3_bucket.cur_exports.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "cur_exports" {
  bucket = aws_s3_bucket.cur_exports.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "cur_exports" {
  bucket = aws_s3_bucket.cur_exports.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.platform.arn
    }
  }
}

resource "aws_s3_bucket_logging" "cur_exports" {
  bucket        = aws_s3_bucket.cur_exports.id
  target_bucket = aws_s3_bucket.access_logs.id
  target_prefix = "cur-exports/"
}

resource "aws_s3_bucket_lifecycle_configuration" "cur_exports" {
  bucket = aws_s3_bucket.cur_exports.id
  rule {
    id     = "cur-retention"
    status = "Enabled"
    filter {}
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
    transition {
      days          = 90
      storage_class = "STANDARD_IA"
    }
  }
}

resource "aws_athena_workgroup" "finops" {
  name = "${var.name_prefix}-finops-wg"

  configuration {
    enforce_workgroup_configuration = true
    result_configuration {
      output_location = "s3://${aws_s3_bucket.cur_exports.bucket}/athena-results/"
      encryption_configuration {
        encryption_option = "SSE_KMS"
        kms_key_arn       = aws_kms_key.platform.arn
      }
    }
  }

  tags = var.tags
}

resource "aws_glue_catalog_database" "cur" {
  name = replace("${var.name_prefix}_cur_db", "-", "_")
}
