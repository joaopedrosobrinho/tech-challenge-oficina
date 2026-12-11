# Matriz de entrega da fase 3

Esta matriz distingue implementação, teste local e evidência externa. Nenhum recurso AWS foi provisionado nesta preparação.

| Requisito | Implementação | Evidência / pendência |
|---|---|---|
| API Gateway e rotas protegidas | `fase3/lambda/infra`, authorizer e chains Spring separadas | Terraform preparado; testar endpoint AWS após deploy |
| Function CPF, consulta de cliente ativo e JWT | `fase3/lambda/auth.py`, V4, `ClienteSecurityConfig` | Testes Python e Java; IAM/TLS RDS reais pendentes |
| Isolamento por cliente | `/api/cliente/ordens-servico` | Testes de criação, consulta, acesso alheio e token expirado/inativo |
| Gestão de status do cliente | `PATCH /api/clientes/{id}/status` com ADMIN | Teste de desativação e rejeição do token |
| Quatro repositórios separados | Exportador e fontes `fase3/{lambda,kubernetes,database}` + app | Árvores locais independentes; criar os quatro remotos |
| CI/CD nos quatro repositórios | GitHub Actions, Terraform/ECR/EKS e OIDC | YAMLs validados; execução GitHub depende das contas/variables |
| Main protegida, PR obrigatório | `configure-github-fase3.py`, regras versionadas | Script preparado; aplicar e comprovar no GitHub |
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
| `soat-architecture` nos quatro repos | Script opt-in de convite | Confirmar aceite/acesso; não basta convite pendente |
| PDF único com links reais | `gerar-entrega-fase3.py` e manifesto | Rascunho revisado; final recusado enquanto faltarem links/confirmação |

## Validação registrada em 10/12/2026

- Suíte Java executada localmente com H2 em modo PostgreSQL, migrations V1-V4 e cobertura JaCoCo mínima do domínio. Resultado final em `target/fase3-offline-final.log`.
- Nove testes unitários Python da autenticação, authorizer e notificações aprovados.
- Os módulos principais de Kubernetes, RDS e Lambda passaram por `terraform validate` durante a implementação. Alterações finais de bootstrap/acesso EKS e alarmes passaram por `terraform fmt -check`; a validação completa mais recente deve ser repetida no CI antes de aplicar.
- Quatro charts Helm renderizados com versões fixadas e volumes EBS configurados. Quatorze arquivos YAML (incluindo workflows) passaram por parser com rejeição de chaves duplicadas. Scripts Python passaram por análise sintática; JSONs lidos com sucesso.
- PDF de rascunho renderizado e inspecionado. Gerador final exige links e confirmação em vez de inventar dados.
- PostgreSQL real local não foi iniciado: a revisão automática de aprovação ficou indisponível por limite de uso. O CI está configurado para PostgreSQL 16; sua execução e o deploy cloud ainda não ocorreram.

Relatórios em `target/` e exports em `output/` são artefatos locais ignorados pelo Git. O repositório guarda os scripts que os reproduzem. Para declarar entrega completa, substituir cada pendência externa por evidência real e preencher o manifesto do PDF.
