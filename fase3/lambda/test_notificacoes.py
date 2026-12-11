import sys
import types
import unittest
from unittest.mock import MagicMock, patch
import notificacoes


class NotificacoesTest(unittest.TestCase):
    @patch.dict("os.environ", {"SES_FROM": "oficina@example.com"})
    @patch("notificacoes.conectar")
    def test_envio_e_retry_ficam_na_mesma_transacao(self, connect):
        connection = connect.return_value.__enter__.return_value
        cursor = connection.cursor.return_value
        cursor.fetchall.return_value = [(1, "cliente@example.com", "OS", "Atualização"),
                                       (2, "outro@example.com", "OS", "Atualização")]
        ses = MagicMock()
        ses.send_email.side_effect = [{"MessageId": "ok"}, RuntimeError("SES unavailable")]
        with patch.dict(sys.modules, {"boto3": types.SimpleNamespace(client=lambda service: ses)}):
            self.assertEqual({"status": "ok"}, notificacoes.handler({}, None))
        sql = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertIn("FOR UPDATE SKIP LOCKED", sql[0])
        self.assertIn("enviada_em = CURRENT_TIMESTAMP", sql[1])
        self.assertIn("tentativas = tentativas + 1", sql[2])
        self.assertEqual((2,), cursor.execute.call_args_list[2].args[1])
        connection.commit.assert_called_once()

    @patch("notificacoes.conectar", side_effect=RuntimeError("database down"))
    def test_falha_de_conexao_nao_e_reportada_como_sucesso(self, connect):
        with patch.dict(sys.modules, {"boto3": types.SimpleNamespace(client=lambda service: MagicMock())}):
            with self.assertRaises(RuntimeError):
                notificacoes.handler({}, None)
