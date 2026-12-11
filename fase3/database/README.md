# Oficina - banco gerenciado

Provisiona RDS PostgreSQL 16 privado com TLS obrigatório, criptografia, backups, logs e proteção de exclusão. Produção usa Multi-AZ; homologação usa uma instância para reduzir custo. Terraform 1.13.3/provider AWS 6. Serviço gerenciado: Dockerfile não se aplica.

```mermaid
flowchart LR
    CI[GitHub Actions / OIDC] --> TF[Terraform RDS]
    TF --> RDS[(PostgreSQL 16 privado)]
    APP[EKS / oficina_app] --> RDS
    AUTH[Lambda / oficina_auth SELECT limitado] --> RDS
    NOTIFY[Lambda / oficina_notify outbox] --> RDS
    RDS --> SECRET[Senha master no Secrets Manager]
```

## Validação e deploy

```bash
terraform fmt -check
terraform init -backend=false
terraform validate
```

Pré-requisito: outputs da infraestrutura Kubernetes. No GitHub configure environments `homologacao` e `producao`, variables `AWS_REGION`, `AWS_ROLE_ARN`, `STATE_BUCKET`, `TFVARS_JSON`. JSON específico: `vpc_id`, `private_subnet_ids`, `node_security_group_id`, `lambda_security_group_id`. O workflow valida PR e implanta automaticamente no merge para as branches de ambiente. Estado: `database/AMBIENTE/terraform.tfstate`.

Deploy manual equivalente:

```bash
terraform init -backend-config="bucket=SEU_BUCKET" -backend-config="key=database/homologacao/terraform.tfstate" -backend-config="region=us-east-1" -backend-config="use_lockfile=true" -backend-config="encrypt=true"
terraform plan -var-file=homologacao.tfvars -out=deploy.tfplan
terraform apply deploy.tfplan
```

Outputs `host` e `master_secret_arn` não contêm a senha. O pipeline da aplicação usa temporariamente a credencial master para criar papéis SQL separados, remove o Job e o Secret temporário e implanta a API com `oficina_app`. Flyway V1-V4 fica no repositório app, versionado junto ao código que usa o schema. Terraform não altera tabelas de negócio.

PostgreSQL preserva as transações de OS, estoque e outbox e suas chaves estrangeiras. [Modelo ER e justificativa](docs/fase3/ARQUITETURA.md), [RFC-003](docs/fase3/DECISOES.md), [guia completo](docs/fase3/GUIA-PUBLICACAO.md).

## Recuperação e links

Backups de sete dias e snapshot final habilitado. `prevent_destroy` e deletion protection são intencionais. Não remover proteções sem revisar backup, retenção e custo. Mudança de schema exige migration; rollback de imagem não reverte migrations.

- Deploy ativo: **pendente de conta/configuração AWS**. O endpoint RDS é privado e não deve ser publicado como API.
- Swagger da aplicação consumidora: `API_URL/swagger-ui.html`, após o deploy do repositório Lambda.
- Testar restores e `EXPLAIN (ANALYZE, BUFFERS)` com dados representativos antes de declarar recuperação/performance comprovadas.
