"""Implanta imagem imutável no contexto EKS atual, obtendo segredos sem imprimi-los."""
import base64
import json
import os
import subprocess
import urllib.request
from pathlib import Path


def run(*args, data=None):
    return subprocess.run(args, input=data, text=True, capture_output=True, check=True).stdout


def secret(arn):
    return json.loads(json.loads(run("aws", "secretsmanager", "get-secret-value", "--secret-id", arn))["SecretString"])


def apply(value):
    run("kubectl", "apply", "-f", "-", data=json.dumps(value))


def main():
    # ARN e nomes de recursos são configuração, nunca valores secretos em argumentos.
    config = secret(os.environ["APP_SECRET_ARN"])
    database = secret(os.environ["APP_DB_SECRET_ARN"])
    jwt = secret(os.environ["CLIENTE_JWT_SECRET_ARN"])
    config.update({"SPRING_DATASOURCE_URL": "jdbc:postgresql://" + os.environ["DB_HOST"] +
                   ":5432/oficina?sslmode=verify-full&sslrootcert=/etc/rds/global-bundle.pem",
                   "SPRING_DATASOURCE_USERNAME": database["username"],
                   "SPRING_DATASOURCE_PASSWORD": database["password"],
                   "CLIENTE_JWT_SECRET": jwt["key"], "DEPLOY_ENV": os.environ["DEPLOY_ENV"]})
    for key in ("ADMIN_EMAIL", "ADMIN_PASSWORD", "JWT_SECRET", "INTEGRATION_TOKEN"):
        if not config.get(key):
            raise ValueError(f"Campo obrigatório ausente no segredo da aplicação: {key}")
    # Namespace criado pelo repositório Kubernetes; papel da aplicação é limitado a ele.
    apply({"apiVersion": "v1", "kind": "Secret", "metadata": {"name": "oficina-cloud", "namespace": "oficina"},
           "type": "Opaque", "data": {k: base64.b64encode(str(v).encode()).decode() for k, v in config.items()}})
    with urllib.request.urlopen("https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem", timeout=30) as response:
        ca = response.read().decode()
    apply({"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "rds-ca", "namespace": "oficina"},
           "data": {"global-bundle.pem": ca}})
    import sys
    subprocess.run([sys.executable, "scripts/bootstrap-cloud-db.py", "roles"], check=True)
    manifest = Path("k8s/cloud/app.yaml").read_text().replace("IMAGE_REPLACED_BY_PIPELINE", os.environ["IMAGE"])
    run("kubectl", "apply", "-f", "-", data=manifest)
    # Secret changes require a rollout even when rerunning a deployment of the same image.
    run("kubectl", "-n", "oficina", "rollout", "restart", "deployment/oficina")
    run("kubectl", "-n", "oficina", "rollout", "status", "deployment/oficina", "--timeout=300s")
    subprocess.run([sys.executable, "scripts/bootstrap-cloud-db.py", "grants"], check=True)
    print("Rollout da aplicação concluído")


if __name__ == "__main__":
    main()
