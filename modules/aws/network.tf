resource "aws_vpc" "hub" {
  cidr_block           = var.hub_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(var.tags, {
    Name = "${var.name_prefix}-hub-vpc"
    tier = "hub"
  })
}

resource "aws_default_security_group" "hub" {
  vpc_id = aws_vpc.hub.id
  tags   = merge(var.tags, { Name = "${var.name_prefix}-hub-default-sg-locked" })
}

resource "aws_vpc" "spoke" {
  cidr_block           = var.spoke_app_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(var.tags, {
    Name = "${var.name_prefix}-spoke-vpc"
    tier = "spoke"
  })
}

resource "aws_default_security_group" "spoke" {
  vpc_id = aws_vpc.spoke.id
  tags   = merge(var.tags, { Name = "${var.name_prefix}-spoke-default-sg-locked" })
}

resource "aws_subnet" "hub_private" {
  count                   = 2
  vpc_id                  = aws_vpc.hub.id
  cidr_block              = cidrsubnet(var.hub_cidr, 2, count.index)
  availability_zone       = "${var.region}${count.index == 0 ? "a" : "b"}"
  map_public_ip_on_launch = false

  tags = merge(var.tags, {
    Name = "${var.name_prefix}-hub-private-${count.index + 1}"
  })
}

resource "aws_subnet" "spoke_app" {
  count                   = 2
  vpc_id                  = aws_vpc.spoke.id
  cidr_block              = cidrsubnet(var.spoke_app_cidr, 2, count.index)
  availability_zone       = "${var.region}${count.index == 0 ? "a" : "b"}"
  map_public_ip_on_launch = false

  tags = merge(var.tags, {
    Name                     = "${var.name_prefix}-spoke-app-${count.index + 1}"
    "kubernetes.io/role/elb" = "0"
  })
}

locals {
  contract_tags = merge({
    owner       = var.owner
    cost_center = var.cost_center
    env         = var.env
    app         = var.app
  }, var.tags)
}

resource "aws_vpc_ipv4_cidr_block_association" "spoke_data" {
  vpc_id     = aws_vpc.spoke.id
  cidr_block = var.spoke_data_cidr
}

resource "aws_subnet" "spoke_data" {
  count                   = 2
  vpc_id                  = aws_vpc.spoke.id
  cidr_block              = cidrsubnet(aws_vpc_ipv4_cidr_block_association.spoke_data.cidr_block, 2, count.index)
  availability_zone       = "${var.region}${count.index == 0 ? "a" : "b"}"
  map_public_ip_on_launch = false

  tags = merge(local.contract_tags, {
    Name = "${var.name_prefix}-spoke-data-${count.index + 1}"
  })
}

resource "aws_vpc_peering_connection" "hub_to_spoke" {
  vpc_id      = aws_vpc.hub.id
  peer_vpc_id = aws_vpc.spoke.id
  auto_accept = true

  tags = merge(var.tags, {
    Name = "${var.name_prefix}-hub-spoke-peering"
  })
}

data "aws_iam_policy_document" "vpc_flow_logs_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["vpc-flow-logs.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "vpc_flow_logs" {
  name               = "${var.name_prefix}-vpc-flow-logs-role"
  assume_role_policy = data.aws_iam_policy_document.vpc_flow_logs_assume.json
  tags               = var.tags
}

data "aws_iam_policy_document" "vpc_flow_logs_write" {
  statement {
    actions = [
      "logs:CreateLogStream",
      "logs:PutLogEvents",
      "logs:DescribeLogGroups",
      "logs:DescribeLogStreams",
    ]
    resources = ["${aws_cloudwatch_log_group.platform.arn}:*"]
  }
}

resource "aws_iam_role_policy" "vpc_flow_logs" {
  name   = "${var.name_prefix}-vpc-flow-logs-policy"
  role   = aws_iam_role.vpc_flow_logs.id
  policy = data.aws_iam_policy_document.vpc_flow_logs_write.json
}

resource "aws_flow_log" "hub" {
  iam_role_arn    = aws_iam_role.vpc_flow_logs.arn
  log_destination = aws_cloudwatch_log_group.platform.arn
  traffic_type    = "ALL"
  vpc_id          = aws_vpc.hub.id
  tags            = var.tags
}

resource "aws_flow_log" "spoke" {
  iam_role_arn    = aws_iam_role.vpc_flow_logs.arn
  log_destination = aws_cloudwatch_log_group.platform.arn
  traffic_type    = "ALL"
  vpc_id          = aws_vpc.spoke.id
  tags            = var.tags
}
