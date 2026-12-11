"""Empacota dependências Python puras e CA oficial do RDS para Lambda."""
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request
import zipfile

root = Path(__file__).resolve().parent
dist = root / "dist"
dist.mkdir(exist_ok=True)
package = dist / "package"
if package.exists():
    shutil.rmtree(package)
package.mkdir()
subprocess.run([sys.executable, "-m", "pip", "install", "--only-binary=:all:", "--target", str(package),
                "-r", str(root / "requirements.txt")], check=True)
for name in ["auth.py", "notificacoes.py", "authorizer.py"]:
    shutil.copy2(root / name, package / name)
urllib.request.urlretrieve("https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem", package / "global-bundle.pem")
with zipfile.ZipFile(dist / "function.zip", "w", zipfile.ZIP_DEFLATED) as output:
    for file in sorted(package.rglob("*")):
        if file.is_file():
            output.write(file, file.relative_to(package))
print(dist / "function.zip")
