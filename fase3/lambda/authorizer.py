"""Autorizador do gateway. Aplicação revalida token, status e propriedade da OS."""
import base64
import hashlib
import hmac
import json
import os
import time
from auth import secret


def decode(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def handler(event, context):
    try:
        authorization = event.get("headers", {}).get("authorization", "")
        if not authorization.startswith("Bearer "):
            return {"isAuthorized": False}
        header, body, signature = authorization[7:].split(".")
        claims = json.loads(decode(body))
        algorithm = json.loads(decode(header))["alg"]
        client = event.get("rawPath", "").startswith("/api/cliente/")
        if client:
            if claims.get("iss") != "oficina-clientes" or claims.get("perfil") != "CLIENTE" or algorithm != "HS256":
                return {"isAuthorized": False}
            aud = claims.get("aud", [])
            if aud != "oficina-api" and not (isinstance(aud, list) and "oficina-api" in aud):
                return {"isAuthorized": False}
            key = secret(os.environ["JWT_SECRET_ARN"])["key"]
        else:
            if claims.get("iss") != "tech-challenge-oficina" or claims.get("perfil") != "ADMIN" or algorithm != "HS384":
                return {"isAuthorized": False}
            key = secret(os.environ["APP_SECRET_ARN"])["JWT_SECRET"]
        expected = hmac.new(base64.b64decode(key, validate=True), (header + "." + body).encode(),
                            hashlib.sha256 if client else hashlib.sha384).digest()
        now = time.time()
        valid = (hmac.compare_digest(expected, decode(signature)) and bool(claims.get("sub"))
                 and claims.get("exp", 0) > now and claims.get("iat", now + 1) <= now
                 and claims.get("nbf", 0) <= now)
        return {"isAuthorized": valid}
    except Exception:
        return {"isAuthorized": False}
