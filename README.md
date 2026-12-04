# Pipeline ETL: tarifas de energia residencial no Brasil

Pipeline de dados que baixa as tarifas homologadas pela **ANEEL**, trata e valida os dados, modela um pequeno *data warehouse* em **DuckDB/SQL** e gera, sozinho, um relatório com gráficos e um **app interativo**.

[![testes](https://github.com/pehppo/pipeline-tarifas-aneel/actions/workflows/testes.yml/badge.svg)](https://github.com/pehppo/pipeline-tarifas-aneel/actions/workflows/testes.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-SQL-FFF000?logo=duckdb&logoColor=black)
![Streamlit](https://img.shields.io/badge/Streamlit-app-FF4B4B?logo=streamlit&logoColor=white)

**▶ [Abrir o app interativo](https://pipeline-tarifas-aneel.streamlit.app/)** · **[Ler o relatório completo](reports/relatorio.md)**

![Destaques](reports/img/destaques.svg)

![Evolução da tarifa residencial](reports/img/evolucao_tarifa_residencial.svg)

## Principais achados

Dados da ANEEL de 03/12/2026, tarifa B1 residencial convencional, **sem impostos e sem bandeiras**. O relatório e o app se atualizam sozinhos (veja abaixo); estes números são da primeira versão:

- A tarifa mediana **mais que dobrou desde 2011**: de R$ 0,36 para R$ 0,78 por kWh (+117%).
- **2013 foi o único ano de queda** (−14%, redução da MP 579). **2015 teve o maior salto** (+30%, revisão tarifária extraordinária), que aparece também nos maiores reajustes da série, todos em 02/03/2015.
- **A rede pesa cada vez mais**: a TUSD, parte que paga a distribuição, passou de 61% para 68% da tarifa.
- Nos últimos 12 meses, **88 de 102 distribuidoras aumentaram a tarifa**, com variação mediana de +8,7%.

## Como funciona

```mermaid
flowchart LR
    A[ANEEL<br/>dados abertos<br/>CSV 91 MB] -->|extract| B[data/raw<br/>CSV + manifesto SHA-256]
    B -->|transform| C[data/processed<br/>Parquet tipado]
    C -->|quality| D{regras de<br/>qualidade}
    D -->|load| E[(DuckDB<br/>staging → core → marts)]
    E -->|report| F[reports/<br/>relatório, gráficos e CSVs]
    F --> G[app Streamlit]
```

| Etapa | O que faz |
|---|---|
| **Extract** | Download em *streaming* com novas tentativas e espera crescente. Grava um `manifest.json` com tamanho e hash SHA-256 para detectar quando a ANEEL publica dados novos. |
| **Transform** | Converte números no formato brasileiro (`",85"`, `"1.234,56"`), normaliza o CNPJ, tipa as datas e remove duplicatas. O dado bruto nunca é alterado. |
| **Quality** | Regras de nível **erro** param o pipeline (campos vazios, CNPJ inválido, vigência invertida). Regras de nível **aviso** vão para o relatório. |
| **Load** | Modelo em camadas no DuckDB: `stg_tarifas` → `dim_distribuidora` e `fct_tarifa_residencial` → marts de tarifa vigente, evolução anual e reajustes. |
| **Report** | Gera `relatorio.md`, gráficos em SVG (`charts.py`) e os CSVs que alimentam o app. Nenhum número é escrito à mão. |

## Atualização automática

Toda segunda-feira, o script [`scripts/atualizar_dados.ps1`](scripts/atualizar_dados.ps1) roda pelo Agendador de Tarefas do Windows: traz as mudanças do GitHub, roda os testes, baixa o arquivo da ANEEL e executa o pipeline. Se a ANEEL publicou dados novos, ele faz um commit em `reports/` e o app no Streamlit se atualiza sozinho. Se não, nada muda: o pipeline é idempotente, então os mesmos dados geram exatamente os mesmos arquivos.

**Por que não no GitHub Actions?** Nos servidores do GitHub, que ficam em nuvem fora do Brasil, a conexão com o portal da ANEEL termina em *connection timed out*, enquanto de uma conexão no Brasil o download funciona normalmente. É comum órgãos públicos filtrarem faixas de IP de provedores de nuvem estrangeiros por segurança. Por isso o agendamento roda numa máquina no Brasil, e o GitHub Actions fica com os testes.

Para agendar (PowerShell, na pasta do projeto):

```powershell
$acao = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$PWD\scripts\atualizar_dados.ps1`""
$quando = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 9am
$config = New-ScheduledTaskSettingsSet -StartWhenAvailable
Register-ScheduledTask -TaskName "Atualizar tarifas ANEEL" -Action $acao -Trigger $quando -Settings $config
```

## Decisões de dados

Problemas reais encontrados nos dados e como foram tratados:

- **O CNPJ é a chave, não o nome.** Fusões fazem a mesma empresa aparecer com nomes diferentes (RGE SUL → RGE; CPFL Jaguari → CPFL Santa Cruz) e a Enel SP continua registrada como "ELETROPAULO". A `dim_distribuidora` guarda o nome mais recente de cada CNPJ.
- **Distribuidora sem nome.** A ANEEL publica 2.007 linhas de um CNPJ como "Não Informado". Pelo CNPJ, é a CRERAL (Erechim/RS). A correção fica numa tabela documentada (`NOMES_CORRIGIDOS`) e uma regra de qualidade avisa se surgir outro caso.
- **Tarifa negativa nem sempre é erro.** No SCEE (geração distribuída, como painel solar), a TE negativa representa o crédito da energia injetada na rede. Por isso a regra é um aviso, não um erro.
- **Retificações.** Quando duas resoluções começam no mesmo dia, vale a de número maior, comparado como número: "Nº 1.002" vem depois de "Nº 937".
- **Reajuste de 0% não é reajuste.** Vigências que repetem o valor anterior ficam fora do mart de reajustes, para não puxar as médias para baixo.
- **Comparação justa entre anos.** A evolução usa um retrato de 1º de julho de cada ano, com a mediana (menos sensível às cooperativas pequenas, de tarifas extremas). 2010 fica fora porque o arquivo cobre só 44 distribuidoras naquele ano.

## Como rodar

```bash
git clone https://github.com/pehppo/pipeline-tarifas-aneel.git
cd pipeline-tarifas-aneel
python -m venv .venv
.venv\Scripts\activate          # no Linux/Mac: source .venv/bin/activate
pip install -e ".[app,dev]"

python -m tarifas               # roda o pipeline inteiro (na 1ª vez, baixa 91 MB da ANEEL)
pytest                          # 23 testes, com uma amostra pequena, sem internet
streamlit run app.py            # abre o app no navegador
```

Outros comandos: `python -m tarifas transform` roda uma etapa só, e `python -m tarifas run --forcar` baixa o arquivo da ANEEL de novo.

## Estrutura

```
├── src/tarifas/        uma etapa por arquivo (extract, transform, quality, load, report), charts e formatting
│                       para os gráficos, config, o comando principal (__main__) e a fonte dos gráficos
├── sql/                01_core.sql (dimensão e fato) e 02_marts.sql (tabelas de análise)
├── tests/              testes por módulo, fixtures compartilhadas (conftest) e uma amostra de 11 linhas da ANEEL
├── reports/            relatório, gráficos e CSVs gerados pelo pipeline
├── app.py              app interativo (Streamlit)
├── scripts/            atualizar_dados.ps1 (atualização semanal pelo Agendador de Tarefas)
└── exploracao/         rascunhos da análise exploratória (fora do pipeline)
```

## Limitações

- Tarifa **sem tributos** (ICMS, PIS/Cofins) **e sem bandeiras**: o valor da conta de luz é maior.
- Só o **B1 residencial convencional**; não cobre Tarifa Branca, Tarifa Social nem clientes de alta tensão.
- A ANEEL usa a sigla regulatória de cada empresa, que nem sempre é o nome comercial.

## Fonte

[Tarifas de Aplicação das Distribuidoras de Energia Elétrica](https://dadosabertos.aneel.gov.br/dataset/5a583f3e-1646-4f67-bf0f-69db4203e89e), Portal de Dados Abertos da ANEEL.

---

Feito por **Pedro Stevanato** · [LinkedIn](https://www.linkedin.com/in/pehstevanato/) · pehstevanato@gmail.com
