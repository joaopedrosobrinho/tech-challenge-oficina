mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = { account_id = "123456789012" }
  }
  mock_data "aws_availability_zones" {
    defaults = { names = ["us-east-1a", "us-east-1b"] }
  }
}

variables {
  environment      = "homologacao"
  ci_role_arn      = "arn:aws:iam::123456789012:role/oficina-ci-kubernetes-homologacao"
  app_role_arn     = "arn:aws:iam::123456789012:role/oficina-ci-app-homologacao"
  api_access_cidrs = ["192.0.2.1/32"]
}

run "acesso_explicito" {
  command = plan
  assert {
    condition = (
      !aws_eks_cluster.main.access_config[0].bootstrap_cluster_creator_admin_permissions &&
      aws_eks_access_entry.ci.principal_arn == var.ci_role_arn &&
      aws_eks_access_entry.app.principal_arn == var.app_role_arn &&
      aws_eks_access_policy_association.app.access_scope[0].type == "namespace"
    )
    error_message = "Confira as entradas de acesso do pipeline e da aplicação."
  }
}

run "nome_sem_arn" {
  command = plan
  variables { ci_role_arn = "oficina-ci-kubernetes-homologacao" }
  expect_failures = [aws_eks_cluster.main]
}

run "papel_de_outro_ambiente" {
  command = plan
  variables { app_role_arn = "arn:aws:iam::123456789012:role/oficina-ci-app-producao" }
  expect_failures = [aws_eks_cluster.main]
}

run "rede_invalida" {
  command = plan
  variables { api_access_cidrs = ["CIDR_DO_RUNNER"] }
  expect_failures = [var.api_access_cidrs]
}
