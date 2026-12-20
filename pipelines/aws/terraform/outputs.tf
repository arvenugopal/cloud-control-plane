output "codepipeline_arn" {
  description = "ARN of the AWS CodePipeline V2 infrastructure pipeline."
  value       = aws_codepipeline.infra.arn
}

output "codeconnections_arn" {
  description = "ARN of the GitHub AWS CodeConnections link."
  value       = aws_codeconnections_connection.github.arn
}
