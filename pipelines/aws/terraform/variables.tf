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
