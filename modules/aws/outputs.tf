output "hub_vpc_id" {
  description = "Hub VPC ID."
  value       = aws_vpc.hub.id
}

output "spoke_vpc_id" {
  description = "Spoke VPC ID."
  value       = aws_vpc.spoke.id
}

output "eks_cluster_name" {
  description = "Private management EKS cluster name."
  value       = aws_eks_cluster.management.name
}

output "eks_cluster_endpoint" {
  description = "Private EKS Kubernetes API endpoint."
  value       = aws_eks_cluster.management.endpoint
}

output "kms_key_arn" {
  description = "Platform KMS customer-managed key ARN."
  value       = aws_kms_key.platform.arn
}

output "ecr_repository_url" {
  description = "ECR repository URL for platform services."
  value       = aws_ecr_repository.services.repository_url
}

output "postgres_endpoint" {
  description = "Managed RDS PostgreSQL endpoint."
  value       = aws_db_instance.platform.endpoint
}

output "cur_bucket_name" {
  description = "S3 bucket storing AWS CUR 2.0 exports."
  value       = aws_s3_bucket.cur_exports.bucket
}

output "ci_oidc_role_arn" {
  description = "IAM role ARN assumed by OIDC CI pipelines."
  value       = aws_iam_role.ci_oidc.arn
}
