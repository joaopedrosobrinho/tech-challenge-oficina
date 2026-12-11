"""Autenticação acadêmica por CPF. CPF identifica; não comprova posse da identidade."""
import base64
import hashlib
import hmac
import json
import os
import re
import time
import uuid


def validar_cpf(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:[0-9]{11}|[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2})", value):
        return None
    cpf = re.sub(r"[^0-9]", "", value)
    if len(set(cpf)) == 1:
        return None
    for size in (9, 10):
        digit = (sum(int(cpf[i]) * (size + 1 - i) for i in range(size)) * 10 % 11) % 10
        if digit != int(cpf[size]):
            return None
    return cpf


def secret(arn):
    import boto3
    return json.loads(boto3.client("secretsmanager").get_secret_value(SecretId=arn)["SecretString"])


def conectar():
    import pg8000.dbapi
    import ssl
    credentials = secret(os.environ["DB_SECRET_ARN"])
    return pg8000.dbapi.connect(host=os.environ["DB_HOST"], port=5432, database="oficina",
        user=credentials["username"], password=credentials["password"], timeout=5,
        ssl_context=ssl.create_default_context(cafile=os.environ.get("RDS_CA_BUNDLE")))


def cliente_ativo(cpf):
    with conectar() as connection:
        cursor = connection.cursor()
        cursor.execute("SET TRANSACTION READ ONLY")
        cursor.execute("SELECT id FROM clientes WHERE cpf_cnpj = %s AND ativo = TRUE", (cpf,))
        row = cursor.fetchone()
        return row[0] if row else None


def emitir_token(cliente_id, key, now=None):
    now = int(time.time()) if now is None else now
    raw_key = base64.b64decode(key, validate=True)
    if len(raw_key) < 32:
        raise ValueError("Chave JWT deve possuir pelo menos 256 bits")
    def encode(value):
        return base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode()).rstrip(b"=")
    payload = {"sub": str(cliente_id), "iss": "oficina-clientes", "aud": "oficina-api",
        "perfil": "CLIENTE", "iat": now, "exp": now + 900, "jti": str(uuid.uuid4())}
    message = encode({"alg": "HS256", "typ": "JWT"}) + b"." + encode(payload)
    signature = base64.urlsafe_b64encode(hmac.new(raw_key, message, hashlib.sha256).digest()).rstrip(b"=")
    return (message + b"." + signature).decode()


def response(code, body):
    return {"statusCode": code, "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
            "body": json.dumps(body)}


def handler(event, context):
    try:
        raw = event.get("body") or "{}"
        if event.get("isBase64Encoded"):
            raw = base64.b64decode(raw, validate=True).decode()
        if len(raw) > 1024:
            return response(400, {"mensagem": "Requisição inválida"})
        body = json.loads(raw)
        cpf = validar_cpf(body.get("cpf")) if isinstance(body, dict) else None
        if not cpf:
            return response(400, {"mensagem": "CPF inválido"})
    except (ValueError, TypeError, UnicodeError):
        return response(400, {"mensagem": "Requisição inválida"})
    try:
        cliente = cliente_ativo(cpf)
        if not cliente:
            return response(401, {"mensagem": "Cliente não autorizado"})
        token = emitir_token(cliente, secret(os.environ["JWT_SECRET_ARN"])["key"])
        print(json.dumps({"event": "cliente_autenticado", "requestId": getattr(context, "aws_request_id", "local")}))
        return response(200, {"access_token": token, "token_type": "Bearer", "expires_in": 900})
    except Exception:
        print(json.dumps({"event": "autenticacao_falhou", "requestId": getattr(context, "aws_request_id", "local")}))
        return response(503, {"mensagem": "Autenticação indisponível"})
