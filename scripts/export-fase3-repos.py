"""Exporta quatro árvores independentes. Não publica nem sobrescreve destinos existentes."""
import argparse
from pathlib import Path
import shutil

parser = argparse.ArgumentParser()
parser.add_argument("--output", default="output/repos")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
destination = Path(args.output).resolve()
names = ["oficina-app", "oficina-lambda", "oficina-kubernetes", "oficina-database"]
for name in names:
    if (destination / name).exists():
        raise SystemExit(f"Destino já existe: {destination / name}. Use outro --output para preservar os arquivos.")
destination.mkdir(parents=True, exist_ok=True)
app = destination / "oficina-app"
app.mkdir()
for name in ["src", "scripts", "docs", "k8s", "infra"]:
    shutil.copytree(root / name, app / name, ignore=shutil.ignore_patterns("__pycache__", ".terraform", "*.tfstate*", "*.tfvars", "*.tfvars.json", "kubeconfig", "*-secret.yaml"))
for name in ["pom.xml", "Dockerfile", "docker-compose.yml", ".env.example", ".gitignore", ".dockerignore", ".gitattributes", "README.md"]:
    shutil.copy2(root / name, app / name)
(app / ".github/workflows").mkdir(parents=True)
shutil.copy2(root / ".github/workflows/cloud.yml", app / ".github/workflows/cloud.yml")
for component in ["lambda", "kubernetes", "database"]:
    shutil.copytree(root / "fase3" / component, destination / ("oficina-" + component),
        ignore=shutil.ignore_patterns(".terraform", "dist", "__pycache__", "*.tfstate*", "*.tfvars", "*.tfvars.json", "*.tfplan"))
    (destination / ("oficina-" + component) / ".gitignore").write_text(
        ".terraform/\n**/.terraform/\n*.tfstate*\n*.tfvars\n*.tfvars.json\n*.tfplan\ndist/\n__pycache__/\n*.pyc\n.env\n", encoding="utf-8")
    shutil.copytree(root / "docs/fase3", destination / ("oficina-" + component) / "docs/fase3")
print("Quatro repositórios exportados em", destination)
