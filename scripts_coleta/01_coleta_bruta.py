#!/usr/bin/env python3
"""
SCRIPT 1 - Coleta BRUTA de autores do SBSC (SOL / SBC OpenLib)

Coleta, para os N anos mais recentes, os artigos dos dois periodicos:
  - sbsc            -> Anais
  - sbsc_estendido  -> Anais Estendidos
e grava um JSON com NOME e INSTITUICAO de cada autor, separado por ano.

Nenhum tratamento de nomes e feito aqui (isso e o Script 2). Apenas
decodificacao de entidades HTML (&amp; -> &) e remocao de espacos nas pontas.

Uso:
    py 01_coleta_bruta.py                 # ultimos 5 anos (padrao)
    py 01_coleta_bruta.py --anos 10       # ultimos 10 anos
    py 01_coleta_bruta.py --forcar        # recoleta mesmo se o JSON ja existir

Somente biblioteca padrao (sem pip install).
"""
import argparse
import hashlib
import html
import json
import re
import shutil
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

BASE = "https://sol.sbc.org.br/index.php"
PERIODICOS = {
    "anais": "sbsc",
    "anais_estendidos": "sbsc_estendido",
}
UA = "Mozilla/5.0 (pesquisa academica - coleta SBSC evasao/permanencia)"
PAUSA = 0.6          # segundos entre requisicoes (gentileza com o servidor)
TENTATIVAS = 4

RAIZ = Path(__file__).resolve().parent
PASTA_DADOS = RAIZ / "dados"
PASTA_CACHE = PASTA_DADOS / "cache_html"
PASTA_BACKUP = PASTA_DADOS / "backup"


