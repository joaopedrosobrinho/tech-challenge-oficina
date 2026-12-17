mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = { account_id = "123456789012" }
  }
}

variables {
  environment                = "homologacao"
  private_subnet_ids         = ["subnet-11111111", "subnet-22222222"]
  lambda_security_group_id   = "sg-11111111"
  gateway_security_group_id  = "sg-22222222"
  listener_arn               = "arn:aws:elasticloadbalancing:us-east-1:123456789012:listener/app/oficina/1234567890123456/1234567890123456"
  db_host                    = "db.example.org"
  auth_db_secret_arn         = "arn:aws:secretsmanager:us-east-1:123456789012:secret:auth-123456"
  notification_db_secret_arn = "arn:aws:secretsmanager:us-east-1:123456789012:secret:notificacao-123456"
  jwt_secret_arn             = "arn:aws:secretsmanager:us-east-1:123456789012:secret:jwt-123456"
  app_secret_arn             = "arn:aws:secretsmanager:us-east-1:123456789012:secret:app-123456"
  ses_from                   = "teste@example.org"
}

run "autenticacao" {
  command = plan
  assert {
    condition = (
      aws_apigatewayv2_route.auth.route_key == "POST /auth/cpf" &&
      aws_apigatewayv2_route.app["POST /api/auth/login"].authorization_type == "NONE" &&
      aws_apigatewayv2_route.app["ANY /api/{proxy+}"].authorization_type == "CUSTOM" &&
      aws_apigatewayv2_authorizer.jwt.authorizer_result_ttl_in_seconds == 0
    )
    error_message = "Confira o login e a autorização das rotas privadas sem cache."
  }
}

run "integracao_producao" {
  command = plan
  variables { environment = "producao" }
  assert {
    condition = (
      aws_apigatewayv2_integration.app.connection_type == "VPC_LINK" &&
      aws_apigatewayv2_integration.app.integration_uri == var.listener_arn &&
      aws_lambda_function.main["auth"].function_name != aws_lambda_function.main["notificacoes"].function_name
    )
    error_message = "Confira o listener privado e as funções de autenticação e notificação."
  }
}
