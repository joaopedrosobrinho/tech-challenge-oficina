"""Bootstrap explícito de Secrets Manager. Requer AWS CLI autenticada; nunca exibe valores."""
import argparse
import base64
import json
import secrets
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--environment", choices=["homologacao", "producao"], required=True)
parser.add_argument("--admin-email", required=True)
args = parser.parse_args()
values = {
    "app-db": {"username": "oficina_app", "password": secrets.token_urlsafe(36)},
    "auth-db": {"username": "oficina_auth", "password": secrets.token_urlsafe(36)},
    "notification-db": {"username": "oficina_notify", "password": secrets.token_urlsafe(36)},
    "cliente-jwt": {"key": base64.b64encode(secrets.token_bytes(32)).decode()},
    "app": {"ADMIN_EMAIL": args.admin_email, "ADMIN_PASSWORD": secrets.token_urlsafe(32),
            "JWT_SECRET": base64.b64encode(secrets.token_bytes(48)).decode(), "INTEGRATION_TOKEN": secrets.token_urlsafe(48)}
}
for suffix, value in values.items():
    name = f"oficina/{args.environment}/{suffix}"
    check = subprocess.run(["aws", "secretsmanager", "describe-secret", "--secret-id", name], capture_output=True, text=True)
    if check.returncode == 0:
        print(suffix, json.loads(check.stdout)["ARN"], "(existente, preservado)")
        continue
    if "ResourceNotFoundException" not in check.stderr:
        raise RuntimeError("Não foi possível consultar Secrets Manager; confira autenticação e permissões.")
    # AWS CLI recebe JSON via stdin; valor não aparece na lista de processos.
    result = subprocess.run(["aws", "secretsmanager", "create-secret", "--cli-input-json", "file:///dev/stdin"],
                            input=json.dumps({"Name": name, "SecretString": json.dumps(value)}),
                            capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError("Falha ao criar segredo. Execute este bootstrap em Linux/WSL com AWS CLI.")
    print(suffix, json.loads(result.stdout)["ARN"])
