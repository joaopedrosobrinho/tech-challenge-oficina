# Bootstrap executado uma vez, por identidade administrativa local (AWS SSO).
# Depois, todos os deploys usam OIDC. O estado inicial é local e deve ser guardado.
terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}
provider "aws" { region = var.region }
variable "region" { default = "us-east-1" }
variable "github_owner" { type = string }
variable "state_bucket" { type = string }
variable "existing_oidc_provider_arn" {
  type        = string
  default     = ""
  description = "Informe se o provedor GitHub OIDC já existe na conta."
}
locals {
  repositories = {
    app        = "tech-challenge-oficina"
    lambda     = "oficina-lambda"
    kubernetes = "oficina-kubernetes"
    database   = "oficina-database"
  }
  deployments = { for pair in setproduct(keys(local.repositories), ["homologacao", "producao"]) :
  "${pair[0]}-${pair[1]}" => { component = pair[0], environment = pair[1] } }
  actions = {
    app        = ["eks:DescribeCluster", "secretsmanager:GetSecretValue", "ecr:GetAuthorizationToken", "ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart", "ecr:CompleteLayerUpload", "ecr:PutImage", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
    kubernetes = ["eks:*", "ec2:*", "elasticloadbalancing:*", "autoscaling:*", "ecr:*", "logs:*", "iam:CreateRole", "iam:DeleteRole", "iam:GetRole", "iam:UpdateAssumeRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies", "iam:AttachRolePolicy", "iam:DetachRolePolicy", "iam:PutRolePolicy", "iam:DeleteRolePolicy", "iam:GetRolePolicy", "iam:PassRole", "iam:TagRole", "iam:ListInstanceProfilesForRole", "iam:CreateServiceLinkedRole"]
    database   = ["rds:*", "ec2:Describe*", "ec2:CreateSecurityGroup", "ec2:DeleteSecurityGroup", "ec2:AuthorizeSecurityGroupIngress", "ec2:RevokeSecurityGroupIngress", "ec2:AuthorizeSecurityGroupEgress", "ec2:RevokeSecurityGroupEgress", "ec2:CreateTags", "ec2:DeleteTags", "secretsmanager:CreateSecret", "secretsmanager:TagResource", "secretsmanager:DescribeSecret", "kms:DescribeKey", "iam:CreateServiceLinkedRole"]
    lambda     = ["lambda:*", "apigateway:*", "events:*", "logs:*", "cloudwatch:*", "ec2:Describe*", "ec2:CreateNetworkInterface", "ec2:DeleteNetworkInterface", "iam:CreateRole", "iam:DeleteRole", "iam:GetRole", "iam:UpdateAssumeRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies", "iam:AttachRolePolicy", "iam:DetachRolePolicy", "iam:PutRolePolicy", "iam:DeleteRolePolicy", "iam:GetRolePolicy", "iam:PassRole", "iam:TagRole", "iam:ListInstanceProfilesForRole", "iam:CreateServiceLinkedRole"]
  }
}
resource "aws_s3_bucket" "state" {
  bucket = var.state_bucket
  lifecycle { prevent_destroy = true }
}
resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id
  versioning_configuration { status = "Enabled" }
}
resource "aws_s3_bucket_server_side_encryption_configuration" "state" {
  bucket = aws_s3_bucket.state.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}
resource "aws_s3_bucket_public_access_block" "state" {
  bucket                  = aws_s3_bucket.state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_policy" "tls" {
  bucket = aws_s3_bucket.state.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect    = "Deny", Principal = "*", Action = "s3:*",
    Resource  = [aws_s3_bucket.state.arn, "${aws_s3_bucket.state.arn}/*"],
    Condition = { Bool = { "aws:SecureTransport" = "false" } }
  }] })
}
resource "aws_iam_openid_connect_provider" "github" {
  count          = var.existing_oidc_provider_arn == "" ? 1 : 0
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}
resource "aws_iam_role" "deploy" {
  for_each = local.deployments
  name     = "oficina-ci-${each.key}"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect    = "Allow", Action = "sts:AssumeRoleWithWebIdentity",
    Principal = { Federated = var.existing_oidc_provider_arn == "" ? aws_iam_openid_connect_provider.github[0].arn : var.existing_oidc_provider_arn },
    Condition = { StringEquals = {
      "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com",
      "token.actions.githubusercontent.com:sub" = "repo:${var.github_owner}/${local.repositories[each.value.component]}:environment:${each.value.environment}"
    } }
  }] })
}
resource "aws_iam_role_policy" "deploy" {
  for_each = local.deployments
  role     = aws_iam_role.deploy[each.key].id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = local.actions[each.value.component], Resource = "*" },
    { Effect = "Allow", Action = ["s3:ListBucket"], Resource = aws_s3_bucket.state.arn },
    { Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"], Resource = "${aws_s3_bucket.state.arn}/${each.value.component}/${each.value.environment}/*" }
  ] })
}
output "state_bucket" { value = aws_s3_bucket.state.id }
output "deploy_roles" { value = { for name, role in aws_iam_role.deploy : name => role.arn } }
