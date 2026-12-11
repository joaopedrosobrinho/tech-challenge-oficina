import base64
import json
import unittest
from unittest.mock import patch
import auth
import authorizer


class AuthorizerTest(unittest.TestCase):
    @patch.dict("os.environ", {"JWT_SECRET_ARN": "test"})
    @patch("authorizer.secret", return_value={"key": base64.b64encode(b"x" * 32).decode()})
    def test_client_and_invalid_signatures(self, secret):
        jwt = auth.emitir_token(1, base64.b64encode(b"x" * 32).decode())
        event = {"headers": {"authorization": "Bearer " + jwt}, "rawPath": "/api/cliente/ordens-servico"}
        self.assertTrue(authorizer.handler(event, None)["isAuthorized"])
        event["rawPath"] = "/api/clientes"
        self.assertFalse(authorizer.handler(event, None)["isAuthorized"])
        event["rawPath"] = "/api/cliente/ordens-servico"
        event["headers"]["authorization"] = "Bearer " + jwt[:-5] + "AAAAA"
        self.assertFalse(authorizer.handler(event, None)["isAuthorized"])
        event["headers"]["authorization"] = "Bearer " + auth.emitir_token(1, base64.b64encode(b"x" * 32).decode(), 1)
        self.assertFalse(authorizer.handler(event, None)["isAuthorized"])

    def test_missing_and_malformed_tokens(self):
        for header in ["", "Basic abc", "Bearer a.b.c", "Bearer a.b"]:
            self.assertFalse(authorizer.handler({"headers": {"authorization": header}}, None)["isAuthorized"])
