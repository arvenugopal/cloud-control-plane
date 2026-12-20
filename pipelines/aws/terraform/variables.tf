variable "region" {
  description = "AWS deployment region for CodePipeline and CodeBuild."
  type        = string
  default     = "ap-southeast-1"
}

variable "env" {
  description = "Target environment name."
  type        = string
  default     = "dev"
}

variable "github_repository" {
  description = "GitHub full repository slug connected via AWS CodeConnections."
  type        = string
  default     = "arvenugopal/cloud-control-plane"
}

variable "branch_name" {
  description = "Git branch triggering the CodePipeline."
  type        = string
  default     = "main"
}

variable "tags" {
  description = "Mandatory governance tags."
  type        = map(string)
  default = {
    owner       = "platform-core"
    cost_center = "cc-1001"
    env         = "dev"
    app         = "cloud-control-plane"
  }
}

variable "tf_state_bucket" {
  description = "Existing S3 bucket holding Terraform state for envs/aws/*."
  type        = string
  default     = "ccp-dev-tfstate"
}

variable "tf_lock_table" {
  description = "Existing DynamoDB table used for Terraform state locking."
  type        = string
  default     = "ccp-dev-tflock"
}

variable "apply_policy_arns" {
  description = "Reviewed, scoped IAM policy ARNs for the Apply stage role. Empty means Apply can change nothing."
  type        = list(string)
  default     = []
}
