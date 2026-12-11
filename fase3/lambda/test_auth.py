import base64
import hashlib
import hmac
import json
import unittest
from unittest.mock import patch
import auth


class AuthTest(unittest.TestCase):
    def test_cpf(self):
        self.assertEqual("52998224725", auth.validar_cpf("529.982.247-25"))
        for value in [None, 52998224725, "11111111111", "52998224724", "abc52998224725", "１２３４５６７８９０１"]:
            self.assertIsNone(auth.validar_cpf(value))

    def test_jwt_signature_claims_and_no_cpf(self):
        key = base64.b64encode(b"x" * 32).decode()
        token = auth.emitir_token(42, key, 1000)
        header, payload, signature = token.split(".")
        claims = json.loads(base64.urlsafe_b64decode(payload + "=="))
        self.assertEqual(("42", "CLIENTE", "oficina-api", 1900),
                         (claims["sub"], claims["perfil"], claims["aud"], claims["exp"]))
        self.assertNotIn("cpf", claims)
        self.assertEqual(hmac.new(b"x" * 32, f"{header}.{payload}".encode(), hashlib.sha256).digest(),
                         base64.urlsafe_b64decode(signature + "=="))

    @patch.dict("os.environ", {"JWT_SECRET_ARN": "test"})
    @patch("auth.secret", return_value={"key": base64.b64encode(b"x" * 32).decode()})
    @patch("auth.cliente_ativo")
    def test_handler(self, lookup, secret):
        event = {"body": '{"cpf":"52998224725"}'}
        lookup.return_value = 1
        self.assertEqual(200, auth.handler(event, None)["statusCode"])
        lookup.return_value = None
        self.assertEqual(401, auth.handler(event, None)["statusCode"])
        lookup.side_effect = RuntimeError("database unavailable")
        self.assertEqual(503, auth.handler(event, None)["statusCode"])

    def test_invalid_bodies(self):
        for body in ["{", "[]", "null", '{"cpf":123}', "x" * 1025]:
            self.assertEqual(400, auth.handler({"body": body}, None)["statusCode"])

    @patch("auth.conectar")
    def test_consulta_usa_parametros_e_somente_clientes_ativos(self, connect):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.return_value = (42,)
        self.assertEqual(42, auth.cliente_ativo("52998224725"))
        query, params = cursor.execute.call_args.args
        self.assertIn("ativo = TRUE", query)
        self.assertIn("%s", query)
        self.assertEqual(("52998224725",), params)


if __name__ == "__main__":
    unittest.main()
