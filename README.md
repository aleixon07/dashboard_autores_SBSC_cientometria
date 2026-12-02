# Painel: autores do SBSC (2016–2026)

Painel interativo que acompanha as pessoas que publicaram no Simpósio Brasileiro de Sistemas Colaborativos (SBSC) entre 2016 e 2026: entrada, retenção, intermitência e evasão por coorte, as cidades-sede e as origens institucionais. Ele é o painel descrito no artigo *"Como anda a comunidade brasileira de sistemas colaborativos? Uma análise cientométrica de recorrência de autores"* (SBSC 2027, trilha NIER).

**Acesse o painel online:** https://aleixon07.github.io/dashboard_autores_SBSC_cientometria/

Este repositório traz:

- o **painel** (`index.html`), que roda no navegador, sem instalação;
- os **dados** que ele usa (`tabelas/`), com os nomes das pessoas **substituídos por identificadores** (`pessoa_id`);
- os **scripts de coleta e de montagem dos dados** (`scripts_coleta/`), para quem quiser refazer a análise a partir dos metadados públicos da SBC OpenLib (SOL).

---

## 1. Ver o painel

### 1.1 Localmente (recomendado)

O painel lê os CSVs por HTTP, então **não abra o `index.html` com duplo clique** (o navegador bloqueia a leitura dos arquivos). Use um servidor local:

```bash
cd caminho/para/esta/pasta
python -m http.server 8000
```

Depois, abra no navegador: **http://localhost:8000/index.html**

Requisitos: Python 3 (apenas para o servidor), um navegador moderno e conexão com a internet (a página carrega a biblioteca D3 de um CDN).

### 1.2 Pelo GitHub Pages

Depois de ativado (ver seção 1.3), o painel fica no endereço do próprio repositório, por exemplo `https://<usuario>.github.io/<nome-do-repositorio>/`.

### 1.3 Como ativar o GitHub Pages

1. No GitHub, abra o repositório e vá em **Settings → Pages**.
2. Em **Build and deployment**, escolha **Source: Deploy from a branch**.
3. Em **Branch**, escolha **main** e a pasta **/ (root)**. Clique em **Save**.
4. Aguarde alguns minutos e recarregue a página de configurações: o endereço aparece no topo.

Para o Pages funcionar, o repositório precisa ser público (ou ter um plano que permita Pages privado).

---

## 2. Como usar o painel

- **Período (De / Até):** recorta os anos analisados. Os totais, os gráficos e as tabelas são recalculados.
- **Trilhas:** marque ou desmarque as seções dos artigos (Anais e Anais Estendidos). "Todas" e "Nenhuma" aplicam de uma vez.
- **Busca:** nas tabelas de autores e de coortes, filtre por identificador ou por instituição. A busca por nome não se aplica a esta versão, porque os nomes não são publicados.
- **Mapa e origens:** mostra de qual estado vem a primeira afiliação de cada autor, em um ano escolhido.
- **Seção "Como ler estes números":** explica cada indicador (entrada, retenção, intermitência, evasão confirmada, ativa, indeterminada).

Conceitos principais:

| Termo | Significado |
|---|---|
| Presença | A pessoa tem ao menos uma autoria em Anais ou Anais Estendidos na edição. |
| Entrada | Primeira edição com presença na base. |
| Coorte | Grupo que entrou na mesma edição. A coorte de 2016 é censurada à esquerda: inclui quem já publicava antes. |
| Retenção | Parte da coorte presente na edição seguinte à entrada. |
| Intermitência | Ausência entre duas presenças de quem publicou ao menos duas vezes. |
| Evasão confirmada | Três edições seguidas sem publicar, até o fim da base (última presença em 2023 ou antes). **Não prova abandono da área**: a autoria não mede participação. |

---

## 3. Estrutura do repositório

```
index.html                  página do painel
dash-shim.js                faz o painel rodar fora da plataforma de publicação (carrega os CSVs)
tabelas/
  autorias.csv              uma linha por autoria (dados do painel; ver seção 4)
  estados.csv               polígonos dos estados (para o mapa)
  sedes.csv                 cidade-sede, formato e coordenadas de cada edição
mapa_dados/
  instituicoes_uf.csv      instituição -> estado (editável)
scripts_coleta/
  01_coleta_bruta.py        coleta os metadados da SOL (rede; gera o JSON bruto)
  02_tratamento_nomes.py    normaliza e une nomes de autores (gera as tabelas tratadas)
  03_dados_dashboard.py     gera tabelas/autorias.csv a partir das tabelas tratadas
  05_mapa_dados.py          gera tabelas/estados.csv e tabelas/sedes.csv
```

---

## 4. Os dados

### 4.1 `tabelas/autorias.csv`

Uma linha por autoria (um autor em um artigo). Separador: vírgula. Codificação: UTF-8.

