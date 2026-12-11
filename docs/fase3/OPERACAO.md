# Operação, testes e evidências

## Verificação local

```bash
mvn -B -ntp verify
python -m unittest discover -s fase3/lambda -v
python fase3/lambda/package.py
terraform fmt -check -recursive fase3
terraform -chdir=fase3/kubernetes init -backend=false
terraform -chdir=fase3/kubernetes validate
terraform -chdir=fase3/database init -backend=false
terraform -chdir=fase3/database validate
terraform -chdir=fase3/lambda/infra init -backend=false
terraform -chdir=fase3/lambda/infra validate
```

Para os repositórios exportados, retire o prefixo `fase3/COMPONENTE/` dos comandos do componente. O README de cada repositório contém os comandos locais. Os testes Java usam H2 quando `TEST_DATABASE_*` não está definido; no CI utilizam PostgreSQL 16. Lambda usa mocks nos testes unitários, inclusive falhas de banco e assinatura inválida. Esses testes não provam permissões IAM, quotas, custo, envio SES ou disponibilidade de recursos AWS.

## Smoke pelo gateway

`scripts/smoke-cloud.py` recebe `API_URL`, `CLIENTE_CPF`, `CLIENTE_ID`, `VEICULO_ID`, `SERVICO_ID` por variáveis de ambiente e autentica por CPF, abre uma OS, consulta-a e verifica 401 sem token. Use cadastros de demonstração existentes. O script cria uma OS real no ambiente; não use dados de produção para a gravação.

```bash
python scripts/smoke-cloud.py
```

Registre saída, URL ativa, data e SHA do deploy. Não salve Bearer, CPF real ou senha em screenshots/logs compartilhados.

## Carga e HPA

O arquivo `scripts/load-cloud.js` exercita consultas autenticadas sem criar milhares de ordens. Forneça `API_URL`, `CLIENT_TOKEN` e `ORDEM_ID` por ambiente e execute `k6 run scripts/load-cloud.js`. O limite de duração é de quatro minutos e o token deve ter sido emitido há menos de 11 minutos. A carga usa até 20 usuários virtuais e limite de 20 requisições por segundo para ficar abaixo do throttling geral configurado.

Em outro terminal, com acesso ao cluster:

```bash
kubectl -n oficina get hpa,pods -w
kubectl -n oficina top pods
```

O HPA pode não escalar com uma carga pequena; confirme métricas, latência e CPU antes de aumentar a carga dentro do orçamento aprovado. Guarde gráficos antes/durante/depois, máximo de réplicas e erros. Requisições 429 no gateway não provam gargalo da aplicação. O máximo de pods é quatro e o node group tem dois nós inicialmente; ampliar capacidade exige mudança de infraestrutura.

## Falhas e recuperação

| Sintoma | Conferir |
|---|---|
| `/auth/cpf` 400 | Formato e dígitos verificadores |
| `/auth/cpf` 401 | CPF cadastrado e cliente ativo, sem revelar qual deles falhou ao consumidor |
| `/auth/cpf` 503 | V4/grants, SG do RDS, CA TLS, ARN/permissão Secrets Manager e logs CloudWatch |
| API 401/403 | Tipo de token, chave, issuer/audience, validade; CPF nunca dá papel ADMIN |
| API 502/503 | Targets ALB saudáveis, NodePort, Service/endpoints, rollout/probes |
| E-mails pendentes | Verificação SES, sandbox, policy remetente, `tentativas` e próxima tentativa |
| HPA unknown | Metrics Server, requests CPU/memória, capacidade e `kubectl describe hpa` |
| Dashboard vazio | ServiceMonitor, targets Prometheus, labels, URI; gerar tráfego antes de medir |
| Traces ausentes | Perfil cloud, OTLP Tempo 4318, traceId nos logs, rede e sampler |

Rollback da aplicação: `kubectl -n oficina rollout undo deployment/oficina`, seguido de `rollout status`. Migrations Flyway não são desfeitas por rollback de imagem: mantenha mudanças compatíveis e valide restauração do RDS a partir de snapshot/PITR antes de alterações destrutivas. Não execute `flyway clean`.

Não há limpeza automática de infraestrutura persistente. Ao encerrar a demonstração, decidir exportação dos dados, snapshots e retenção antes de remover recursos. O RDS bloqueia destruição por padrão; remover as proteções exige revisão explícita. EBS com `Retain`, snapshots, logs, ECR e NAT podem continuar cobrando após excluir pods. Revisar todos os recursos da conta/ambiente antes de considerar o laboratório encerrado.
