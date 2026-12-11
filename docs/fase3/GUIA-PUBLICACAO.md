# O que falta você fazer e o que me passar

O código está preparado para AWS. Não é necessário enviar senha, access key, token GitHub ou conteúdo de Secrets Manager no chat. Esta preparação não criou infraestrutura paga, repositórios remotos, convites nem vídeo.

## 1. Criar e preparar as contas

1. Crie a conta AWS, cadastre pagamento e ative MFA. Use IAM Identity Center/SSO para trabalhar sem usar o usuário root no dia a dia.
2. Defina a região. O padrão do código é `us-east-1`; pode escolher outra com EKS/RDS/Lambda/SES disponíveis.
3. Configure um orçamento e alertas de cobrança no AWS Budgets. EKS, NAT, ALB, EC2, RDS e EBS não devem ser presumidos gratuitos. Antes de aplicar, revisar o plano Terraform e a estimativa na calculadora AWS.
4. Escolha o usuário/organização do GitHub que terá os quatro repositórios. O remoto atual é `joaopedrosobrinho/tech-challenge-oficina`; os novos nomes preparados são `oficina-app`, `oficina-lambda`, `oficina-kubernetes` e `oficina-database`.
5. Instale/configure AWS CLI v2, Terraform 1.13.3, kubectl, Helm 3.17.3, GitHub CLI, Docker, Python e Java 21/Maven. Os comandos de publicação abaixo usam Linux/WSL ou o runner Ubuntu do GitHub Actions.
6. Faça login localmente: `aws configure sso`, `aws sso login --profile NOME`, `gh auth login`. Defina `AWS_PROFILE` e `AWS_REGION` no terminal. Não cole as credenciais aqui.

**Me passe somente:** dono dos repositórios; região; ID da conta AWS; nome do profile SSO autenticado nesta máquina; e-mail do remetente SES; limite de custo aprovado para a demonstração; se os repositórios serão públicos ou privados. Depois, os ARNs e URLs produzidos pelos comandos abaixo podem ser compartilhados (são identificadores, não senhas).

Se não souber realizar esses passos, podemos executá-los juntos quando a conta estiver criada. O deploy real precisa de sua aprovação de custo, pois ainda não foi autorizado.

## 2. Exportar e publicar os quatro repositórios

Na raiz deste workspace:

```bash
python scripts/export-fase3-repos.py
```

O comando gera `output/repos/oficina-{app,lambda,kubernetes,database}`, preserva segredos locais e recusa sobrescrever pastas existentes. Para repetir depois de mudanças, use `--output output/repos-revisao2`.

Para cada pasta exportada (substitua DONO e REPO):

```bash
git init -b main
git add .
git commit -m "Entrega inicial da fase 3"
gh repo create DONO/REPO --private --source=. --remote=origin --push
git switch -c homologacao
git push -u origin homologacao
git switch -c producao
git push -u origin producao
git switch main
```

O commit inicial cria as branches antes da proteção. A partir disso, todo ajuste deve usar branch de trabalho e PR. Os primeiros pushes podem falhar no deploy enquanto faltarem variáveis; não considerar esse estado uma entrega validada. Configure os ambientes antes de promover a próxima mudança.

Na raiz do workspace original:

```bash
python scripts/configure-github-fase3.py --owner DONO
python scripts/configure-github-fase3.py --owner DONO --apply --invite-evaluator
```

O primeiro comando só mostra as operações. O segundo protege `main`, `homologacao` e `producao`, exige PR, uma aprovação, checks e proíbe force push/exclusão; restringe cada environment à branch homônima e convida `soat-architecture` como leitor. É necessário um colega para aprovar PRs. Verifique no GitHub se o convite foi aceito: **convite pendente não é confirmação de acesso**. Proteções de repositórios privados dependem do plano GitHub; se não disponíveis, use uma organização/plano compatível ou repositórios públicos sem segredos.

## 3. Bootstrap de estado remoto e OIDC

No repositório `oficina-kubernetes/bootstrap`, com identidade AWS administrativa da conta dedicada:

```bash
terraform init
terraform plan -var='github_owner=DONO' -var='state_bucket=NOME-GLOBAL-UNICO' -out=bootstrap.tfplan
terraform apply bootstrap.tfplan
terraform output -json > ../bootstrap-outputs.json
```

