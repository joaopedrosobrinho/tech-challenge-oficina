terraform {
  required_version = ">= 1.10"
  backend "s3" {}
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}
provider "aws" { region = var.region }
variable "region" { default = "us-east-1" }
variable "environment" {
  type = string
  validation {
    condition     = contains(["homologacao", "producao"], var.environment)
    error_message = "Ambiente inválido."
  }
}
variable "vpc_id" { type = string }
variable "private_subnet_ids" { type = list(string) }
variable "node_security_group_id" { type = string }
variable "lambda_security_group_id" { type = string }
resource "aws_db_subnet_group" "main" {
  name       = "oficina-${var.environment}"
  subnet_ids = var.private_subnet_ids
}
resource "aws_security_group" "database" {
  name   = "oficina-${var.environment}-db"
  vpc_id = var.vpc_id
  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [var.node_security_group_id, var.lambda_security_group_id]
  }
}
resource "aws_db_parameter_group" "main" {
  name   = "oficina-${var.environment}"
  family = "postgres16"
  parameter {
    name  = "rds.force_ssl"
    value = "1"
  }
}
resource "aws_db_instance" "main" {
  identifier                      = "oficina-${var.environment}"
  engine                          = "postgres"
  engine_version                  = "16"
  instance_class                  = "db.t4g.micro"
  allocated_storage               = 20
  max_allocated_storage           = 100
  storage_encrypted               = true
  db_name                         = "oficina"
  username                        = "oficina_admin"
  manage_master_user_password     = true
  multi_az                        = var.environment == "producao"
  publicly_accessible             = false
  db_subnet_group_name            = aws_db_subnet_group.main.name
  vpc_security_group_ids          = [aws_security_group.database.id]
  parameter_group_name            = aws_db_parameter_group.main.name
  backup_retention_period         = 7
  deletion_protection             = true
  skip_final_snapshot             = false
  final_snapshot_identifier       = "oficina-${var.environment}-final"
  auto_minor_version_upgrade      = true
  enabled_cloudwatch_logs_exports = ["postgresql", "upgrade"]
  lifecycle { prevent_destroy = true }
}
output "host" { value = aws_db_instance.main.address }
output "master_secret_arn" { value = aws_db_instance.main.master_user_secret[0].secret_arn }
