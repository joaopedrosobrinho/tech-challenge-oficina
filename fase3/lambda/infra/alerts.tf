resource "aws_cloudwatch_log_metric_filter" "handled_errors" {
  for_each       = { auth = "autenticacao_falhou", notificacoes = "notificacao_falhou" }
  name           = "${local.name}-${each.key}-handled-errors"
  log_group_name = aws_cloudwatch_log_group.lambda[each.key].name
  pattern        = "{ $.event = \"${each.value}\" }"
  metric_transformation {
    name      = "${local.name}-${each.key}-failures"
    namespace = "Oficina/Integracoes"
    value     = "1"
  }
}
resource "aws_cloudwatch_metric_alarm" "handled_errors" {
  for_each            = aws_cloudwatch_log_metric_filter.handled_errors
  alarm_name          = "${local.name}-${each.key}-handled-errors"
  namespace           = "Oficina/Integracoes"
  metric_name         = "${local.name}-${each.key}-failures"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
}
