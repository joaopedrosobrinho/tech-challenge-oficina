import json
import os
import urllib.request
import urllib.error

base = os.environ["API_URL"].rstrip("/")


def request(path, body=None, token=None):
    headers = {"Content-Type": "application/json", "X-Request-ID": "fase3-smoke"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        return response.status, json.load(response)


_, auth = request("/auth/cpf", {"cpf": os.environ["CLIENTE_CPF"]})
token = auth["access_token"]
status, ordem = request("/api/cliente/ordens-servico", {
    "clienteId": int(os.environ["CLIENTE_ID"]), "veiculoId": int(os.environ["VEICULO_ID"]),
    "servicos": [{"servicoId": int(os.environ["SERVICO_ID"]), "quantidade": 1}], "pecas": []}, token)
assert status == 201
path = "/api/cliente/ordens-servico/" + str(ordem["id"])
assert request(path, token=token)[0] == 200
try:
    request(path)
    raise AssertionError("A API aceitou requisição sem token")
except urllib.error.HTTPError as error:
    assert error.code == 401
print("Autenticação, criação, consulta e bloqueio sem token: OK. OS", ordem["numeroOs"])
