"""Gera PDF final somente com links e confirmação informados; --rascunho marca pendências."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

parser = argparse.ArgumentParser()
parser.add_argument("--manifest", default="docs/fase3/entrega.example.json")
parser.add_argument("--rascunho", action="store_true")
args = parser.parse_args()
data = json.loads(Path(args.manifest).read_text(encoding="utf-8"))


def valid_url(value):
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc)


repos = data.get("repositorios", {})
complete = (set(repos) == {"app", "lambda", "kubernetes", "database"}
    and all(valid_url(value) for value in repos.values())
    and len(set(repos.values())) == 4
    and bool(data.get("documentacoes")) and all(valid_url(value) for value in data["documentacoes"])
    and valid_url(data.get("video_url", "")) and 0 < data.get("video_duracao_minutos", 0) <= 15
    and data.get("acesso_soat_architecture_confirmado") is True)
if not args.rascunho and not complete:
    raise SystemExit("Entrega incompleta: informe quatro repositórios, documentações, vídeo de até 15 minutos e confirme acesso do avaliador. Use --rascunho somente para revisão.")
output = Path("output/pdf")
output.mkdir(parents=True, exist_ok=True)
path = output / ("entrega-fase-3-rascunho.pdf" if args.rascunho else "entrega-fase-3.pdf")
styles = getSampleStyleSheet()
styles["Normal"].fontSize = 10
styles["Normal"].leading = 15
styles["Normal"].alignment = TA_LEFT
story = [Paragraph("Tech Challenge - Fase 3", styles["Title"]), Spacer(1, 12),
         Paragraph(escape(data.get("grupo", "Grupo não informado")), styles["Normal"])]
if args.rascunho:
    story += [Spacer(1, 12), Paragraph("RASCUNHO - NÃO SUBMETER: links e evidências ainda pendentes.", styles["Heading2"])]


def section(title, values):
    story.append(Paragraph(title, styles["Heading2"]))
    for label, value in values:
        text = escape(value or "PENDENTE")
        if value and valid_url(value):
            text = '<link href="' + escape(value, {'"': '&quot;'}) + '" color="#1261a0">' + text + '</link>'
        story.append(Paragraph(escape(label) + ": " + text, styles["Normal"]))
        story.append(Spacer(1, 5))


section("Repositórios", [(name, repos.get(name, "")) for name in ["app", "lambda", "kubernetes", "database"]])
section("Documentações", [("Arquitetura / instruções", value) for value in data.get("documentacoes", [])] or [("Arquitetura / instruções", "")])
section("Deploys", list(data.get("deploys", {}).items()))
section("Vídeo", [("YouTube / Vimeo", data.get("video_url", "")), ("Duração", str(data.get("video_duracao_minutos", 0)) + " minutos")])
section("Acesso do avaliador", [("soat-architecture", "Acesso aos quatro repositórios confirmado pelo responsável" if data.get("acesso_soat_architecture_confirmado") else "PENDENTE - confirmar acesso aceito nos quatro repositórios")])
story.append(Spacer(1, 14))
story.append(Paragraph("A confirmação de acesso e os links são fornecidos pelo responsável; este documento não cria convites nem valida login nas plataformas.", styles["Normal"]))
SimpleDocTemplate(str(path), title="Tech Challenge Fase 3", author="Equipe Oficina", rightMargin=48, leftMargin=48, topMargin=44, bottomMargin=44).build(story)
print(path)
