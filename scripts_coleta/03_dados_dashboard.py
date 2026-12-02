#!/usr/bin/env python3
"""
SCRIPT 3 - Prepara a tabela do dashboard.

Entrada : dados/sbsc_autorias_<N>anos.csv        (gerado pelo Script 2)
          dashboard/mapa_dados/instituicoes_uf.csv (instituicao -> estado, editavel)
Saida   : dashboard/tabelas/autorias.csv         (uma linha por autoria)

O painel calcula tudo (totais, retencao, instituicoes, origem...) a partir dessa tabela,
por isso ele consegue recalcular quando o usuario escolhe periodo, trilhas e ano do mapa.

Colunas: pessoa_id, nome, instituicao, ano, tipo, trilha, artigo_id, origem
  - tipo      : "Anais" ou "Anais Estendidos"
  - trilha    : secao do artigo no SOL (nomes equivalentes unificados abaixo)
  - artigo_id : prefixado pelo tipo, para nao colidir entre os dois periodicos
  - origem    : sigla do estado da PRIMEIRA afiliacao ("RS"), "EXT" para instituicao
                estrangeira, "?" quando a instituicao nao esta no mapeamento

Uso: py dashboard/03_dados_dashboard.py [--anos 5]
"""
import argparse
import csv
from collections import Counter
from pathlib import Path

PASTA_DASH = Path(__file__).resolve().parent      # .../dashboard
RAIZ = PASTA_DASH.parent                          # raiz do projeto
DADOS = RAIZ / "dados"
MAPEAMENTO = PASTA_DASH / "mapa_dados" / "instituicoes_uf.csv"
AFILIACOES_MANUAIS = PASTA_DASH / "mapa_dados" / "afiliacoes_manuais.csv"   # afiliacoes que faltam no SOL

ROTULO = {"anais": "Anais", "anais_estendidos": "Anais Estendidos"}

# Mesma trilha com nome diferente conforme o ano. Edite aqui se discordar.
TRILHAS_EQUIVALENTES = {
    "Desenho de pesquisa": "Desenho de Pesquisa",   # so muda a caixa alta (Anais 2019)
    "Concurso de Teses e Dissertações em Sistemas Colaborativos":
        "Concurso de Teses, Dissertações e TCCs em Sistemas Colaborativos",
}


def carrega_mapeamento() -> dict[str, str]:
    mapa = {}
    with open(MAPEAMENTO, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            mapa[r["instituicao"].strip()] = r["uf"].strip()
    return mapa


def carrega_afiliacoes_manuais() -> dict[tuple[str, str], str]:
    """(artigo_id com prefixo, nome) -> instituicao, para quem veio sem afiliacao do SOL."""
    if not AFILIACOES_MANUAIS.exists():
        return {}
    with open(AFILIACOES_MANUAIS, encoding="utf-8", newline="") as f:
        return {(r["artigo_id"].strip(), r["nome"].strip()): r["instituicao"].strip()
                for r in csv.DictReader(f, delimiter=";")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--anos", type=int, default=5)
    n = ap.parse_args().anos

    entrada = DADOS / f"sbsc_autorias_{n}anos.csv"
    if not entrada.exists():
        raise SystemExit(f"Nao achei {entrada.name}. Rode antes o 02_tratamento_nomes.py")
    uf_de = carrega_mapeamento()
    manuais = carrega_afiliacoes_manuais()
    n_manuais = 0

    saida = PASTA_DASH / "tabelas"
    saida.mkdir(exist_ok=True)
    linhas, sem_mapa = [], Counter()
    with open(entrada, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            trilha = TRILHAS_EQUIVALENTES.get(r["trilha"], r["trilha"])
            prefixo = "A" if r["tipo"] == "anais" else "E"
            artigo = f"{prefixo}{r['artigo_id']}"
            if (artigo, r["nome"]) in manuais:      # afiliacao informada a mao (nao veio do SOL)
                r["instituicao"] = manuais[(artigo, r["nome"])]
                n_manuais += 1
            primeira = r["instituicao"].split(" | ")[0].strip()
            if not primeira:
                origem = "?"
            elif primeira in uf_de:
                origem = uf_de[primeira] or "?"
            else:
                origem = "?"
                sem_mapa[primeira] += 1
            linhas.append({
                "pessoa_id": r["pessoa_id"],
                "nome": r["nome"],
                "instituicao": r["instituicao"],
                "ano": r["ano"],
                "tipo": ROTULO.get(r["tipo"], r["tipo"]),
                "trilha": trilha,
                "artigo_id": f"{prefixo}{r['artigo_id']}",
                "origem": origem,
            })

    campos = ["pessoa_id", "nome", "instituicao", "ano", "tipo", "trilha", "artigo_id", "origem"]
    with open(saida / "autorias.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(linhas)

    print(f"autorias.csv: {len(linhas)} linhas, {len({l['pessoa_id'] for l in linhas})} pessoas, "
          f"{len({l['artigo_id'] for l in linhas})} artigos, {len({l['trilha'] for l in linhas})} trilhas")
    if n_manuais:
        print(f"afiliacoes preenchidas a mao: {n_manuais}")
    por_origem = Counter(l["origem"] for l in linhas)
    print("autorias por origem:", ", ".join(f"{k}={v}" for k, v in por_origem.most_common()))
    if sem_mapa:
        print("\nINSTITUICOES SEM ESTADO (acrescente em dashboard/mapa_dados/instituicoes_uf.csv):")
        for inst, q in sem_mapa.most_common():
            print(f"  {q:3} | {inst}")


if __name__ == "__main__":
    main()
