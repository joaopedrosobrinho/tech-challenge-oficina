"""Confere as variáveis do Kubernetes antes de rodar o deploy."""

import argparse
import ipaddress
import json
import re
import subprocess


def verificar(variaveis, ambiente):
    erros = []
    arn = variaveis.get("AWS_ROLE_ARN", "")
    if not re.fullmatch(rf"arn:aws:iam::[0-9]{{12}}:role/oficina-ci-kubernetes-{ambiente}", arn):
        erros.append("AWS_ROLE_ARN precisa do ARN completo do papel do Kubernetes.")
    for chave in ("AWS_REGION", "STATE_BUCKET"):
        if not variaveis.get(chave, "").strip():
            erros.append(f"Falta preencher {chave}.")
    try:
        dados = json.loads(variaveis.get("TFVARS_JSON", ""))
    except ValueError:
        dados = None
    if not isinstance(dados, dict):
        return erros + ["TFVARS_JSON precisa ser um objeto JSON."]
    if dados.get("ci_role_arn") != arn:
        erros.append("ci_role_arn difere de AWS_ROLE_ARN.")
    if dados.get("app_role_arn") != arn.replace("ci-kubernetes-", "ci-app-"):
        erros.append("Confira a conta e o ambiente em app_role_arn.")
    redes = dados.get("api_access_cidrs")
    if not isinstance(redes, list) or not redes:
        return erros + ["Informe os CIDRs de acesso ao EKS."]
    for rede in redes:
        try:
            if not isinstance(rede, str) or "/" not in rede:
                raise ValueError
            if ipaddress.IPv4Network(rede).prefixlen == 0:
                erros.append("O endpoint do EKS aceita conexões de qualquer IP. Revise a rede.")
        except ValueError:
            erros.append("CIDR inválido em api_access_cidrs.")
    return erros


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ambiente", choices=["homologacao", "producao"])
    parser.add_argument("--repo", default="joaopedrosobrinho/oficina-kubernetes")
    args = parser.parse_args()
    # Leio apenas variáveis do ambiente. Os valores ficam fora dos logs.
    resultado = subprocess.check_output([
        "gh", "variable", "list", "--repo", args.repo, "--env", args.ambiente,
        "--json", "name,value"
    ])
    problemas = verificar({v["name"]: v["value"] for v in json.loads(resultado)}, args.ambiente)
    if problemas:
        raise SystemExit("\n".join(problemas))
    print("Variáveis consistentes. O acesso à AWS e à rede ainda precisa ser validado.")
