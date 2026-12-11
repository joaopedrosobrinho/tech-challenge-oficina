terraform {
  required_version = ">= 1.10"
  backend "s3" {}
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}
provider "aws" { region = var.region }
variable "region" { default = "us-east-1" }
variable "environment" { type = string }
variable "private_subnet_ids" { type = list(string) }
variable "lambda_security_group_id" { type = string }
variable "gateway_security_group_id" { type = string }
variable "listener_arn" { type = string }
variable "db_host" { type = string }
variable "auth_db_secret_arn" { type = string }
variable "notification_db_secret_arn" { type = string }
variable "jwt_secret_arn" { type = string }
variable "ses_from" { type = string }
locals { name = "oficina-${var.environment}" }
resource "aws_iam_role" "lambda" {
  for_each           = toset(["auth", "notificacoes"])
  name               = "${local.name}-${each.key}"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Service = "lambda.amazonaws.com" }, Action = "sts:AssumeRole" }] })
}
resource "aws_iam_role_policy_attachment" "vpc" {
  for_each   = aws_iam_role.lambda
  role       = each.value.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}
data "aws_caller_identity" "current" {}
resource "aws_iam_role_policy" "auth" {
  role = aws_iam_role.lambda["auth"].id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["secretsmanager:GetSecretValue"], Resource = [var.auth_db_secret_arn, var.jwt_secret_arn] }
  ] })
}
resource "aws_iam_role_policy" "notifications" {
  role = aws_iam_role.lambda["notificacoes"].id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["secretsmanager:GetSecretValue"], Resource = [var.notification_db_secret_arn] },
    { Effect = "Allow", Action = ["ses:SendEmail"], Resource = "arn:aws:ses:${var.region}:${data.aws_caller_identity.current.account_id}:identity/${var.ses_from}" }
  ] })
}
resource "aws_cloudwatch_log_group" "lambda" {
  for_each          = aws_iam_role.lambda
  name              = "/aws/lambda/${local.name}-${each.key}"
  retention_in_days = 14
}
resource "aws_lambda_function" "main" {
  for_each                       = aws_iam_role.lambda
  function_name                  = "${local.name}-${each.key}"
  role                           = each.value.arn
  runtime                        = "python3.12"
  handler                        = "${each.key}.handler"
  filename                       = "${path.module}/../dist/function.zip"
  source_code_hash               = filebase64sha256("${path.module}/../dist/function.zip")
  memory_size                    = 256
  timeout                        = each.key == "auth" ? 15 : 60
  reserved_concurrent_executions = each.key == "auth" ? 10 : 1
  vpc_config {
    subnet_ids         = var.private_subnet_ids
    security_group_ids = [var.lambda_security_group_id]
  }
  environment {
    variables = {
      DB_HOST        = var.db_host
      DB_SECRET_ARN  = each.key == "auth" ? var.auth_db_secret_arn : var.notification_db_secret_arn
      JWT_SECRET_ARN = var.jwt_secret_arn
      SES_FROM       = var.ses_from
      RDS_CA_BUNDLE  = "/var/task/global-bundle.pem"
    }
  }
  depends_on = [aws_iam_role_policy_attachment.vpc, aws_cloudwatch_log_group.lambda]
}
resource "aws_cloudwatch_event_rule" "notifications" {
  name                = "${local.name}-notifications"
  schedule_expression = "rate(1 minute)"
}
resource "aws_cloudwatch_event_target" "notifications" {
  rule = aws_cloudwatch_event_rule.notifications.name
  arn  = aws_lambda_function.main["notificacoes"].arn
}
resource "aws_lambda_permission" "events" {
  statement_id  = "EventBridge"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.main["notificacoes"].function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.notifications.arn
}
resource "aws_apigatewayv2_api" "main" {
  name          = local.name
  protocol_type = "HTTP"
}
resource "aws_apigatewayv2_vpc_link" "main" {
  name               = local.name
  subnet_ids         = var.private_subnet_ids
  security_group_ids = [var.gateway_security_group_id]
}
resource "aws_apigatewayv2_integration" "auth" {
  api_id                 = aws_apigatewayv2_api.main.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.main["auth"].invoke_arn
  payload_format_version = "2.0"
}
resource "aws_apigatewayv2_route" "auth" {
  api_id    = aws_apigatewayv2_api.main.id
  route_key = "POST /auth/cpf"
  target    = "integrations/${aws_apigatewayv2_integration.auth.id}"
}
resource "aws_lambda_permission" "gateway" {
  statement_id  = "ApiGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.main["auth"].function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.main.execution_arn}/*/POST/auth/cpf"
}
resource "aws_apigatewayv2_integration" "app" {
  api_id             = aws_apigatewayv2_api.main.id
  integration_type   = "HTTP_PROXY"
  integration_method = "ANY"
  integration_uri    = var.listener_arn
  connection_type    = "VPC_LINK"
  connection_id      = aws_apigatewayv2_vpc_link.main.id
  request_parameters = { "overwrite:path" = "$request.path" }
}
resource "aws_apigatewayv2_route" "app" {
  authorization_type = each.key == "ANY /api/{proxy+}" ? "CUSTOM" : "NONE"
  authorizer_id      = each.key == "ANY /api/{proxy+}" ? aws_apigatewayv2_authorizer.jwt.id : null
  for_each           = toset(["ANY /api/{proxy+}", "POST /api/auth/login", "GET /api/publico/{proxy+}", "ANY /api/integracoes/{proxy+}", "GET /swagger-ui.html", "GET /swagger-ui/{proxy+}", "GET /v3/api-docs", "GET /v3/api-docs/{proxy+}"])
  api_id             = aws_apigatewayv2_api.main.id
  route_key          = each.key
  target             = "integrations/${aws_apigatewayv2_integration.app.id}"
}
resource "aws_cloudwatch_log_group" "gateway" {
  name              = "/oficina/${var.environment}/gateway"
  retention_in_days = 14
}
resource "aws_apigatewayv2_stage" "main" {
  api_id      = aws_apigatewayv2_api.main.id
  name        = "$default"
  auto_deploy = true
  default_route_settings {
    throttling_burst_limit   = 50
    throttling_rate_limit    = 25
    detailed_metrics_enabled = true
  }
  route_settings {
    route_key                = aws_apigatewayv2_route.auth.route_key
    throttling_burst_limit   = 5
    throttling_rate_limit    = 2
    detailed_metrics_enabled = true
  }
  access_log_settings {
    destination_arn = aws_cloudwatch_log_group.gateway.arn
    format          = jsonencode({ requestId = "$context.requestId", status = "$context.status", route = "$context.routeKey", latency = "$context.responseLatency" })
  }
}
resource "aws_cloudwatch_metric_alarm" "lambda_errors" {
  for_each            = aws_lambda_function.main
  alarm_name          = "${local.name}-${each.key}-errors"
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  dimensions          = { FunctionName = each.value.function_name }
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 2
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
}
output "api_url" { value = aws_apigatewayv2_stage.main.invoke_url }

