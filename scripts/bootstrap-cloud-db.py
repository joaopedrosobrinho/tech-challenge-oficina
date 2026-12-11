"""Cria papéis de banco com permissões diferentes usando um Job temporário dentro da VPC."""
import base64
import json
import os
import uuid
from deploy_cloud_helpers import run, secret, apply


def bootstrap(phase):
    master = secret(os.environ["DB_MASTER_SECRET_ARN"])
    app = secret(os.environ["APP_DB_SECRET_ARN"])
    auth = secret(os.environ["AUTH_DB_SECRET_ARN"])
    notification = secret(os.environ["NOTIFICATION_DB_SECRET_ARN"])
    env = {"PGHOST": os.environ["DB_HOST"], "PGPORT": "5432", "PGDATABASE": "oficina",
           "PGUSER": master["username"], "PGPASSWORD": master["password"], "PGSSLMODE": "verify-full",
           "PGSSLROOTCERT": "/etc/rds/global-bundle.pem", "APP_PASSWORD": app["password"],
           "AUTH_PASSWORD": auth["password"], "NOTIFY_PASSWORD": notification["password"]}
    for credentials, username in [(app, "oficina_app"), (auth, "oficina_auth"), (notification, "oficina_notify")]:
        if credentials["username"] != username:
            raise ValueError("Nome de usuário diferente do bootstrap documentado")
    name = "db-bootstrap-" + uuid.uuid4().hex[:10]
    apply({"apiVersion": "v1", "kind": "Secret", "metadata": {"name": name, "namespace": "oficina"},
           "data": {k: base64.b64encode(v.encode()).decode() for k, v in env.items()}})
    roles = r"""
\getenv app_password APP_PASSWORD
\getenv auth_password AUTH_PASSWORD
\getenv notify_password NOTIFY_PASSWORD
SELECT 'CREATE ROLE oficina_app LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname='oficina_app') \gexec
SELECT 'CREATE ROLE oficina_auth LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname='oficina_auth') \gexec
SELECT 'CREATE ROLE oficina_notify LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname='oficina_notify') \gexec
ALTER ROLE oficina_app PASSWORD :'app_password';
ALTER ROLE oficina_auth PASSWORD :'auth_password';
ALTER ROLE oficina_notify PASSWORD :'notify_password';
GRANT CONNECT ON DATABASE oficina TO oficina_app, oficina_auth, oficina_notify;
GRANT USAGE, CREATE ON SCHEMA public TO oficina_app;
SELECT format('GRANT oficina_app TO %I', current_user) \gexec
GRANT USAGE ON SCHEMA public TO oficina_auth, oficina_notify;
ALTER ROLE oficina_auth SET default_transaction_read_only = on;
"""
    grants = """
GRANT SELECT (id, cpf_cnpj, ativo) ON clientes TO oficina_auth;
GRANT SELECT, UPDATE ON notificacoes TO oficina_notify;
"""
    sql = roles if phase == "roles" else grants
    job = {"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": name, "namespace": "oficina"},
        "spec": {"backoffLimit": 0, "activeDeadlineSeconds": 120, "ttlSecondsAfterFinished": 60,
            "template": {"spec": {"restartPolicy": "Never", "automountServiceAccountToken": False,
                "containers": [{"name": "db", "image": "postgres:16", "envFrom": [{"secretRef": {"name": name}}],
                    "command": ["sh", "-c", "psql -X -q -v ON_ERROR_STOP=1 <<'SQL'\n" + sql + "\nSQL"],
                    "volumeMounts": [{"name": "ca", "mountPath": "/etc/rds", "readOnly": True}]}],
                "volumes": [{"name": "ca", "configMap": {"name": "rds-ca"}}]}}}}
    try:
        apply(job)
        run("kubectl", "-n", "oficina", "wait", "--for=condition=complete", "job/" + name, "--timeout=150s")
    finally:
        run("kubectl", "-n", "oficina", "delete", "job", name, "--ignore-not-found=true")
        run("kubectl", "-n", "oficina", "delete", "secret", name, "--ignore-not-found=true")


if __name__ == "__main__":
    import sys
    bootstrap(sys.argv[1])