# --------------------------------------------------------------------------
# HTTP com cache em disco
# --------------------------------------------------------------------------
def baixar(url: str) -> str:
    PASTA_CACHE.mkdir(parents=True, exist_ok=True)
    arq = PASTA_CACHE / (hashlib.sha1(url.encode()).hexdigest() + ".html")
    if arq.exists():
        return arq.read_text(encoding="utf-8")

    ultimo_erro = None
    for t in range(1, TENTATIVAS + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                texto = r.read().decode("utf-8", errors="replace")
            arq.write_text(texto, encoding="utf-8")
            time.sleep(PAUSA)
            return texto
        except Exception as e:  # rede instavel, 5xx, timeout...
            ultimo_erro = e
            time.sleep(2 * t)
    raise RuntimeError(f"Falha ao baixar {url}: {ultimo_erro}")


def limpar(txt: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(txt)).strip()


# --------------------------------------------------------------------------
# Parsers
# --------------------------------------------------------------------------
def listar_edicoes(slug: str) -> dict[int, str]:
    """Retorna {ano: url_da_edicao} lendo o arquivo (com paginacao)."""
    edicoes: dict[int, str] = {}
    visitadas, fila = set(), [f"{BASE}/{slug}/issue/archive"]
    while fila:
        url = fila.pop(0)
        if url in visitadas:
            continue
        visitadas.add(url)
        pagina = baixar(url)
        for href, texto in re.findall(
            r'<a[^>]*href="([^"]*/issue/view/\d+)"[^>]*>(.*?)</a>', pagina, re.S
        ):
            m = re.search(r"\b(19|20)\d{2}\b", limpar(re.sub(r"<[^>]+>", " ", texto)))
            if m:
                edicoes.setdefault(int(m.group(0)), href)
        for prox in re.findall(r'href="([^"]*/issue/archive/\d+)"', pagina):
            fila.append(prox)
    return edicoes


def listar_artigos(url_edicao: str) -> list[dict]:
    """Percorre a edicao em ordem: guarda a secao (h2) e os links de artigo."""
    pagina = baixar(url_edicao)
    itens, secao, vistos = [], "", set()
    for m in re.finditer(
        r"<h2[^>]*>(.*?)</h2>|href=\"([^\"]*/article/view/(\d+))\"", pagina, re.S
    ):
        if m.group(1) is not None:
            secao = limpar(re.sub(r"<[^>]+>", " ", m.group(1)))
        else:
            art_id = m.group(3)
            if art_id not in vistos:
                vistos.add(art_id)
                itens.append({"id": art_id, "url": m.group(2), "secao": secao})
    return itens


def ler_artigo(item: dict) -> dict:
    """Le as meta tags citation_* da pagina do artigo."""
    pagina = baixar(item["url"])
    metas = re.findall(
        r'<meta\s+name="(citation_[a-z_]+)"\s+content="(.*?)"\s*/?>', pagina, re.S
    )
    autores, titulo, data, doi = [], "", "", ""
    for nome, valor in metas:
        valor = limpar(valor)
        if nome == "citation_author":
            autores.append({"nome": valor, "instituicao": ""})
        elif nome == "citation_author_institution" and autores:
            # a instituicao vem logo apos o autor a que pertence
            if autores[-1]["instituicao"]:
                autores[-1]["instituicao"] += "; " + valor
            else:
                autores[-1]["instituicao"] = valor
        elif nome == "citation_title" and not titulo:
            titulo = valor
        elif nome == "citation_date" and not data:
            data = valor
        elif nome == "citation_doi" and not doi:
            doi = valor
    return {
        "id": item["id"],
        "titulo": titulo,
        "secao": item["secao"],
        "data": data,
        "doi": doi,
        "url": item["url"],
        "autores": autores,
    }


# --------------------------------------------------------------------------
# Filtro de itens que nao sao artigos (prefacio, comites, etc.)
# --------------------------------------------------------------------------
def eh_artigo_valido(secao: str, titulo: str) -> bool:
    """Decide se o item da edicao deve entrar na coleta.

    TODO(human): implemente o criterio. Ex.: descartar itens sem autores
    ou cujas secoes/titulos indiquem material editorial (prefacio, comite,
    palestra convidada, indice...). Retorne True para manter, False para descartar.
    """
    descartar = ["abertura", "prefácio", "prefacio", "comitê", "comite", "índice", "indice"]
    # so a secao e avaliada: o titulo pode conter essas palavras num artigo legitimo
    return not any(p in secao.lower() for p in descartar)


# --------------------------------------------------------------------------
# Principal
# --------------------------------------------------------------------------
def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Coleta bruta de autores do SBSC (SOL)")
    ap.add_argument("--anos", type=int, default=5, help="quantos anos recentes (padrao 5)")
    ap.add_argument("--forcar", action="store_true", help="recoleta mesmo se o JSON existir")
    args = ap.parse_args()

    saida = PASTA_DADOS / f"sbsc_bruto_{args.anos}anos.json"
    if saida.exists() and not args.forcar:
        print(f"[ok] {saida.name} ja existe - nada a coletar. Use --forcar para refazer.")
        return

    # 1) edicoes disponiveis em cada periodico
    edicoes = {tipo: listar_edicoes(slug) for tipo, slug in PERIODICOS.items()}
    ano_max = max(a for e in edicoes.values() for a in e)
    anos_alvo = list(range(ano_max, ano_max - args.anos, -1))
    print(f"Anos alvo: {anos_alvo}")

    # 2) coleta por ano
    resultado: dict[str, dict] = {}
    for ano in anos_alvo:
        resultado[str(ano)] = {}
        for tipo in PERIODICOS:
            url_ed = edicoes[tipo].get(ano)
            if not url_ed:
                print(f"[{ano}] {tipo}: sem edicao publicada")
                resultado[str(ano)][tipo] = []
                continue
            itens = listar_artigos(url_ed)
            artigos = []
            for i, it in enumerate(itens, 1):
                art = ler_artigo(it)
                if eh_artigo_valido(art["secao"], art["titulo"]):
                    artigos.append(art)
                print(f"\r[{ano}] {tipo}: {i}/{len(itens)}", end="", flush=True)
            print()
            resultado[str(ano)][tipo] = artigos

    # 3) grava JSON + copia de seguranca (base imutavel para o Script 2)
    PASTA_BACKUP.mkdir(parents=True, exist_ok=True)
    doc = {
        "gerado_em": datetime.now().isoformat(timespec="seconds"),
        "fonte": BASE,
        "periodicos": PERIODICOS,
        "anos": anos_alvo,
        "por_ano": resultado,
    }
    saida.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    copia = PASTA_BACKUP / f"{saida.stem}_{datetime.now():%Y%m%d_%H%M%S}.json"
    shutil.copy2(saida, copia)

    # resumo
    for ano, tipos in resultado.items():
        for tipo, arts in tipos.items():
            n_aut = sum(len(a["autores"]) for a in arts)
            print(f"{ano} | {tipo:17} | {len(arts):3} artigos | {n_aut:4} autorias")
    print(f"\nJSON: {saida}\nCopia: {copia}")


if __name__ == "__main__":
    main()
