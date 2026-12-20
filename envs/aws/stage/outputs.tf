output "eks_cluster_name" {
  description = "AWS stage EKS cluster name."
  value       = module.aws_landing_zone.eks_cluster_name
}

output "cur_bucket_name" {
  description = "AWS stage CUR 2.0 export bucket."
  value       = module.aws_landing_zone.cur_bucket_name
}
