#!/usr/bin/env python3
"""
SCRIPT 2 - Tratamento dos nomes (usa o JSON do Script 1, sem acessar a web)

Entrada : dados/sbsc_bruto_<N>anos.json
Saidas  : dados/sbsc_tratado_<N>anos.json   (um registro por pessoa)
          dados/sbsc_tratado_<N>anos.csv    (visao tabular, abre no Excel)
          dados/sbsc_revisao_<N>anos.csv    (pares duvidosos p/ conferir a mao)

Etapas:
  1. Normaliza o texto (unicode, espacos, caixa alta/baixa).
  2. Gera chave de comparacao (sem acento, sem pontuacao, sem particulas).
  3. Agrupa variantes do mesmo autor:
       - chave igual                                -> mesma pessoa
       - mesmo 1o nome e ultimo sobrenome, nomes do meio compativeis
         (inicial vale como abreviacao)             -> mesma pessoa
       - um dos nomes sem nome do meio              -> une so se compartilharem
         instituicao; senao vai para o CSV de revisao
  4. Resume por pessoa: instituicoes, anos, tipos de anais, n. de artigos.

Uso:  py 02_tratamento_nomes.py [--anos 5]
"""
import argparse
import csv
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
PASTA_DADOS = RAIZ / "dados"
PARTICULAS = {"de", "da", "do", "das", "dos", "e", "di", "du", "del", "van", "von"}


# --------------------------------------------------------------------------
# Normalizacao
# --------------------------------------------------------------------------
def sem_acento(s: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn"
    )


def limpar_nome(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"\s+", " ", s).strip(" ,;")
    # "SILVA, Joao" -> "Joao SILVA"
    if s.count(",") == 1:
        sobrenome, resto = [p.strip() for p in s.split(",")]
        if sobrenome and resto:
            s = f"{resto} {sobrenome}"
    # CAIXA ALTA ou caixa baixa -> Capitalizado (preserva particulas minusculas)
    if s.isupper() or s.islower():
        partes = [
            p.lower() if p.lower() in PARTICULAS else p.capitalize() for p in s.split()
        ]
        s = " ".join(partes)
    return s


def tokens_chave(nome: str) -> list[str]:
    t = re.sub(r"[^a-z\s]", " ", sem_acento(nome).lower())
    return [x for x in t.split() if x not in PARTICULAS]


