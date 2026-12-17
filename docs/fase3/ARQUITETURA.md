# Arquitetura da fase 3

Os diagramas mostram a arquitetura planejada para a AWS. Os testes de integração usam PostgreSQL e um cluster Kind descartável no GitHub Actions. A validação em EKS e RDS depende da implantação dos ambientes.

## Componentes e responsabilidades

```mermaid
flowchart TB
    Cliente[Cliente / operador] --> GW[API Gateway HTTP / HTTPS / throttling]
    GW --> AUTH[Lambda autenticação CPF]
    GW --> AUTHZ[Lambda authorizer JWT]
    AUTH --> SM[Secrets Manager]
    AUTHZ --> SM
    AUTH --> DB[(RDS PostgreSQL 16 privado)]
    GW --> LINK[VPC Link]
    subgraph VPC[AWS VPC - duas zonas de disponibilidade]
      LINK --> ALB[ALB interno]
      ALB --> SVC[NodePort 30080 / Service]
      SVC --> APP[EKS / aplicação Spring / HPA 2-4 pods]
      APP --> DB
      APP --> OUTBOX[Outbox e histórico na mesma transação]
      OUTBOX --> DB
      EVENT[EventBridge: 1 minuto] --> NOTIFY[Lambda notificações]
      NOTIFY --> DB
      NOTIFY --> SES[Amazon SES]
      APP --> TEMPO[Tempo: OTLP traces]
      PROM[Prometheus: métricas e regras] --> APP
      PROM --> K8S[kube-state-metrics / node-exporter]
      ALLOY[Alloy: logs JSON] --> LOKI[Loki]
      GRAFANA[Grafana] --> PROM
      GRAFANA --> LOKI
      GRAFANA --> TEMPO
      PROM --> ALERT[Alertmanager]
    end
    AUTH --> CW[CloudWatch: logs e alarmes serverless]
    NOTIFY --> CW
    CI[GitHub Actions / OIDC] --> ECR[ECR: imagem imutável]
    ECR --> APP
```

O repositório Kubernetes controla rede, EKS, ECR, ALB interno, grupos de segurança e observabilidade. O de banco controla RDS, subnets e acesso. O de Lambda controla autenticação, autorização no gateway, notificações e API Gateway. A aplicação controla migrations, regras de negócio e deploy dos seus pods.

O ALB só recebe tráfego do grupo do VPC Link. RDS não tem endpoint público e aceita apenas nós/pods e Lambdas. O endpoint público do EKS exige IAM e permite restringir CIDRs; o tráfego entre componentes na VPC usa a rede privada. O salto API Gateway -> ALB é HTTP dentro da VPC; TLS público termina no gateway. RDS usa TLS com validação do certificado e hostname. EBS e RDS são criptografados.

## Autenticação e abertura de OS

```mermaid
sequenceDiagram
    actor C as Cliente
    participant G as API Gateway
    participant L as Lambda CPF
    participant A as Lambda authorizer
    participant S as Secrets Manager
    participant B as RDS PostgreSQL
    participant P as API no EKS
    C->>G: POST /auth/cpf {cpf}
    G->>L: Requisição limitada por throttling
    L->>L: Normalização e dígitos verificadores
    L->>S: Credencial somente leitura e chave JWT
    L->>B: SELECT id WHERE cpf_cnpj=? AND ativo=true
    alt CPF não cadastrado ou cliente inativo
      L-->>C: 401 genérico
    else Cliente ativo
      L-->>C: JWT CLIENTE, audience oficina-api, validade 15 minutos
    end
    C->>G: POST /api/cliente/ordens-servico + Bearer
    G->>A: Validar assinatura, issuer, audience, exp e perfil
    A-->>G: Permitido / negado (sem cache)
    G->>P: VPC Link -> ALB -> Service
    P->>P: Revalidar JWT e clienteId do corpo
    P->>B: Revalidar cliente ativo, propriedade do veículo e itens
    P->>B: Transação OS + histórico + outbox
    P-->>C: 201, número, orçamento e Location
    Note over P,B: Outra identidade recebe 404 ao consultar OS alheia
```

`POST /api/auth/login` mantém autenticação administrativa por e-mail/senha. JWT administrativo e de cliente têm chaves e perfis diferentes. A aprovação externa usa `X-Integration-Key`. Essas rotas possuem regras explícitas no gateway; não recebem autorização de administrador por um JWT de cliente. A API revalida cada requisição mesmo após a autorização do gateway.

## Modelo relacional

