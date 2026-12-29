#!/usr/bin/env python3
"""
Faz o link próprio de cada episódio: lagostafilmes.com/ep/<id>/

Toda semana, depois de pôr o episódio na lista POSTS do index.html:

    python3 ep/gerar.py

e suba a pasta ep/ junto com o index.html. Não tem nada pra editar aqui.

Cada episódio ganha ep/<id>/index.html, uma página mínima com título, descrição e imagem
próprios (é o que o whatsapp e as redes leem) que leva pra /#<id>, e ep/<id>/capa.png.
  - título:    "lagosta fm · " + o titulo do post (sem titulo, a data)
  - descrição: o resumo do post (sem resumo, só a data do episódio)
  - imagem:    a imagem do post (sem imagem, a capa do site com o nome do episódio, feita no Chrome)
Rascunho e teste ficam de fora. Capa que já existe não é refeita: pra refazer, rode com --capas.
"""
import html, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from urllib.parse import quote, urljoin

SITE = "https://www.lagostafilmes.com/"
RAIZ = Path(__file__).resolve().parent.parent
CHROMES = [
    os.environ.get("CHROME", ""),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "google-chrome", "chromium", "/opt/pw-browsers/chromium",
]

PAGINA = """<!DOCTYPE html>
<html lang="pt-br">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<!-- feito por ep/gerar.py: não editar à mão -->
<title>{titulo} · Lagosta Filmes</title>
<meta name="description" content="{descricao}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Lagosta Filmes">
<meta property="og:title" content="{titulo}">
<meta property="og:description" content="{descricao}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{imagem}">{medidas}
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<meta name="theme-color" content="#A5C7F9">
<style>html{{background:#BCD4EE}}body{{font:12px/1.55 Tahoma,Verdana,sans-serif;text-align:center;padding:40px 16px}}a{{color:#2B4FA8}}</style>
<script>location.replace("../../" + location.search + "#{id}")</script>
<noscript><meta http-equiv="refresh" content="0; url=../../#{id}"></noscript>
</head>
<body><a href="../../#{id}">{titulo}</a></body>
</html>
"""

MEDIDAS = """
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">"""

# a capa.png do site, com o nome do episódio numa etiqueta
CAPA = """<!DOCTYPE html><meta charset="UTF-8"><style>
*{{box-sizing:border-box}}
body{{margin:0;width:1200px;height:630px;overflow:hidden;background:#BCD4EE;display:flex;flex-direction:column;align-items:center;justify-content:center}}
.marca{{background:#FBD899;padding:42px 80px;border:2px solid #D6C39A;box-shadow:8px 8px 0 #D6C39A;transform:rotate(-2deg);line-height:0}}
.marca img{{width:500px}}
.ep{{margin-top:34px;max-width:1000px;background:#FBF4E4;padding:16px 34px;border:2px solid #D6C39A;box-shadow:6px 6px 0 #D6C39A;font:46px/1.25 Tahoma,Verdana,"DejaVu Sans",sans-serif;color:#222018;text-align:center}}
.ep b{{color:#D23B2C}}
</style><div class="marca"><img src="{logo}"></div><div class="ep"><b>lagosta fm</b> · {nome}</div>"""


def ler_posts():
    """a lista POSTS do index.html, de js pra python"""
    fonte = (RAIZ / "index.html").read_text(encoding="utf-8")
    m = re.search(r"^const POSTS = (\[.*?^\]);", fonte, re.S | re.M)
    if not m:
        sys.exit("não achei a lista POSTS no index.html")
    texto = r'("(?:[^"\\]|\\.)*")'
    js = re.sub(texto + r"|//[^\n]*|/\*.*?\*/", lambda x: x[1] or "", m[1], flags=re.S)
    js = re.sub(texto + r"|([A-Za-z_]\w*)(?=\s*:)", lambda x: x[1] or f'"{x[2]}"', js)
    js = re.sub(texto + r"|,(?=\s*[\]}])", lambda x: x[1] or "", js)
    try:
        return json.loads(js)
    except json.JSONDecodeError as e:
        perto = js[max(0, e.pos - 60):e.pos + 60]
        sys.exit(f"não entendi a lista POSTS (use aspas duplas nos textos). perto de:\n{perto}")


def fazer_capa(nome, destino):
    chrome = next((c for c in map(shutil.which, filter(None, CHROMES)) if c), None)
    if not chrome:
        return False
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        pag, png = Path(tmp, "capa.html"), Path(tmp, "capa.png")
        logo = (RAIZ / "logo-lagosta-filmes-tight.png").as_uri()
        pag.write_text(CAPA.format(logo=logo, nome=html.escape(nome)), encoding="utf-8")
        subprocess.run(
            [chrome, "--headless", "--no-sandbox", "--hide-scrollbars", "--force-device-scale-factor=1",
             f"--user-data-dir={tmp}/perfil", "--window-size=1200,630", f"--screenshot={png}", pag.as_uri()],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        if not png.exists():
            return False
        shutil.copyfile(png, destino)
    return True


def main():
    refazer = "--capas" in sys.argv[1:]
    for p in ler_posts():
        if p.get("tipo") != "episodio" or p.get("rascunho") or p.get("teste"):
            continue
        if not re.fullmatch(r"[A-Za-z0-9_-]+", p["id"]):
            sys.exit(f'id "{p["id"]}": use só letras sem acento, números e hífen')
        data = "/".join(reversed(p["data"].split("-")))
        nome = p.get("titulo") or data
        url = f"{SITE}ep/{p['id']}/"
        pasta = RAIZ / "ep" / p["id"]
        pasta.mkdir(parents=True, exist_ok=True)
        capa, medidas = pasta / "capa.png", ""
        if p.get("imagem"):
            imagem = urljoin(SITE, quote(p["imagem"], safe="/:?&=%"))
        elif (capa.exists() and not refazer) or fazer_capa(nome, capa):
            imagem, medidas = url + "capa.png", MEDIDAS
        else:
            print("  aviso: sem o Chrome não deu pra fazer a capa; usei a capa geral do site")
            imagem, medidas = SITE + "capa.png", MEDIDAS
        (pasta / "index.html").write_text(PAGINA.format(
            id=p["id"], url=url, medidas=medidas,
            imagem=html.escape(imagem),
            titulo=html.escape(f"lagosta fm · {nome}"),
            descricao=html.escape(p.get("resumo") or f"episódio de {data}"),
        ), encoding="utf-8")
        print(url)


if __name__ == "__main__":
    main()
