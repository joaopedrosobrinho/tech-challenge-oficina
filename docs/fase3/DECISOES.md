# RFCs e ADRs

Data: 10/12/2026. Decisões implementadas em código, sujeitas à validação do primeiro deploy.

## RFC-001 - AWS e custo operacional

Problema: cumprir gateway, serverless, Kubernetes e banco gerenciado com quatro pipelines e sem manter servidores manualmente. Proposta: AWS API Gateway, Lambda, EKS, ECR e RDS PostgreSQL. Alternativas: Azure AKS/Functions/PostgreSQL; GCP GKE/Cloud Run/Cloud SQL; manter Kind (não atende deploy em nuvem). AWS mantém IAM, rede e logs serverless na mesma conta. Custo: EKS, NAT, ALB, RDS, EC2 e EBS são cobrados enquanto existentes, mesmo sem tráfego. Não há estimativa monetária inventada; consultar a calculadora com a região e aprovar o orçamento antes de aplicar. Validar primeiro homologação, depois produção em VPC e estado separados.

Critério de aceite: pipelines criam recursos, aplicação responde somente pelo gateway, RDS fica privado e ambiente pode ser reproduzido pelo estado remoto. Pendência externa: conta, identidade SSO, orçamento e primeiro deploy.

## RFC-002 - Autenticação por CPF

Proposta: Lambda valida formato/dígitos, busca cliente ativo com usuário SQL somente leitura e emite JWT de 15 minutos. API Gateway authorizer valida a assinatura antes do ALB; aplicação revalida cliente ativo e propriedade de cada OS. Chaves diferentes isolam administradores e clientes. Alternativa para produção: OTP/federação, porque CPF público não prova identidade. HS256 reduz configuração inicial; compartilhar segredo exige rotação coordenada. Tokens administrativos gerados pelo bootstrap usam chave de 384 bits e HS384.

Critério de aceite: CPF inválido -> 400; inexistente/inativo -> 401 indistinguível; indisponibilidade -> 503; cliente não consegue acessar cadastros administrativos ou OS alheia. Não registrar CPF/token nos logs. A exposição pública de dados reais depende de segundo fator, não apenas deste fluxo acadêmico.

## RFC-003 - Banco e desempenho

Proposta: manter PostgreSQL 16, migrar para RDS com criptografia, backups de sete dias, TLS verificado e Multi-AZ em produção. Preservar migrações V1-V3; V4 acrescenta histórico e status ativo, sem apagar dados. Alternativa NoSQL não simplifica a transação OS/estoque/outbox. Índices novos atendem joins e histórico por cliente; medir plans com dados reais. Papéis separados: app possui schema/migrations; auth lê somente id, CPF e ativo; notificações lê/atualiza a outbox. O master só entra no Job temporário de bootstrap, nunca no Deployment.

Critério de aceite: migrations em banco vazio e atualização da fase 2; aplicação com usuário próprio; SELECT limitado na Lambda auth; queries críticas avaliadas com EXPLAIN. H2 local não substitui PostgreSQL no CI.

## ADR-001 - Preservar monólito modular e comunicação HTTP

Decisão: manter portas/adaptadores e módulos de negócio no mesmo deploy. Os quatro repositórios são unidades operacionais, não quatro microserviços de negócio. Gateway/cliente usam HTTP síncrono; notificações usam outbox assíncrona. Motivo: conservar atomicidade de orçamento/estoque e reduzir mudanças de domínio fora do escopo. Consequência: releases da API continuam coordenados; extração futura exige rever transações e contratos.

## ADR-002 - HPA e probes

Decisão: HPA com 2-4 pods, CPU 70% e memória 85%, métricas pelo Metrics Server, readiness com DB, liveness independente do DB. Rolling update sem indisponibilidade voluntária e PDB de uma réplica. Motivo: escalar demanda da aplicação sem provocar reinício em cascata numa falha de banco. Consequência: capacidade de nós deve comportar máximo + surge; não confundir HPA com Cluster Autoscaler.

## ADR-003 - IaC separado e estados por ambiente

Decisão: cada repositório de infraestrutura tem workflow, state S3 separado por componente/ambiente, versionamento, criptografia e lockfile. PR exige checks; merge em homologação/produção aciona deploy. GitHub OIDC substitui access keys permanentes. Outputs públicos conectam cluster -> banco -> aplicação -> Lambda. Motivo: revisar mudanças e limitar blast radius. Consequência: bootstrap inicial exige ordem explícita e variáveis de ambiente; políticas IAM do bootstrap são para conta dedicada ao desafio, com recursos curingas nos serviços de provisionamento. Para conta corporativa compartilhada, adaptar permissions boundary e ARNs antes de uso.

## ADR-004 - Observabilidade aberta

Decisão: Prometheus/Grafana/Loki/Tempo/Alloy e Micrometer/OpenTelemetry; CloudWatch para Lambdas e gateway. Motivo: enunciado permite escolha livre e a solução evita depender de uma assinatura Datadog/New Relic. Retenção configurada em sete dias para métricas/logs/traces do cluster, com volumes EBS. Consequência: operação da stack fica com a equipe; uma réplica por backend é adequada à demonstração, mas não é HA. Exportação de traces amostra 100% na demonstração; reduzir após medir volume e custo em produção.

## ADR-005 - Notificações serverless sobre a outbox

Decisão: EventBridge invoca Lambda a cada minuto, com lote de dez e `FOR UPDATE SKIP LOCKED`. A aplicação apenas grava a outbox; worker SMTP permanece disponível no ambiente local e é desligado no cloud. Motivo: manter atomicidade da fase 2 sem criar perda entre commit e envio. Consequência: atraso de até um ciclo sem backlog, retries e duplicação possível após aceite externo. Alarmes detectam falhas persistentes; retenção e fila de mensagens irrecuperáveis são evolução futura.
