"""Outbox PostgreSQL -> SES. Entrega ao menos uma vez, sem promessa de exactly-once."""
import json
import os
from auth import conectar


def handler(event, context):
    import boto3
    ses = boto3.client("ses")
    with conectar() as connection:
        cursor = connection.cursor()
        cursor.execute("""SELECT id, destinatario, assunto, mensagem FROM notificacoes
            WHERE enviada_em IS NULL AND proxima_tentativa <= CURRENT_TIMESTAMP
            ORDER BY id LIMIT 10 FOR UPDATE SKIP LOCKED""")
        for id_, email, subject, body in cursor.fetchall():
            try:
                ses.send_email(Source=os.environ["SES_FROM"], Destination={"ToAddresses": [email]},
                    Message={"Subject": {"Data": subject, "Charset": "UTF-8"},
                             "Body": {"Text": {"Data": body, "Charset": "UTF-8"}}})
                cursor.execute("UPDATE notificacoes SET enviada_em = CURRENT_TIMESTAMP WHERE id = %s", (id_,))
            except Exception:
                cursor.execute("""UPDATE notificacoes SET tentativas = tentativas + 1,
                    proxima_tentativa = CURRENT_TIMESTAMP + INTERVAL '60 seconds' WHERE id = %s""", (id_,))
                print(json.dumps({"event": "notificacao_falhou", "notificationId": id_,
                                  "requestId": getattr(context, "aws_request_id", "local")}))
        connection.commit()
    return {"status": "ok"}
