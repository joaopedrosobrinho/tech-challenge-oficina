mock_provider "aws" {}

variables {
  environment              = "homologacao"
  vpc_id                   = "vpc-12345678"
  private_subnet_ids       = ["subnet-11111111", "subnet-22222222"]
  node_security_group_id   = "sg-11111111"
  lambda_security_group_id = "sg-22222222"
}

run "banco_privado" {
  command = plan
  assert {
    condition = (
      !aws_db_instance.main.publicly_accessible &&
      !aws_db_instance.main.multi_az &&
      aws_db_instance.main.storage_encrypted &&
      aws_db_instance.main.manage_master_user_password &&
      aws_db_instance.main.engine == "postgres"
    )
    error_message = "Confira a configuração do PostgreSQL de homologação."
  }
  assert {
    condition = length(aws_security_group.database.ingress) == 1 && alltrue([
      for regra in aws_security_group.database.ingress :
      regra.from_port == 5432 && regra.to_port == 5432 &&
      regra.security_groups == toset([var.node_security_group_id, var.lambda_security_group_id])
    ])
    error_message = "A porta 5432 deve atender aos grupos dos nós e das funções Lambda."
  }
}

run "banco_producao" {
  command = plan
  variables { environment = "producao" }
  assert {
    condition = (
      aws_db_instance.main.multi_az &&
      aws_db_instance.main.deletion_protection &&
      aws_db_instance.main.backup_retention_period >= 7 &&
      !aws_db_instance.main.skip_final_snapshot &&
      !aws_db_instance.main.publicly_accessible
    )
    error_message = "Produção exige Multi-AZ, acesso privado, proteção contra exclusão e backups."
  }
}