```mermaid
erDiagram
    CLIENTES ||--o{ VEICULOS : possui
    CLIENTES ||--o{ ORDENS_SERVICO : solicita
    VEICULOS ||--o{ ORDENS_SERVICO : recebe
    ORDENS_SERVICO ||--o{ ITENS_SERVICO : contem
    SERVICOS ||--o{ ITENS_SERVICO : referencia
    ORDENS_SERVICO ||--o{ ITENS_PECA : contem
    PECAS ||--o{ ITENS_PECA : referencia
    ORDENS_SERVICO ||--o{ HISTORICO_STATUS_OS : transita
    ORDENS_SERVICO ||--o{ NOTIFICACOES : gera
    ORDENS_SERVICO ||--o{ APROVACOES_EXTERNAS : recebe
    CLIENTES {
        bigint id PK
        varchar cpf_cnpj UK
        varchar email UK
        boolean ativo
    }
    ORDENS_SERVICO {
        bigint id PK
        bigint cliente_id FK
        bigint veiculo_id FK
        varchar numero_os UK
        varchar status
        bigint versao
        bigint versao_orcamento
    }
    HISTORICO_STATUS_OS {
        bigint id PK
        bigint ordem_id FK
        varchar status
        timestamp inicio
        timestamp fim
    }
    NOTIFICACOES {
        bigint id PK
        bigint ordem_id FK
        integer tentativas
        timestamptz proxima_tentativa
        timestamptz enviada_em
    }
```

Usuários administrativos ficam em `usuarios`, separados dos clientes. Preços unitários permanecem nos itens como fotografia do orçamento. Chaves estrangeiras mantêm a consistência e índices únicos impedem documentos, placas e números de OS duplicados. A aplicação valida a propriedade do veículo antes da criação da ordem. Controle otimista protege OS/estoque; a integração externa usa bloqueio transacional e chave de idempotência.

V4 acrescenta `clientes.ativo`, índices para pesquisas por cliente/veículo e joins dos itens, e `historico_status_os`. Cada mudança fecha o período anterior e abre outro na mesma transação da OS e da outbox. O histórico anterior à implantação não é reconstruído artificialmente. Os índices são hipóteses baseadas nos padrões de consulta: validar `EXPLAIN (ANALYZE, BUFFERS)` com volume representativo antes de ajustar em produção. CPF já tem índice único; não se cria outro redundante.

PostgreSQL foi mantido porque orçamento, estoque, OS e outbox exigem atomicidade e integridade referencial. RDS acrescenta backups, manutenção e Multi-AZ em produção sem mudar os contratos da aplicação. Não há benefício demonstrado em trocar este modelo transacional por NoSQL. O banco tem um writer; aumentar pods não elimina gargalos SQL. Pool Hikari padrão deve ser dimensionado junto com o máximo de quatro pods e a concorrência reservada das Lambdas.

## Observabilidade

- Prometheus coleta HTTP, JVM e recursos de pods/nós; Grafana apresenta p95, CPU, memória, disponibilidade, réplicas e falhas.
- Volume diário usa contagem persistida desde meia-noite UTC. A consulta é replicada por pod: o dashboard usa `max`, evitando somar a mesma contagem várias vezes.
- Duração por status usa períodos fechados nas últimas 24 horas. `EM_DIAGNOSTICO`, `EM_EXECUCAO` e `FINALIZADA` representam diagnóstico, execução e espera até entrega. Ordens ainda no estado não entram na média; estados sem amostras exibem zero.
- Falhas HTTP e notificações pendentes/com tentativas possuem painéis distintos. CloudWatch filtra também erros tratados das Lambdas, que retornam 503 ou registram retry sem lançar exceção.
- Logs JSON incluem `requestId`, `traceId` e `spanId` quando a requisição está instrumentada. CPF, autorização, corpo e query string não são registrados pelo filtro de acesso. `traceparent` permite continuidade nas requisições HTTP compatíveis; a outbox assíncrona não mantém o mesmo trace e é correlacionada pela OS/notificação.
- Loki, Tempo e Prometheus usam EBS persistente. O coletor Alloy usa a API de logs do Kubernetes. Grafana é privado e acessado por port-forward. Alertmanager expõe alertas; destinatários externos devem ser configurados quando o responsável definir um canal. Os alarmes CloudWatch também ficam visíveis no console sem exigir endereço de e-mail.

## Limites assumidos

CPF sozinho é identificação fraca, implementada para atender ao fluxo acadêmico. Antes de atender clientes reais, adicionar OTP ou autenticação federada: CPF não é segredo. Há throttling global na rota, mas ele não substitui segundo fator nem proteção por identidade. O CPF não é colocado no JWT.

HPA escala pods, não os nós. O node group permite 2-4 nós, mas seu tamanho desejado fica em dois; aumentar nós requer alteração de infraestrutura. A demonstração deve medir se os dois `t3.large` comportam a carga e o monitoramento. EKS/RDS têm resiliência gerenciada; Grafana/Loki/Tempo estão com uma réplica e não constituem uma plataforma de observabilidade altamente disponível. Homologação usa um NAT para reduzir custo; produção usa um por AZ.

Notificações são ao menos uma vez: um crash após aceite do SES e antes do commit pode duplicar um envio. SES precisa ter remetente validado e, no sandbox, destinatário validado. Não há promessas de envio antes dessa configuração. Histórico/outbox exigem política de retenção para operação prolongada.

## Referências consultadas

- [API Gateway: integração privada por VPC Link](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-private-integration.html).
- [Versões Kubernetes no EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html).
- [Spring Boot 3.5: logs estruturados](https://docs.spring.io/spring-boot/3.5/reference/features/logging.html).
- [Loki: instalação monolítica](https://grafana.com/docs/loki/latest/setup/install/helm/install-monolithic/).
- [Alloy: coleta de logs Kubernetes](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.source.kubernetes/).