| Coluna | Tipo | Exemplo | Significado |
|---|---|---|---|
| `pessoa_id` | texto | `A0250` | Identificador interno da pessoa. |
| `nome` | texto | `A0250` | Nesta versão publicada, repete o `pessoa_id` (o nome real não é publicado). |
| `instituicao` | texto | `Universidade Federal do Ceará (UFC)` | Instituição da autoria. Pode haver mais de uma, separada por ` \| `. |
| `ano` | inteiro | `2026` | Ano da edição. |
| `tipo` | texto | `Anais` ou `Anais Estendidos` | Periódico do artigo na SOL. |
| `trilha` | texto | `Artigos de Pesquisa` | Seção do artigo na edição. |
| `artigo_id` | texto | `A42928` | Identificador do artigo (prefixado pelo tipo). |
| `origem` | texto | `CE` | Sigla do estado da primeira afiliação; `EXT` para instituição estrangeira; `?` quando a instituição não está no mapeamento. |

Números de referência (base de 2016–2026, para conferir que os dados estão corretos):

- 794 pessoas distintas;
- 1.418 autorias;
- 393 artigos;
- 135 instituições;
- 1.074 presenças (pessoa × edição).

### 4.2 Outras tabelas

- `estados.csv`: sigla, nome, região e a lista de pontos de cada estado.
- `sedes.csv`: para cada ano, cidade, UF, região, formato (presencial ou online) e coordenadas.
- `mapa_dados/instituicoes_uf.csv`: instituição → UF. Edite esse arquivo para corrigir uma origem.

---

## 5. Refazer os dados a partir da SOL (tutorial)

Esta seção permite reproduzir `autorias.csv` do zero. Os scripts usam **somente a biblioteca padrão do Python 3.10 ou superior**; não há `pip install`.

### 5.1 O que você precisa

- Python 3.10 ou superior (teste com `python --version`).
- Conexão com a internet (a coleta lê a SOL e o script 05 pode baixar a malha do IBGE).
- Cerca de 1 GB de espaço livre se quiser guardar o cache das páginas.

### 5.2 Organizar a pasta de trabalho

Os scripts assumem esta organização de pastas. Crie-a em algum lugar do seu computador:

```
minha_pasta/
  01_coleta_bruta.py          (copiado de scripts_coleta/)
  02_tratamento_nomes.py      (copiado de scripts_coleta/)
  dados/                      (criada pelos scripts; ver 5.4)
  dashboard/
    03_dados_dashboard.py     (copiado de scripts_coleta/)
    05_mapa_dados.py          (copiado de scripts_coleta/)
    index.html, dash-shim.js  (copiados deste repositório)
    tabelas/                  (copiada deste repositório)
    mapa_dados/               (copiada deste repositório)
```

Pelo PowerShell (Windows), a partir da pasta do repositório clonado:

```powershell
$destino = "C:\caminho\minha_pasta"
New-Item -ItemType Directory -Force "$destino\dashboard\mapa_dados", "$destino\dashboard\tabelas", "$destino\dados" | Out-Null
Copy-Item scripts_coleta\01_coleta_bruta.py, scripts_coleta\02_tratamento_nomes.py $destino
Copy-Item scripts_coleta\03_dados_dashboard.py, scripts_coleta\05_mapa_dados.py "$destino\dashboard"
Copy-Item index.html, dash-shim.js "$destino\dashboard"
Copy-Item tabelas\* "$destino\dashboard\tabelas" -Recurse -Force
Copy-Item mapa_dados\* "$destino\dashboard\mapa_dados" -Recurse -Force
```

No macOS ou Linux, use `cp` e `mkdir -p` com os mesmos caminhos.

### 5.3 Passo 1: coletar os metadados da SOL

```bash
cd minha_pasta
python 01_coleta_bruta.py --anos 11
```

- `--anos 11` cobre 2016–2026 (o artigo usa 11 anos de janela: 2016 a 2026, com nove edições realizadas).
- O script percorre os dois periódicos do SBSC (Anais e Anais Estendidos), lê cada artigo e grava `dados/sbsc_bruto_11anos.json`.
- Uma pausa entre as requisições evita sobrecarregar a SOL. As páginas baixadas ficam em cache; use `--forcar` para baixar de novo.
- Saída esperada: um JSON com o nome e a instituição de cada autor, separado por ano. **Esse arquivo contém nomes**: não o publique.

### 5.4 Passo 2: tratar e unir os nomes

```bash
python 02_tratamento_nomes.py --anos 11
```

