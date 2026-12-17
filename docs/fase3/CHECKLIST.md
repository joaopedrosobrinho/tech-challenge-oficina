# Matriz de entrega da fase 3

Acompanhei as validações locais e as execuções do GitHub Actions separadamente.

| Requisito | Implementação | Evidência / pendência |
|---|---|---|
| API Gateway e rotas protegidas | `fase3/lambda/infra`, authorizer e chains Spring separadas | Terraform preparado; testar endpoint AWS após deploy |
| Function CPF, consulta de cliente ativo e JWT | `fase3/lambda/auth.py`, V4, `ClienteSecurityConfig` | Testes Python e Java; IAM/TLS RDS reais pendentes |
| Isolamento por cliente | `/api/cliente/ordens-servico` | Testes de criação, consulta, acesso alheio e token expirado/inativo |
| Gestão de status do cliente | `PATCH /api/clientes/{id}/status` com ADMIN | Teste de desativação e rejeição do token |
| Quatro repositórios separados | Exportador e fontes `fase3/{lambda,kubernetes,database}` + app | Quatro repositórios publicados no GitHub |
| CI/CD nos quatro repositórios | GitHub Actions, Terraform/ECR/EKS e OIDC | Testes da aplicação e validação do Kubernetes aprovados. Deploy pendente |
| Main protegida, PR obrigatório | Regras de proteção do GitHub | As quatro branches main exigem uma aprovação e o teste do respectivo projeto |
| Homologação e produção automáticas | Workflows nas duas branches, environments e states separados | Publicação e prova dos dois ambientes pendentes |
| Banco gerenciado | RDS PostgreSQL 16 privado/TLS/backups/Multi-AZ produção | Terraform validado; plano/apply/restauração AWS pendentes |
| Kubernetes e escala | EKS, HPA 2-4 pods, requests/limits/probes/PDB | YAML e Terraform; carga/HPA no cloud pendentes |
| Notificações serverless | EventBridge -> Lambda -> outbox -> SES | Testes de envio/retry; validar identidade SES e envio real |
| Latência, CPU/memória, uptime | Micrometer/Prometheus/Grafana/kube-state-metrics | Charts renderizados; dashboard ao vivo depende de deploy |
| Logs JSON, correlação e traces | Logstash JSON, requestId, Micrometer OTel, Loki/Tempo/Alloy | Configuração e charts; trace real na nuvem pendente |
| Volume diário e duração por status | Métricas persistidas e `historico_status_os` | Migration e testes; painel usa max para evitar duplicar contagens por réplica |
| Falhas de OS e integrações | PrometheusRule, dashboard, alarmes e filtros CloudWatch | Regras preparadas; testar disparo/recuperação no cloud |
| Componentes e sequência | `ARQUITETURA.md` | Documentação entregue em Mermaid |
| RFCs e ADRs | `DECISOES.md` | Três RFCs e cinco ADRs |
| Justificativa do banco e ER | `ARQUITETURA.md`, RFC-003, V4 | Modelo e índices documentados; EXPLAIN com carga real pendente |
| README de cada repositório | README app e três READMEs de componentes | Incluem finalidade, tecnologias, execução, deploy, diagrama e contrato |
| Vídeo até 15 minutos | `ROTEIRO-VIDEO.md` | Gravar e publicar após deploy |
| `soat-architecture` nos quatro repos | Permissões do GitHub | Acesso confirmado nos quatro repositórios |
| PDF único com links reais | `gerar-entrega-fase3.py` e manifesto | Rascunho revisado; final recusado enquanto faltarem links/confirmação |

## Validação de 16/12/2026

- Executei 175 testes com Java 21 e H2 e nove testes das funções Lambda. Todos passaram. O JaCoCo aprovou a cobertura mínima do domínio.
- No [CI da aplicação](https://github.com/joaopedrosobrinho/tech-challenge-oficina/actions/runs/48791635529), os 175 testes passaram com PostgreSQL 16.
- Validei os módulos Terraform do Kubernetes, banco, Lambda e bootstrap. O estado local do bootstrap registra o bucket e os oito papéis IAM.
- Conferi os três ARNs de homologação depois da [falha de autenticação](https://github.com/joaopedrosobrinho/oficina-kubernetes/actions/runs/48799173271). Corrigi os valores de exemplo de `ci_role_arn` e `app_role_arn` no GitHub.
- Simulei o cluster com o perfil SSO, estado local vazio e as variáveis de homologação. O plano mostrou 41 inclusões, sem alterações ou exclusões. Repeti o teste com o ARN de exemplo e o Terraform bloqueou o plano. Falta validar a autenticação OIDC pelo runner e a implantação real.
