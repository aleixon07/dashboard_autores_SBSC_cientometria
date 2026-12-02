#!/usr/bin/env python3
"""
SCRIPT 5 - Dados do mapa de sedes do dashboard.

Gera em dashboard/tabelas/:
  - estados.csv : os 27 estados do Brasil (um anel por linha) com sigla, nome e regiao,
                  a partir de mapa_dados/ibge/malha_uf_minima.geojson
                  (IBGE, API de malhas, qualidade "minima")
  - sedes.csv   : cidade-sede de cada edicao do SBSC, conforme o texto de apresentacao
                  dos Anais no SOL (sol.sbc.org.br)

Uso: py -I dashboard/05_mapa_dados.py
"""
import csv
import json
from pathlib import Path

PASTA = Path(__file__).resolve().parent
ORIGEM = PASTA / "mapa_dados" / "ibge" / "malha_uf_minima.geojson"
SAIDA = PASTA / "tabelas"
TOLERANCIA = 0.02  # graus (~2 km): simplificacao Douglas-Peucker

# codigo IBGE da UF -> (sigla, nome). O 1o digito do codigo e a regiao.
UF = {
    "11": ("RO", "Rondônia"), "12": ("AC", "Acre"), "13": ("AM", "Amazonas"),
    "14": ("RR", "Roraima"), "15": ("PA", "Pará"), "16": ("AP", "Amapá"),
    "17": ("TO", "Tocantins"), "21": ("MA", "Maranhão"), "22": ("PI", "Piauí"),
    "23": ("CE", "Ceará"), "24": ("RN", "Rio Grande do Norte"), "25": ("PB", "Paraíba"),
    "26": ("PE", "Pernambuco"), "27": ("AL", "Alagoas"), "28": ("SE", "Sergipe"),
    "29": ("BA", "Bahia"), "31": ("MG", "Minas Gerais"), "32": ("ES", "Espírito Santo"),
    "33": ("RJ", "Rio de Janeiro"), "35": ("SP", "São Paulo"), "41": ("PR", "Paraná"),
    "42": ("SC", "Santa Catarina"), "43": ("RS", "Rio Grande do Sul"),
    "50": ("MS", "Mato Grosso do Sul"), "51": ("MT", "Mato Grosso"),
    "52": ("GO", "Goiás"), "53": ("DF", "Distrito Federal"),
}
REGIAO = {"1": "Norte", "2": "Nordeste", "3": "Sudeste", "4": "Sul", "5": "Centro-Oeste"}

# Sedes: (ano, cidade, uf, regiao, formato, lat, lon). Fonte: texto de apresentacao
# de cada edicao no SOL. Online nao tem coordenadas.
SEDES = [
    # 2016: o texto dos Anais do SBSC no SOL diz "Belem", mas o site do CSBC 2016 e os Anais do CSBC no SOL
    # (issue 143) indicam Porto Alegre (PUCRS), de 4 a 7 de julho. Adotado Porto Alegre.
    (2016, "Porto Alegre", "RS", "Sul", "Presencial", -30.0346, -51.2177),
    (2017, "São Paulo", "SP", "Sudeste", "Presencial", -23.5505, -46.6333),
    (2019, "Rio de Janeiro", "RJ", "Sudeste", "Presencial", -22.9068, -43.1729),
    (2021, "Online", "", "Online", "Online", None, None),
    (2022, "Online", "", "Online", "Online", None, None),
    (2023, "Rio de Janeiro", "RJ", "Sudeste", "Presencial", -22.9068, -43.1729),
    (2024, "Salvador", "BA", "Nordeste", "Presencial", -12.9777, -38.5016),
    (2025, "Manaus", "AM", "Norte", "Presencial", -3.1190, -60.0217),
    (2026, "Porto Alegre", "RS", "Sul", "Presencial", -30.0346, -51.2177),
]


def simplifica(pts, tol):
    """Douglas-Peucker iterativo."""
    if len(pts) < 5:
        return pts
    manter = [False] * len(pts)
    manter[0] = manter[-1] = True
    pilha = [(0, len(pts) - 1)]
    while pilha:
        a, b = pilha.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1
        n2 = dx * dx + dy * dy
        melhor, idx = 0.0, None
        for i in range(a + 1, b):
            px, py = pts[i]
            if n2 == 0:
                d = ((px - x1) ** 2 + (py - y1) ** 2) ** 0.5
            else:
                t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / n2))
                d = ((px - (x1 + t * dx)) ** 2 + (py - (y1 + t * dy)) ** 2) ** 0.5
            if d > melhor:
                melhor, idx = d, i
        if idx is not None and melhor > tol:
            manter[idx] = True
            pilha += [(a, idx), (idx, b)]
    return [p for p, m in zip(pts, manter) if m]


def main() -> None:
    SAIDA.mkdir(exist_ok=True)
    geo = json.loads(ORIGEM.read_text(encoding="utf-8"))
    linhas = []
    for f in geo["features"]:
        cod = f["properties"]["codarea"]
        sigla, nome = UF[cod]
        g = f["geometry"]
        poligonos = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for pol in poligonos:
            ext = [tuple(p[:2]) for p in pol[0]]  # so o anel externo
            ext = simplifica(ext, TOLERANCIA)
            if len(ext) < 4:
                continue
            linhas.append({
                "uf": sigla, "nome": nome, "regiao": REGIAO[cod[0]],
                "pontos": " ".join(f"{x:.2f},{y:.2f}" for x, y in ext),
            })
    with open(SAIDA / "estados.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["uf", "nome", "regiao", "pontos"])
        w.writeheader()
        w.writerows(linhas)
    print(f"estados.csv: {len(linhas)} aneis, {len({l['uf'] for l in linhas})} estados")

    with open(SAIDA / "sedes.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["ano", "cidade", "uf", "regiao", "formato", "lat", "lon"])
        for s in SEDES:
            w.writerow(["" if v is None else v for v in s])
    print(f"sedes.csv: {len(SEDES)} edicoes")


if __name__ == "__main__":
    main()