O bootstrap cria S3 privado/versionado/criptografado e oito papéis OIDC (quatro repositórios x dois ambientes). Se o provedor GitHub OIDC já existir, informe `existing_oidc_provider_arn`. Guarde o estado local do bootstrap em local seguro; nunca faça commit de `.tfstate`/plan. As políticas permitem provisionar os serviços do desafio; antes de usá-las numa conta compartilhada, restrinja recursos e permissões de IAM com a política da organização.

Cada environment GitHub (`homologacao`, `producao`) recebe estas **Variables**, não access keys:

| Variável | Valor |
|---|---|
| `AWS_REGION` | Região escolhida |
| `AWS_ROLE_ARN` | Papel OIDC do componente e ambiente, conforme bootstrap |
| `STATE_BUCKET` | Bucket do bootstrap, apenas nos três repositórios Terraform |
| `TFVARS_JSON` | JSON de configuração abaixo, apenas nos repositórios Terraform |

## 4. Implantar Kubernetes primeiro

Em `oficina-kubernetes`, `TFVARS_JSON` deve ter:

```json
{
  "ci_role_arn": "ARN_DO_PAPEL_KUBERNETES_DESTE_AMBIENTE",
  "app_role_arn": "ARN_DO_PAPEL_APP_DESTE_AMBIENTE",
  "api_access_cidrs": ["0.0.0.0/0"],
  "kubernetes_version": "1.35"
}
```

O CIDR amplo viabiliza runners hospedados do GitHub com IP dinâmico; o endpoint continua exigindo IAM. Para rede restrita, configure runner com IP fixo e troque pelo CIDR dele. Confirme suporte da versão Kubernetes na região antes do plano.

Abra PR para `homologacao` e faça merge após os checks. O workflow cria VPC, EKS, nós, ECR, ALB interno, EBS CSI e monitoramento. O artefato `outputs-kubernetes` fornece os IDs para as próximas etapas. A instalação também cria namespaces `oficina` e `monitoring`. O papel da aplicação tem acesso somente ao namespace `oficina`.

## 5. Implantar o RDS

Em `oficina-database`, configure `TFVARS_JSON` usando os outputs do cluster:

```json
{
  "vpc_id": "OUTPUT_VPC_ID",
  "private_subnet_ids": ["OUTPUT_SUBNET_1", "OUTPUT_SUBNET_2"],
  "node_security_group_id": "OUTPUT_NODE_SECURITY_GROUP_ID",
  "lambda_security_group_id": "OUTPUT_LAMBDA_SECURITY_GROUP_ID"
}
```

Promova por PR para homologação. Guarde `host` e `master_secret_arn` do artefato `outputs-database`. A senha master é gerenciada pelo RDS/Secrets Manager; não copie seu valor para o GitHub. Não há `terraform destroy` automático: RDS tem proteção de exclusão e `prevent_destroy`.

## 6. Gerar segredos e implantar a aplicação

Execute uma vez no WSL/Linux autenticado:

```bash
python scripts/configure-cloud-secrets.py --environment homologacao --admin-email SEU_EMAIL
```

O script cria cinco segredos e imprime somente os ARNs. Reexecução preserva valores existentes. Para rotação, altere os segredos no Secrets Manager e faça novo deploy da app; o Job sincroniza as senhas SQL. Rotação da chave JWT de cliente invalida tokens antigos. Chave administrativa gerada tem 48 bytes (HS384); não troque o tamanho sem atualizar o authorizer.

No environment do repositório `oficina-app`, além de região/papel OIDC, configure:

| Variável | Origem |
|---|---|
| `CLUSTER_NAME`, `ECR_URL` | Outputs Kubernetes |
| `DB_HOST`, `DB_MASTER_SECRET_ARN` | Outputs RDS |
| `APP_DB_SECRET_ARN` | Segredo `app-db` |
| `AUTH_DB_SECRET_ARN` | Segredo `auth-db` |
| `NOTIFICATION_DB_SECRET_ARN` | Segredo `notification-db` |
| `CLIENTE_JWT_SECRET_ARN` | Segredo `cliente-jwt` |
| `APP_SECRET_ARN` | Segredo `app` |

O pipeline testa com PostgreSQL 16, publica imagem imutável no ECR, cria usuários SQL em Job temporário e faz rollout. Flyway executa com `oficina_app`; a senha master não entra no Deployment. Depois das migrations, outro Job concede SELECT limitado para auth e SELECT/UPDATE de notificações para o worker. O Job e seu Secret são removidos no final. O usuário da aplicação tem DDL para migrations, mas não privilégios de superusuário.

