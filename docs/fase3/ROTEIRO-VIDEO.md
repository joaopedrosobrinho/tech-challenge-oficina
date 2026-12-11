# Roteiro de demonstração (até 15 minutos)

| Tempo | Demonstração |
|---|---|
| 00:00-01:00 | Objetivo, quatro repositórios, diagrama de componentes |
| 01:00-02:30 | Proteções, PR aprovado, checks e promoção para homologação |
| 02:30-04:00 | Pipeline de imagem/deploy, rollout e histórico dos outros três pipelines |
| 04:00-06:00 | Cliente/veículo/serviço fictícios, autenticação CPF, JWT sem expor assinatura completa |
| 06:00-08:00 | Abrir/consultar OS pelo gateway, 401 sem token, isolamento entre clientes |
| 08:00-09:30 | Transições de status e notificação SES, outbox e retry |
| 09:30-12:00 | Grafana: volume, duração por status, latência, CPU/memória, erros e alertas |
| 12:00-13:30 | Logs JSON, requestId, traceId e trace no Tempo; CloudWatch das Lambdas |
| 13:30-14:30 | HPA com carga e evidências; homologação/produção e banco privado |
| 14:30-15:00 | RFCs/ADRs, modelo ER e links da entrega |

Execute a preparação e uma pipeline completa antes da gravação: criação inicial de EKS/RDS excede o tempo do vídeo. Mostre um deploy de alteração e o histórico completo da infraestrutura. Não acelere ou apresente logs antigos como execução ao vivo. A análise de dashboard deve mostrar tráfego gerado durante a gravação. O roteiro só fica demonstrável depois do deploy AWS e da configuração SES.

Publique no YouTube/Vimeo como público ou não listado. Teste o link em sessão sem login. Não grave secrets, senha administrativa, credenciais AWS, tokens completos, CPF de pessoa real ou o conteúdo do state.