def norm_inst(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", sem_acento(s).lower())


# Casos que nenhuma regra resolve: chave normalizada -> chave normalizada de destino.
# Edite/estenda a vontade e rode de novo (nao precisa coletar nada).
ALIASES = {
    "iffaroupilha": "iffar",
    "iffarroupilha": "iffar",
    "cpii": "cp2",
    "northernarizonauniversity": "nau",
    "escolapolitecnicaatituseducacao": "atituseducation",
    "sidiainstituteofscienceandtechnology": "sidia",
    "samsungocean": "samsungoceancenter",
    "estuea": "uea",
    "imeusp": "usp",
    "fpf": "fpftech",
    "pucrj": "pucrio",
}
# Nome corrigido de uma autoria especifica: (id do artigo, posicao do autor) -> nome.
# sbsc 9947 (2017) lista dois "Rodrigo R. Oliveira" que sao pessoas diferentes (e-mails remor@ e ruasoliveira@ no PDF;
# os dois nomes aparecem por extenso em sbsc 9501, de 2016).
NOMES_CORRIGIDOS = {
    ("9947", 3): "Rodrigo Remor Oliveira",
    ("9947", 4): "Rodrigo Ruas Oliveira",
}
# Afiliacoes multiplas escritas sem espaco ao redor da barra: reescritas para o separador " / ".
BRUTOS_CORRIGIDOS = {
    "UFAM/SIDIA": "UFAM / SIDIA",
    "UEA/Samsung Ocean": "UEA / Samsung Ocean",
    "UNINORTE/UFAM/EST-UEA": "UNINORTE / UFAM / EST-UEA",
    "UTFPR/NAU": "UTFPR / NAU",
    "UFMG/UFVJM": "UFMG / UFVJM",
    "USP/PUC-SP": "USP / PUC-SP",
    "UFAM/FPF": "UFAM / FPF",
    "UFES/UFRGS": "UFES / UFRGS",
}
# Nome de exibicao forcado para instituicoes que aparecem so como sigla.
# chave normalizada -> (nome, sigla)
NOMES_FORCADOS = {
    "ufj": ("Universidade Federal de Jataí", "UFJ"),
    # Curadoria de 2026-11-11: nome completo lido no PDF de um artigo de cada instituicao
    # (lista e fonte em resultados_artigo/curadoria_instituicoes_2026-11-11.md).
    "ufjf": ("Universidade Federal de Juiz de Fora", "UFJF"),
    "cefetmg": ("Centro Federal de Educação Tecnológica de Minas Gerais", "CEFET-MG"),
    "furb": ("Universidade Regional de Blumenau", "FURB"),
    "uea": ("Universidade do Estado do Amazonas", "UEA"),
    "fivj": ("Faculdades Integradas Vianna Júnior", "FIVJ"),
    "utfpr": ("Universidade Tecnológica Federal do Paraná", "UTFPR"),
    "ifsul": ("Instituto Federal de Educação, Ciência e Tecnologia Sul-rio-grandense", "IFSul"),
    "uft": ("Universidade Federal do Tocantins", "UFT"),
    "unifor": ("Universidade de Fortaleza", "UNIFOR"),
    "iffar": ("Instituto Federal Farroupilha", "IFFar"),
    "ime": ("Instituto Militar de Engenharia", "IME"),
    "pucmg": ("Pontifícia Universidade Católica de Minas Gerais", "PUC Minas"),
    "ufma": ("Universidade Federal do Maranhão", "UFMA"),
    "ufrpe": ("Universidade Federal Rural de Pernambuco", "UFRPE"),
    "inpe": ("Instituto Nacional de Pesquisas Espaciais", "INPE"),
    "uem": ("Universidade Estadual de Maringá", "UEM"),
    "unicesumar": ("Centro Universitário de Maringá", "Unicesumar"),
    "eku": ("Eastern Kentucky University", "EKU"),
    "ines": ("Instituto Nacional de Educação de Surdos", "INES"),
    "feevale": ("Universidade Feevale", ""),
    "ifs": ("Instituto Federal de Sergipe", "IFS"),
    "upf": ("Universidade de Passo Fundo", "UPF"),
    "uninorte": ("Centro Universitário do Norte", "UNINORTE"),
    "ufs": ("Universidade Federal de Sergipe", "UFS"),
    "semsa": ("Secretaria Municipal de Saúde de Santarém", "SEMSA"),
    "ufal": ("Universidade Federal de Alagoas", "UFAL"),
    "ifpb": ("Instituto Federal da Paraíba", "IFPB"),
    "embrapa": ("Embrapa Gado de Leite", ""),
    "slu": ("Swedish University of Agricultural Sciences", "SLU"),
    "ufms": ("Universidade Federal de Mato Grosso do Sul", "UFMS"),
    "ifpi": ("Instituto Federal do Piauí", "IFPI"),
    "emprel": ("Empresa Municipal de Informática", "Emprel"),
    "ita": ("Instituto Tecnológico de Aeronáutica", "ITA"),
    "unioeste": ("Universidade Estadual do Oeste do Paraná", "UNIOESTE"),
    "ifmt": ("Instituto Federal de Mato Grosso", "IFMT"),
    "fatec": ("Faculdade de Tecnologia de Bragança Paulista", "FATEC"),
    "ifsp": ("Instituto Federal de Educação, Ciência e Tecnologia de São Paulo", "IFSP"),
    "teluc": ("Télé-université, Universidade de Quebec", "TÉLUQ"),
    "sidia": ("Samsung Instituto de Desenvolvimento em Informática da Amazônia", "SIDIA"),
    "samsungoceancenter": ("Samsung Ocean Center", ""),
    # Coleta de 2016 (2026-11-12), nomes lidos nos PDFs de 2016
    "pucrio": ("Pontifícia Universidade Católica do Rio de Janeiro", "PUC-Rio"),
    "ufsj": ("Universidade Federal de São João del-Rei", "UFSJ"),
    "ufes": ("Universidade Federal do Espírito Santo", "UFES"),
    "fpftech": ("Fundação Paulo Feitoza", "FPF Tech"),
    "faculdadedecienciasmediasdeminasgerais": ("Faculdade de Ciências Médicas de Minas Gerais", ""),
    "pucsp": ("Pontifícia Universidade Católica de São Paulo", "PUC-SP"),
    "ifsc": ("Instituto Federal de Santa Catarina", "IFSC"),
}
PREFIXOS_PT = ("universidade", "instituto", "centro", "fundação", "fundacao",
               "empresa", "secretaria", "colégio", "colegio", "escola", "grupo")


def partes_inst(bruto: str) -> list[tuple[str, str, str]]:
    """'A (X) / B (Y)' -> [(chave, nome, sigla), ...]. Uma tupla por afiliacao."""
    saida = []
    bruto = BRUTOS_CORRIGIDOS.get(bruto.strip(), bruto)
    for parte in re.split(r"\s+/\s+", bruto.strip()):
        parte = parte.strip()
        if not parte:
            continue
        m = re.search(r"\(([^)]+)\)\s*$", parte)
        if m:
            sigla, nome = m.group(1).strip(), parte[: m.start()].strip(" –-")
        elif " " not in parte:  # so sigla (UFRJ, UDESC...)
            sigla, nome = parte, ""
        else:
            sigla, nome = "", parte
        chave = norm_inst(sigla or nome)
        chave = ALIASES.get(chave, chave)
        saida.append((chave, nome, sigla))
    return saida


def montar_registro(autorias: list[dict]) -> dict[str, dict]:
    """Para cada chave de instituicao escolhe o nome de exibicao canonico."""
    reg: dict[str, dict] = {}
    for au in autorias:
        for chave, nome, sigla in partes_inst(au["inst"]):
            r = reg.setdefault(chave, {"nomes": Counter(), "siglas": Counter(),
                                       "brutos": set(), "n": 0})
            if nome:
                r["nomes"][nome] += 1
            if sigla:
                r["siglas"][sigla] += 1
            r["brutos"].add(au["inst"])
            r["n"] += 1
    for chave, r in reg.items():
        if chave in NOMES_FORCADOS:
            nome, sigla = NOMES_FORCADOS[chave]
            r["sigla"], r["nome"] = sigla, nome
            r["exibicao"] = f"{nome} ({sigla})" if sigla else nome
            continue
        sigla = r["siglas"].most_common(1)[0][0] if r["siglas"] else ""
        if r["nomes"]:
            pt = [n for n in r["nomes"] if n.lower().startswith(PREFIXOS_PT)]
            pool = pt or list(r["nomes"])
            nome = max(pool, key=lambda n: (r["nomes"][n], len(n)))
        else:
            nome = ""
        r["sigla"], r["nome"] = sigla, nome
        r["exibicao"] = f"{nome} ({sigla})" if nome and sigla else (nome or sigla)
    return reg


def tok_compat(a: str, b: str) -> bool:
    if a == b:
        return True
    if len(a) == 1 or len(b) == 1:  # inicial vale como abreviacao
        return a[0] == b[0]
    return False


def meios_compat(curto: list[str], longo: list[str]) -> bool:
    """Cada nome do meio do curto deve casar, em ordem, com um do longo."""
    i = 0
    for t in curto:
        while i < len(longo) and not tok_compat(t, longo[i]):
            i += 1
        if i == len(longo):
            return False
        i += 1
    return True


# --------------------------------------------------------------------------
# Agrupamento (union-find)
# --------------------------------------------------------------------------
class UF:
    def __init__(self, n):
        self.p = list(range(n))

    def f(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def u(self, a, b):
        self.p[self.f(a)] = self.f(b)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Tratamento de nomes do SBSC")
    ap.add_argument("--anos", type=int, default=5)
    args = ap.parse_args()

    entrada = PASTA_DADOS / f"sbsc_bruto_{args.anos}anos.json"
    if not entrada.exists():
        sys.exit(f"Nao achei {entrada.name}. Rode antes o 01_coleta_bruta.py")
    bruto = json.loads(entrada.read_text(encoding="utf-8"))

    # 1) achata: uma linha por autoria
    autorias = []
    for ano, tipos in bruto["por_ano"].items():
        for tipo, artigos in tipos.items():
            for art in artigos:
                for ordem, a in enumerate(art["autores"], 1):
                    nome = limpar_nome(NOMES_CORRIGIDOS.get((art["id"], ordem), a["nome"]))
                    autorias.append(
                        {
                            "nome_bruto": a["nome"],
                            "nome": nome,
                            "tk": tokens_chave(nome),
                            "inst": a["instituicao"].strip(),
                            "ano": int(ano),
                            "tipo": tipo,
                            "artigo_id": art["id"],
                            "secao": art["secao"],
                            "ordem": ordem,
                        }
                    )

    # 1b) padroniza instituicoes (uma autoria pode ter varias afiliacoes)
    reg = montar_registro(autorias)
    for au in autorias:
        au["ikeys"] = [c for c, _, _ in partes_inst(au["inst"])]

    # 2) variantes unicas de nome (chave exata) com suas instituicoes
    variantes: dict[str, dict] = {}
    for au in autorias:
        k = " ".join(au["tk"])
        v = variantes.setdefault(k, {"tk": au["tk"], "insts": set()})
        v["insts"].update(au["ikeys"])
    chaves = list(variantes)
    uf = UF(len(chaves))
    revisao = []

    # 3) compara so dentro do bloco (1o token, ultimo token)
    blocos = defaultdict(list)
    for i, k in enumerate(chaves):
        tk = variantes[k]["tk"]
        if len(tk) >= 2:
            blocos[(tk[0], tk[-1])].append(i)
    for idxs in blocos.values():
        for i, j in combinations(idxs, 2):
            a, b = variantes[chaves[i]], variantes[chaves[j]]
            ma, mb = a["tk"][1:-1], b["tk"][1:-1]
            curto, longo = (ma, mb) if len(ma) <= len(mb) else (mb, ma)
            if not meios_compat(curto, longo):
                continue
            if curto:  # ha nomes do meio nos dois lados e eles casam
                uf.u(i, j)
            elif a["insts"] & b["insts"]:  # sem meio: exige mesma instituicao
                uf.u(i, j)
            else:
                revisao.append((chaves[i], chaves[j]))

    # 3b) decisoes manuais da revisao (dados/mesclagens_manuais.csv)
    manual = PASTA_DADOS / "mesclagens_manuais.csv"
    n_manual = 0
    if manual.exists():
        pos = {k: i for i, k in enumerate(chaves)}
        with open(manual, encoding="utf-8-sig") as f:
            for lin in csv.DictReader(f, delimiter=";"):
                a, b = lin["variante_a"].strip(), lin["variante_b"].strip()
                if a in pos and b in pos:
                    uf.u(pos[a], pos[b])
                    n_manual += 1
                else:
                    print(f"[aviso] mesclagem manual ignorada (chave nao existe): {a} ; {b}")
        # tira da lista de revisao o que ja foi decidido
        decididos = {frozenset((l["variante_a"].strip(), l["variante_b"].strip()))
                     for l in csv.DictReader(open(manual, encoding="utf-8-sig"), delimiter=";")}
        revisao = [(a, b) for a, b in revisao if frozenset((a, b)) not in decididos]

    # 4) monta pessoas
    grupo_de = {k: uf.f(i) for i, k in enumerate(chaves)}
    pessoas: dict[int, dict] = {}
    for au in autorias:
        g = grupo_de[" ".join(au["tk"])]
        p = pessoas.setdefault(
            g,
            {"variantes": set(), "insts": Counter(), "inst_ano": defaultdict(set),
             "anos": set(), "artigos": set(), "tipos": set(),
             "por_ano": defaultdict(set)},
        )
        p["variantes"].add(au["nome"])
        for k in au["ikeys"]:
            p["insts"][k] += 1
            p["inst_ano"][au["ano"]].add(k)
        p["anos"].add(au["ano"])
        p["artigos"].add(au["artigo_id"])
        p["tipos"].add(au["tipo"])
        p["por_ano"][au["ano"]].add(au["artigo_id"])

    saida = []
    for g, p in pessoas.items():
        # forma mais completa: mais palavras nao abreviadas, depois mais longa
        canon = max(
            p["variantes"],
            key=lambda n: (sum(len(t.strip(".")) > 1 for t in n.split()), len(n), n),
        )
        saida.append(
            {
                "_g": g,
                "nome": canon,
                "variantes": sorted(p["variantes"]),
                "instituicao_principal": (
                    reg[p["insts"].most_common(1)[0][0]]["exibicao"] if p["insts"] else ""),
                "instituicoes": [reg[k]["exibicao"] for k, _ in p["insts"].most_common()],
                "instituicoes_por_ano": {
                    str(a): sorted(reg[k]["exibicao"] for k in ks)
                    for a, ks in sorted(p["inst_ano"].items())},
                "anos": sorted(p["anos"]),
                "primeiro_ano": min(p["anos"]),
                "ultimo_ano": max(p["anos"]),
                "n_anos": len(p["anos"]),
                "n_artigos": len(p["artigos"]),
                "artigos_por_ano": {str(a): len(s) for a, s in sorted(p["por_ano"].items())},
                "tipos": sorted(p["tipos"]),
            }
        )
    saida.sort(key=lambda x: (-x["n_anos"], -x["n_artigos"], sem_acento(x["nome"])))
    for i, p in enumerate(saida, 1):
        p["id"] = f"A{i:04d}"
    pessoa_do_grupo = {p["_g"]: (p["id"], p["nome"]) for p in saida}
    for p in saida:
        p.pop("_g")

    # 5) grava
    base = f"{args.anos}anos"
    doc = {"origem": entrada.name, "anos": bruto["anos"], "n_autorias": len(autorias),
           "n_pessoas": len(saida), "pessoas": saida}
    (PASTA_DADOS / f"sbsc_tratado_{base}.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

    anos = sorted(bruto["anos"])
    with open(PASTA_DADOS / f"sbsc_tratado_{base}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "nome", "instituicao_principal", "instituicoes", "n_artigos",
                    "n_anos", "primeiro_ano", "ultimo_ano", *[str(a) for a in anos],
                    "variantes"])
        for p in saida:
            w.writerow([p["id"], p["nome"], p["instituicao_principal"],
                        " | ".join(p["instituicoes"]), p["n_artigos"],
                        p["n_anos"], p["primeiro_ano"], p["ultimo_ano"],
                        *[p["artigos_por_ano"].get(str(a), 0) for a in anos],
                        " | ".join(p["variantes"])])

    with open(PASTA_DADOS / f"sbsc_revisao_{base}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["variante_a", "variante_b", "motivo"])
        for a, b in revisao:
            w.writerow([a, b, "possivel mesma pessoa; sem instituicao em comum"])

    # tabela de instituicoes canonicas (para conferir o agrupamento)
    with open(PASTA_DADOS / f"sbsc_instituicoes_{base}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["instituicao_padronizada", "sigla", "n_autorias", "grafias_originais"])
        for r in sorted(reg.values(), key=lambda r: -r["n"]):
            w.writerow([r["exibicao"], r["sigla"], r["n"], " || ".join(sorted(r["brutos"]))])
    # uma linha por autoria, ja com pessoa, instituicao padronizada e trilha
    # (base do dashboard: permite filtrar por periodo e trilha)
    with open(PASTA_DADOS / f"sbsc_autorias_{base}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pessoa_id", "nome", "instituicao", "ano", "tipo", "trilha", "artigo_id"])
        for au in autorias:
            pid, pnome = pessoa_do_grupo[grupo_de[" ".join(au["tk"])]]
            w.writerow([pid, pnome, " | ".join(reg[k]["exibicao"] for k in au["ikeys"]),
                        au["ano"], au["tipo"], au["secao"], au["artigo_id"]])
    n_raw = len({au["inst"] for au in autorias})

    mult = sum(1 for p in saida if len(p["variantes"]) > 1)
    print(f"Instituicoes: {n_raw} grafias -> {len(reg)} padronizadas")
    print(f"Mesclagens manuais aplicadas: {n_manual}")
    print(f"Autorias: {len(autorias)} | Pessoas distintas: {len(saida)} | "
          f"com variantes unidas: {mult} | pares p/ revisao: {len(revisao)}")
    print(f"Saidas em: {PASTA_DADOS}")


if __name__ == "__main__":
    main()
