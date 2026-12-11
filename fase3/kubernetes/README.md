# Oficina - infraestrutura Kubernetes

VPC de duas AZs, subnets privadas, NAT, EKS 1.35 com dois nós gerenciados, ECR, ALB interno e storage EBS. Terraform 1.13.3 e provider AWS 6; Helm instala Prometheus/Grafana/Loki/Tempo/Alloy e Metrics Server em versões fixadas. Nenhuma imagem própria é construída, portanto Dockerfile não se aplica.

```mermaid
flowchart TB
    OIDC[GitHub Actions OIDC] --> TF[Terraform]
    TF --> VPC[VPC / duas AZs]
    VPC --> EKS[EKS: dois nós privados]
    VPC --> ALB[ALB interno: alvo NodePort 30080]
    ALB --> EKS
    TF --> ECR[ECR imutável]
    EKS --> EBS[EBS CSI / volumes gp3]
    Helm --> OBS[Grafana / Prometheus / Loki / Tempo / Alloy]
    EKS --- OBS
```

## Validação e execução

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

No primeiro uso, execute `bootstrap/` conforme o [guia de publicação](docs/fase3/GUIA-PUBLICACAO.md). Esse bootstrap cria o bucket de estado e OIDC; é executado uma vez com SSO administrativo, não pelo pipeline que depende desses recursos.

O workflow `.github/workflows/deploy.yml` valida PRs e faz deploy automático nas branches `homologacao`/`producao`. Variables do environment: `AWS_REGION`, `AWS_ROLE_ARN`, `STATE_BUCKET`, `TFVARS_JSON`. JSON específico: `ci_role_arn` do pipeline Kubernetes, `app_role_arn` do pipeline app, `api_access_cidrs`, `kubernetes_version`. Estado: `kubernetes/AMBIENTE/terraform.tfstate`. O pipeline também executa `install-monitoring.sh` e espera os charts ficarem prontos.

Deploy manual equivalente:

```bash
terraform init -backend-config="bucket=SEU_BUCKET" -backend-config="key=kubernetes/homologacao/terraform.tfstate" -backend-config="region=us-east-1" -backend-config="use_lockfile=true" -backend-config="encrypt=true"
terraform plan -var-file=homologacao.tfvars -out=deploy.tfplan
terraform apply deploy.tfplan
aws eks update-kubeconfig --name oficina-homologacao
bash install-monitoring.sh
```

Outputs: VPC, subnets, SGs de nós/Lambda/gateway, listener ALB, cluster e ECR. O ALB usa NodePort via ASG dos nós e só recebe do SG do VPC Link. O HPA é definido no repositório app. Os dois nós não têm Cluster Autoscaler instalado; `max_size=4` é limite do grupo, não uma promessa de escala automática de nós.

## Monitoramento e entrega

Grafana: `kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80`; login inicial no Secret `grafana-admin`, sem senha fixa no código. Dashboard `Oficina - Fase 3`, métricas de Kubernetes, Alertmanager, logs Loki com links para traces Tempo. EBS usa `Retain`; remover release não elimina necessariamente volumes/custos.

- Deploy ativo e API: **pendentes de implantação**. Swagger ficará em `API_URL/swagger-ui.html`, URL produzida pelo repositório Lambda.
- [Arquitetura](docs/fase3/ARQUITETURA.md), [operação e carga](docs/fase3/OPERACAO.md), [RFCs/ADRs](docs/fase3/DECISOES.md).
- Confirme suporte de EKS 1.35 na região antes de aplicar; não alterar versão de cluster sem revisar compatibilidade dos add-ons.
