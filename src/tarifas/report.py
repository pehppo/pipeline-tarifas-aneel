"""Relatório: lê os marts no DuckDB, exporta os dados do app e monta o reports/relatorio.md.

Os gráficos ficam em charts.py e a formatação dos números em formatting.py.
"""
import json

import duckdb
import pandas as pd

from . import charts, config
from .formatting import brl, num, pct


# ---------- Dados ----------

def ler_marts():
    """Lê a data de referência e os marts usados no relatório."""
    with duckdb.connect(str(config.WAREHOUSE), read_only=True) as con:
        data_ref = con.execute("SELECT data_ref FROM ref").fetchone()[0]
        evo = con.execute("SELECT * FROM mart_evolucao_anual ORDER BY ano").df()
        vig = con.execute("SELECT * FROM mart_tarifa_vigente").df()
    return data_ref, evo, vig


def ler_historico():
    """Todas as vigências da tarifa residencial, com o nome atual de cada distribuidora."""
    with duckdb.connect(str(config.WAREHOUSE), read_only=True) as con:
        return con.execute("""
            SELECT d.nome_atual AS distribuidora, f.cnpj, f.inicio_vigencia, f.fim_vigencia,
                   f.tusd_kwh, f.te_kwh, f.tarifa_total_kwh AS tarifa_kwh
            FROM fct_tarifa_residencial f
            JOIN dim_distribuidora d USING (cnpj)
            ORDER BY d.nome_atual, f.cnpj, f.inicio_vigencia
        """).df()


def exportar_dados(data_ref, evo, vig) -> None:
    """Grava em reports/dados/ os CSVs usados pelo app e por quem quiser abrir no Excel."""
    pasta = config.REPORTS_DIR / "dados"
    pasta.mkdir(parents=True, exist_ok=True)

    # Nome de exibição: o nome de mercado das grandes (ex.: Enel SP) e o nome da ANEEL nas demais
    vig = vig.assign(nome_exibicao=vig["cnpj"].map(config.GRANDES).fillna(vig["distribuidora"]))
    historico = ler_historico()
    historico["nome_exibicao"] = historico["cnpj"].map(config.GRANDES).fillna(historico["distribuidora"])

    vig.to_csv(pasta / "tarifa_residencial_vigente.csv", index=False)
    evo.to_csv(pasta / "evolucao_anual.csv", index=False)
    historico.to_csv(pasta / "tarifas_historico.csv", index=False)
    (pasta / "metadados.json").write_text(
        json.dumps({"data_ref": f"{data_ref:%Y-%m-%d}", "fonte": config.FONTE}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def filtrar_anos_bem_cobertos(evo):
    """Descarta os anos INICIAIS com menos de 90% das distribuidoras (2010 tem só 44)."""
    bem_coberto = evo["distribuidoras"] >= 0.9 * evo["distribuidoras"].max()
    primeiro_ano = evo.loc[bem_coberto, "ano"].min()
    return evo[evo["ano"] >= primeiro_ano].reset_index(drop=True)


# ---------- Relatório ----------

def _tabela_md(df) -> str:
    """Converte distribuidora/tarifa/variação numa tabela Markdown."""
    linhas = ["| Distribuidora | Tarifa (R$/kWh) | Variação 12 meses |", "|---|---:|---:|"]
    for r in df.itertuples():
        variacao = "—" if pd.isna(r.variacao_12m) else pct(r.variacao_12m)
        linhas.append(f"| {r.distribuidora} | {brl(r.tarifa_kwh, 4)} | {variacao} |")
    return "\n".join(linhas)


def gerar_relatorio() -> None:
    """Gera os gráficos, os CSVs de apoio e o reports/relatorio.md."""
    data_ref, evo_completa, vig = ler_marts()

    # CSVs para o app interativo e para quem quiser abrir no Excel
    exportar_dados(data_ref, evo_completa, vig)

    # Números do texto
    evo = filtrar_anos_bem_cobertos(evo_completa)
    primeiro, ultimo = evo.iloc[0], evo.iloc[-1]
    crescimento = ultimo["mediana_kwh"] / primeiro["mediana_kwh"] - 1
    mediana_por_ano = evo.set_index("ano")["mediana_kwh"]
    queda_2013 = mediana_por_ano[2013] / mediana_por_ano[2012] - 1
    alta_2015 = mediana_por_ano[2015] / mediana_por_ano[2014] - 1
    variacao = vig["variacao_12m"].dropna()

    # Gráficos
    img_destaques = charts.grafico_destaques(evo, vig)
    img_evolucao = charts.grafico_evolucao(evo, data_ref)
    img_grandes = charts.grafico_grandes(vig, data_ref)
    img_variacao = charts.grafico_variacao_12m(vig, data_ref)

    # Tabelas e qualidade
    caras = vig.nlargest(5, "tarifa_kwh")
    baratas = vig.nsmallest(5, "tarifa_kwh")
    qualidade = json.loads((config.REPORTS_DIR / "qualidade.json").read_text(encoding="utf-8"))
    linhas_qualidade = "\n".join(
        f"| {c['regra']} | {c['nivel']} | {'ok' if c['ok'] else c['detalhe']} |" for c in qualidade
    )

    md = f"""# Relatório: tarifas residenciais das distribuidoras de energia

> Gerado automaticamente por `python -m tarifas`. Dados da ANEEL gerados em {data_ref:%d/%m/%Y}.
> Tarifa de Aplicação do subgrupo B1 residencial convencional, **sem tributos (ICMS, PIS/Cofins) e sem bandeiras**.

![Destaques]({img_destaques})

## Principais números

- A tarifa residencial mediana foi de **{brl(primeiro.mediana_kwh, 4)}/kWh** em {int(primeiro.ano)} para **{brl(ultimo.mediana_kwh, 4)}/kWh** em {int(ultimo.ano)} ({pct(crescimento, 0)}).
- Em 2013 a mediana caiu {num(abs(queda_2013) * 100)}% (redução da MP 579) e, em 2015, subiu {num(alta_2015 * 100)}% (revisão tarifária extraordinária).
- A participação da TUSD (uso da rede) na tarifa mediana passou de {primeiro.mediana_part_tusd * 100:.0f}% em {int(primeiro.ano)} para {ultimo.mediana_part_tusd * 100:.0f}% em {int(ultimo.ano)}.
- Nos últimos 12 meses, a variação mediana entre as {len(variacao)} distribuidoras foi de **{pct(variacao.median())}**, indo de {pct(variacao.min())} a {pct(variacao.max())}.

![Evolução da tarifa residencial]({img_evolucao})

![Grandes distribuidoras]({img_grandes})

![Variação em 12 meses]({img_variacao})

## Tarifas mais altas hoje

{_tabela_md(caras)}

## Tarifas mais baixas hoje

{_tabela_md(baratas)}

As pontas são, em geral, cooperativas e permissionárias pequenas, com mercados e custos bem diferentes das grandes concessionárias.

## Qualidade dos dados

| Regra | Nível | Resultado |
|---|---|---|
{linhas_qualidade}
"""

    (config.REPORTS_DIR / "relatorio.md").write_text(md, encoding="utf-8")
    print("  reports/relatorio.md, 4 gráficos em reports/img/ e os dados do app em reports/dados/ gerados")


if __name__ == "__main__":
    gerar_relatorio()