- Normaliza nomes e instituições e une grafias do mesmo autor (regra automática).
- Gera `dados/sbsc_tratado_11anos.json` e `.csv`, `dados/sbsc_autorias_11anos.csv` e `dados/sbsc_revisao_11anos.csv`, este último com os pares duvidosos para conferência manual.
- **Opcional, mas importante:** `dados/mesclagens_manuais.csv` registra as uniões decididas à mão na revisão (separador `;`). Sem esse arquivo, o script não aplica essas uniões e os totais podem divergir dos do artigo. Crie o arquivo a partir da revisão de `sbsc_revisao_11anos.csv`.
- Saída esperada, com os dados do artigo: 794 pessoas e 1.418 autorias, após as uniões manuais.

### 5.5 Passo 3: montar `autorias.csv` do painel

```bash
cd dashboard
python 03_dados_dashboard.py --anos 11
```

- Lê `../dados/sbsc_autorias_11anos.csv` e grava `tabelas/autorias.csv`.
- Usa `mapa_dados/instituicoes_uf.csv` para a origem de cada autor e `mapa_dados/afiliacoes_manuais.csv` (opcional) para afiliações que faltam na SOL.
- Se o arquivo `afiliacoes_manuais.csv` não existir, o script continua e usa só a SOL.

### 5.6 Passo 4 (opcional): regenerar o mapa

```bash
python -I 05_mapa_dados.py
```

- Gera `tabelas/estados.csv` (a partir da malha do IBGE em `mapa_dados/ibge/malha_uf_minima.geojson`, que o próprio script indica como baixar) e `tabelas/sedes.csv`.
- Só é necessário se você mudar a malha ou as sedes. Os arquivos já estão no repositório.

### 5.7 Passo 5: conferir

Depois de gerar `tabelas/autorias.csv`, abra o painel (seção 1.1) e confira os números da seção 4.1. Se o total de pessoas for diferente de 794, verifique:

1. se a coleta do passo 1 terminou (o JSON bruto deve ter todos os anos);
2. se o `mesclagens_manuais.csv` foi aplicado no passo 2;
3. se o `--anos` é o mesmo em todos os passos.

---

## 6. Solução de problemas

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| A página abre, mas todos os números aparecem como "—" | O `index.html` foi aberto com duplo clique (`file://`). | Use o servidor local (seção 1.1). |
| Gráficos e mapa não aparecem | Sem internet, a biblioteca D3 do CDN não carrega. | Conecte-se à internet e recarregue. |
| `Address already in use` ao iniciar o servidor | A porta 8000 está ocupada. | Use outra porta, por exemplo `python -m http.server 8080`. |
| O script 03 mostra erro sobre `sbsc_autorias_11anos.csv` | O passo 2 não foi executado, ou usou outro `--anos`. | Rode o passo 2 com o mesmo ano. |
| Total de pessoas diferente de 794 | Uniões manuais não aplicadas, ou coleta incompleta. | Veja a seção 5.7. |

---

## 7. Privacidade e o que não está no repositório

- **Os nomes das pessoas não são publicados.** Cada pessoa aparece como `pessoa_id`. Os identificadores são códigos internos do projeto e não revelam o nome.
- **Instituições** são mantidas porque são afiliações públicas. Elas podem, em grupos pequenos, ajudar a identificar alguém.
- **Não estão no repositório:** o JSON bruto da coleta, o arquivo de revisão com nomes, a lista de uniões manuais, o cache das páginas da SOL e o arquivo de afiliações manuais. Os scripts 02 e 03 podem usá-los, mas não os distribuímos. Quem quiser refazer a análise precisa coletar os metadados públicos novamente (seção 5).
- **Os dados de origem** são metadados públicos da SBC OpenLib (SOL), coletados em novembro de 2026.

Se você encontrar um dado incorreto ou quiser contribuir com uma correção de afiliação, abra uma *issue* neste repositório.

---

## 8. Limitações

- A **presença** é definida como autoria, e não como comparecimento. Quem não publica pode ter participado.
- A janela começa em 2016. Veteranos anteriores a 2016 aparecem como estreantes.
- As **coortes mais recentes** têm pouco tempo de acompanhamento; suas taxas de retorno devem ser lidas com cautela.
- A **origem** é a primeira afiliação de cada autor, e não o caminho que a pessoa percorreu até o evento.
- Este painel **descreve** a participação. Ele não explica causas: para isso, veja o artigo.

---

## 9. Licença, citação e contato

- **Licença:** Creative Commons Atribuição 4.0 Internacional (CC BY 4.0). Texto completo: https://creativecommons.org/licenses/by/4.0/legalcode
- **Citação:** [a preencher após a publicação do DOI no Zenodo].
- **Contato:** email: alexandre.2021307059@aluno.iffar.edu.br | telefone: 55 99911-1399.

Este painel e os scripts foram desenvolvidos com auxílio de IA generativa (Claude, da Anthropic). As decisões de escopo, as definições e a validação dos resultados foram tomadas pelos autores.
