"""Gera dashboards e pipelines equivalentes dos três repositórios de infraestrutura."""
from pathlib import Path
import json

root = Path(__file__).resolve().parents[1]
panels = []
queries = [
    ("Ordens criadas hoje (UTC)", "max(oficina_ordens_dia)", "short"),
    ("Duração média por status (concluídos em 24h)", "max by (status) (oficina_status_duracao_media_segundos)", "s"),
    ("Latência p95 das APIs", 'histogram_quantile(0.95, sum by (le, uri) (rate(http_server_requests_seconds_bucket{namespace="oficina"}[5m])))', "s"),
    ("CPU dos containers", 'sum by (pod) (rate(container_cpu_usage_seconds_total{namespace="oficina",container="app"}[5m]))', "cores"),
    ("Memória dos containers", 'sum by (pod) (container_memory_working_set_bytes{namespace="oficina",container="app"})', "bytes"),
    ("Uptime observado em 24h", '100 * avg_over_time(up{namespace="oficina"}[24h])', "percent"),
    ("Erros no processamento de OS (5m)", 'sum(increase(http_server_requests_seconds_count{uri=~".*ordens-servico.*",status=~"5.."}[5m]))', "short"),
    ("Notificações pendentes e falhas", 'max by (__name__) ({__name__=~"oficina_integracoes_(pendentes|falhas)"})', "short"),
    ("Falhas HTTP na aprovação externa (5m)", 'sum by (status) (increase(http_server_requests_seconds_count{uri=~"/api/integracoes/.*",status=~"[45].."}[5m]))', "short"),
    ("Réplicas disponíveis", 'kube_deployment_status_replicas_available{namespace="oficina",deployment="oficina"}', "short"),
]
for i, (title, expr, unit) in enumerate(queries):
    panels.append({"id": i+1, "title": title, "type": "timeseries", "datasource": {"type": "prometheus", "uid": "prometheus"},
        "gridPos": {"x": (i % 2)*12, "y": (i//2)*8, "w": 12, "h": 8},
        "targets": [{"refId": "A", "expr": expr, "legendFormat": "{{status}}{{uri}}{{pod}}"}],
        "fieldConfig": {"defaults": {"unit": unit}, "overrides": []}})
panels.append({"id": 20, "title": "Logs JSON (TraceID abre o Tempo)", "type": "logs",
    "datasource": {"type": "loki", "uid": "loki"}, "gridPos": {"x": 0, "y": 40, "w": 24, "h": 10},
    "targets": [{"refId": "A", "expr": '{namespace="oficina",app="oficina"} | json'}]})
(root / "fase3/kubernetes/monitoring/dashboard.json").write_text(json.dumps({
    "uid": "oficina-fase3", "title": "Oficina - Fase 3", "schemaVersion": 39, "version": 1,
    "refresh": "30s", "time": {"from": "now-6h", "to": "now"}, "panels": panels}, indent=2), encoding="utf-8")

workflow = '''name: Fase 3 - COMPONENT
on:
  pull_request:
  push:
    branches: [homologacao, producao]
  workflow_dispatch:
permissions: {contents: read}
concurrency:
  group: COMPONENT-${{ github.ref }}
  cancel-in-progress: false
jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with: {terraform_version: 1.13.3, terraform_wrapper: false}
EXTRA_TESTS
      - run: terraform -chdir=TF_DIR fmt -check
      - run: terraform -chdir=TF_DIR init -backend=false -input=false
      - run: terraform -chdir=TF_DIR validate
      - run: terraform -chdir=TF_DIR test
  deploy:
    needs: validate
    if: github.event_name == 'push' && (github.ref_name == 'homologacao' || github.ref_name == 'producao')
    runs-on: ubuntu-latest
    environment: ${{ github.ref_name }}
    permissions: {contents: read, id-token: write}
    env:
      TFVARS_JSON: ${{ vars.TFVARS_JSON }}
      STATE_BUCKET: ${{ vars.STATE_BUCKET }}
      AWS_REGION: ${{ vars.AWS_REGION }}
      DEPLOY_ENV: ${{ github.ref_name }}
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with: {terraform_version: 1.13.3, terraform_wrapper: false}
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.AWS_ROLE_ARN }}
          aws-region: ${{ vars.AWS_REGION }}
EXTRA_BUILD
      - name: Configuracao do ambiente
        run: |
          python - <<'PY'
          import json, os, pathlib
          data = json.loads(os.environ['TFVARS_JSON'])
          data['environment'] = os.environ['DEPLOY_ENV']
          data['region'] = os.environ['AWS_REGION']
          pathlib.Path('TF_DIR/ci.auto.tfvars.json').write_text(json.dumps(data))
          PY
      - name: Plan e deploy automatico
        run: |
          terraform -chdir=TF_DIR init -input=false -backend-config="bucket=$STATE_BUCKET" -backend-config="key=COMPONENT/$DEPLOY_ENV/terraform.tfstate" -backend-config="region=$AWS_REGION" -backend-config="use_lockfile=true" -backend-config="encrypt=true"
          terraform -chdir=TF_DIR plan -input=false -out=deploy.tfplan
          terraform -chdir=TF_DIR apply -input=false deploy.tfplan
          terraform -chdir=TF_DIR output -json > outputs.json
EXTRA_DEPLOY
      - uses: actions/upload-artifact@v4
        with: {name: outputs-COMPONENT, path: outputs.json}
'''
for component, folder in [("kubernetes", "."), ("database", "."), ("lambda", "infra")]:
    tests = build = deploy = ""
    if component == "lambda":
        tests = "      - run: python -m unittest discover -s . -v\n      - run: python package.py"
        build = "      - run: python package.py"
    if component == "kubernetes":
        deploy = '''      - uses: azure/setup-helm@v4
        with: {version: v3.17.3}
      - name: Instalar observabilidade e metrics-server
        run: |
          aws eks update-kubeconfig --name "oficina-$DEPLOY_ENV"
          bash install-monitoring.sh'''
    value = workflow.replace("COMPONENT", component).replace("TF_DIR", folder).replace("EXTRA_TESTS", tests).replace("EXTRA_BUILD", build).replace("EXTRA_DEPLOY", deploy)
    path = root / "fase3" / component / ".github/workflows/deploy.yml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")
print("Dashboard e pipelines gerados")