## 7. Configurar SES e implantar Lambda/gateway

No console SES da região escolhida, verifique o e-mail remetente. Em sandbox SES, verifique também o e-mail destinatário de demonstração. Para envio a endereços arbitrários, solicite saída do sandbox.

No repositório `oficina-lambda`, use em `TFVARS_JSON`:

```json
{
  "private_subnet_ids": ["OUTPUT_SUBNET_1", "OUTPUT_SUBNET_2"],
  "lambda_security_group_id": "OUTPUT_LAMBDA_SG",
  "gateway_security_group_id": "OUTPUT_GATEWAY_SG",
  "listener_arn": "OUTPUT_LISTENER_ARN",
  "db_host": "OUTPUT_DB_HOST",
  "auth_db_secret_arn": "ARN_AUTH_DB",
  "notification_db_secret_arn": "ARN_NOTIFICATION_DB",
  "jwt_secret_arn": "ARN_CLIENTE_JWT",
  "app_secret_arn": "ARN_APP",
  "ses_from": "REMETENTE_VALIDADO"
}
```

Após merge e deploy, `api_url` é o endereço HTTPS ativo. Swagger: `API_URL/swagger-ui.html`. A Lambda precisa da V4 aplicada e dos grants do passo anterior. O enunciado exige homologação e produção: repita a sequência para `producao` com outputs e segredos próprios; não reutilize o banco de homologação.

## 8. Demonstrar e reunir evidências

1. Abra Swagger. Faça login administrativo com a senha obtida privadamente no Secrets Manager e cadastre cliente, veículo e serviço de demonstração. Use dados fictícios e um e-mail SES validado.
2. Chame `POST API_URL/auth/cpf` com `{"cpf":"52998224725"}` após cadastrar esse cliente. Guarde o token localmente.
3. Chame `POST API_URL/api/cliente/ordens-servico` com Bearer e os IDs reais cadastrados. Consulte a URL `Location`. Demonstre 401 sem token e 404/403 ao tentar dados de outro cliente.
   Para demonstrar revogação, use como administrador `PATCH /api/clientes/{id}/status` com `{"ativo":false}` e confira que o token do cliente passa a ser recusado. Reative com `true` antes de continuar a demonstração.
4. Progrida a OS com as rotas administrativas e confira o e-mail SES, histórico, métricas e logs.
5. Para Grafana, use uma identidade com acesso ao cluster: `aws eks update-kubeconfig --name oficina-homologacao` e `kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80`. A senha está no Secret `monitoring/grafana-admin`; consulte-a apenas no seu terminal. O usuário SSO precisa de EKS access entry própria; por padrão só os dois papéis CI têm acesso. Um administrador AWS deve adicionar a entrada do operador antes de executar kubectl localmente.
6. Em Grafana abra `Oficina - Fase 3`; em Explore consulte Loki e abra o TraceID no Tempo. Alertas aparecem no Alertmanager; Lambda/gateway em CloudWatch. Registre prints reais sem credenciais.
7. Para carga e demonstração do HPA, siga `OPERACAO.md`. Não declarar escalabilidade demonstrada apenas porque o YAML existe.
8. Grave vídeo de até 15 minutos conforme `ROTEIRO-VIDEO.md`, publique no YouTube/Vimeo e confirme acesso aos quatro repositórios pelo avaliador.

## 9. Gerar o PDF final

Copie `docs/fase3/entrega.example.json` para `target/entrega.json` e preencha links reais, duração e confirmação de acesso. Execute:

```bash
python scripts/gerar-entrega-fase3.py --manifest target/entrega.json
```

O gerador recusa uma entrega final com links ausentes ou acesso não confirmado. `--rascunho` permite produzir um documento explicitamente incompleto para revisão. O PDF único vai para `output/pdf/entrega-fase-3.pdf`. Confira visualmente e envie ao Portal do Aluno; não existe submissão automática neste projeto.

## O que me retornar para concluir depois

- Dono/URLs dos quatro repositórios e região/ID de conta AWS.
- Profile SSO já autenticado; ARNs dos papéis e segredos, outputs dos módulos, sem seus valores secretos.
- Remetente/destinatário SES verificados e aprovação do orçamento do deploy.
- URL do vídeo e confirmação de `soat-architecture` com acesso aceito nos quatro repositórios.

Com isso posso executar os deploys autorizados, acompanhar pipelines, corrigir problemas encontrados no ambiente real, registrar evidências e gerar o PDF final com links reais.
