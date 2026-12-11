# Oficina - Lambda e API Gateway

Autenticação por CPF, autorização JWT no gateway e envio de notificações da outbox via SES. Python 3.12, pg8000, AWS Lambda, API Gateway HTTP, EventBridge, Secrets Manager e Terraform 1.13.3. Os arquivos Python são distribuídos em ZIP; Dockerfile não se aplica a este runtime.

```mermaid
flowchart LR
    Cliente --> Gateway[API Gateway]
    Gateway --> CPF[Lambda CPF]
    Gateway --> JWT[Lambda authorizer]
    Gateway --> VPC[VPC Link / ALB / EKS]
    CPF --> RDS[(RDS privado)]
    EventBridge --> Notificacao[Lambda notificações]
    Notificacao --> RDS
    Notificacao --> SES
```

## Testes e pacote

```bash
python -m unittest discover -s . -v
python package.py
terraform -chdir=infra init -backend=false
terraform -chdir=infra validate
```

`package.py` instala dependências no pacote e baixa a CA pública oficial do RDS para TLS verificado. Boto3 vem do runtime Lambda. Testes locais não dependem de AWS. Requer Python com pip e rede para empacotar.

## Deploy

Dependências: cluster e RDS implantados; aplicação executou V4 e grants SQL; segredos e remetente SES configurados. O workflow `.github/workflows/deploy.yml` testa/valida PR e faz deploy automaticamente em pushes para `homologacao` e `producao` por OIDC. Configure as variables `AWS_REGION`, `AWS_ROLE_ARN`, `STATE_BUCKET`, `TFVARS_JSON` do environment conforme [guia completo](docs/fase3/GUIA-PUBLICACAO.md). Estados: `lambda/AMBIENTE/terraform.tfstate`.

Deploy manual equivalente, depois do pacote:

```bash
terraform -chdir=infra init -backend-config="bucket=SEU_BUCKET" -backend-config="key=lambda/homologacao/terraform.tfstate" -backend-config="region=us-east-1" -backend-config="use_lockfile=true" -backend-config="encrypt=true"
terraform -chdir=infra plan -var-file=homologacao.tfvars -out=deploy.tfplan
terraform -chdir=infra apply deploy.tfplan
```

`homologacao.tfvars` deve ter todas as variáveis declaradas no módulo e está ignorado pelo Git. O workflow escreve esses dados a partir de JSON, sem armazenar senhas no Terraform.

## APIs e links da entrega

- `POST /auth/cpf`, JSON `{"cpf":"52998224725"}`: 200 com `access_token`, `token_type`, `expires_in`; 400 CPF inválido; 401 cliente não autorizado; 503 indisponível.
- JWT de cliente tem issuer `oficina-clientes`, audience `oficina-api`, perfil `CLIENTE`, validade 900s e ID interno como subject. Não contém CPF. Chave HS256 diferente da administrativa HS384.
- Aplicação: `POST /api/cliente/ordens-servico`, `GET /api/cliente/ordens-servico/{id}`.
- Swagger após deploy: `terraform output -raw api_url` + `/swagger-ui.html`.
- Contrato específico da Lambda: [openapi.yaml](openapi.yaml), importável no Swagger Editor/Postman.
- Deploy ativo: **pendente de conta/configuração AWS**; substituir esta linha pelo output real após publicar.
- [Arquitetura, sequências e ER](docs/fase3/ARQUITETURA.md), [RFCs/ADRs](docs/fase3/DECISOES.md).

CPF sozinho não é prova de identidade. Este fluxo atende à demonstração acadêmica; antes de clientes reais, adotar OTP/federação. Erros não retornam CPF, senha ou detalhes de SQL. Notificações são ao menos uma vez; o SES pode duplicar um e-mail após crash entre envio e commit. Desative o worker SMTP no deploy cloud (já configurado na aplicação).
