"""Aplica proteções a repositórios existentes. Executar só depois do bootstrap das branches."""
import argparse
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--owner", required=True)
parser.add_argument("--app-repo", default="tech-challenge-oficina")
parser.add_argument("--apply", action="store_true")
parser.add_argument("--invite-evaluator", action="store_true")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
protection = json.loads((root / "docs/fase3/branch-protection.json").read_text())


def api(path, payload, method="PUT"):
    if not args.apply:
        print(method, path)
        return
    subprocess.run(["gh", "api", "--method", method, path, "--input", "-"], input=json.dumps(payload), text=True, check=True,
                   stdout=subprocess.DEVNULL)


for component in ["app", "lambda", "kubernetes", "database"]:
    name = args.app_repo if component == "app" else f"oficina-{component}"
    repo = f"{args.owner}/{name}"
    protection["required_status_checks"]["contexts"] = ["test" if component == "app" else "validate"]
    for branch in ["main", "homologacao", "producao"]:
        api(f"repos/{repo}/branches/{branch}/protection", protection)
    for environment in ["homologacao", "producao"]:
        api(f"repos/{repo}/environments/{environment}", {"deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True}})
        # Evita duplicar a regra da branch ao rodar o script de novo.
        endpoint = f"repos/{repo}/environments/{environment}/deployment-branch-policies"
        existing = []
        if args.apply:
            existing = json.loads(subprocess.check_output(["gh", "api", endpoint], text=True))["branch_policies"]
        if not any(item["name"] == environment and item.get("type", "branch") == "branch" for item in existing):
            api(endpoint, {"name": environment, "type": "branch"}, "POST")
    if args.invite_evaluator:
        api(f"repos/{repo}/collaborators/soat-architecture", {"permission": "pull"})
print("Configuração aplicada" if args.apply else "Simulação: acrescente --apply para executar; convites exigem --invite-evaluator")
