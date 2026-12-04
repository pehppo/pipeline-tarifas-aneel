"""App interativo das tarifas residenciais de energia (Streamlit).

Lê só os arquivos de reports/dados/, gerados por `python -m tarifas run`.
Para abrir no navegador:  streamlit run app.py
"""
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DADOS = Path(__file__).parent / "reports" / "dados"
AZUL, AZUL_CLARO, LARANJA = "#257de0", "#b6d5f8", "#f47230"
PADRAO = "61695227000193"   # distribuidora que aparece selecionada ao abrir (Eletropaulo)


# ---------- Formatação no padrão brasileiro ----------

def brl(valor: float, casas: int = 2) -> str:
    texto = f"R$ {valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(valor: float, casas: int = 1) -> str:
    return f"{valor * 100:+.{casas}f}%".replace(".", ",").replace("-", "−")


# Rótulos de eixo no padrão brasileiro: 0.8 -> "0,80" (expressão do Vega, que desenha os gráficos)
EIXO_BRL = "replace(format(datum.value, '.2f'), '.', ',')"


# ---------- Dados ----------

ARQUIVOS = ["tarifa_residencial_vigente.csv", "evolucao_anual.csv", "tarifas_historico.csv", "metadados.json"]


def versao_dos_dados() -> tuple:
    """Data de modificação de cada arquivo. Muda quando um push traz dados novos."""
    return tuple((DADOS / nome).stat().st_mtime_ns for nome in ARQUIVOS)


@st.cache_data
def carregar_dados(versao: tuple):
    """Lê os CSVs uma vez só e guarda em cache entre as interações.

    O parâmetro `versao` não é usado na função: ele existe para o cache saber quando os arquivos
    mudaram. Versão nova = cache novo = dados novos na tela, sem reiniciar o app.
    """
    vig = pd.read_csv(DADOS / "tarifa_residencial_vigente.csv", dtype={"cnpj": str})
    evo = pd.read_csv(DADOS / "evolucao_anual.csv")
    hist = pd.read_csv(DADOS / "tarifas_historico.csv", dtype={"cnpj": str},
                       parse_dates=["inicio_vigencia", "fim_vigencia"])
    meta = json.loads((DADOS / "metadados.json").read_text(encoding="utf-8"))
    return vig, evo, hist, meta


vig, evo, hist, meta = carregar_dados(versao_dos_dados())
data_ref = pd.Timestamp(meta["data_ref"])
mediana_brasil = vig["tarifa_kwh"].median()

# ---------- Página ----------

st.set_page_config(page_title="Tarifas de energia residencial", page_icon="⚡", layout="wide")

st.title("Tarifas de energia residencial no Brasil")
st.caption(
    f"Tarifa B1 residencial convencional, sem impostos e sem bandeiras · {meta['fonte']} · "
    f"dados gerados em {data_ref:%d/%m/%Y}"
)

opcoes = vig.sort_values("nome_exibicao")
indice_padrao = int((opcoes["cnpj"] == PADRAO).values.argmax())
cnpj = st.selectbox(
    "Escolha a distribuidora",
    options=opcoes["cnpj"],
    index=indice_padrao,
    format_func=lambda c: opcoes.loc[opcoes["cnpj"] == c, "nome_exibicao"].iloc[0],
)
atual = vig.loc[vig["cnpj"] == cnpj].iloc[0]
nome = atual["nome_exibicao"]

# Indicadores da distribuidora escolhida
c1, c2, c3, c4 = st.columns(4)
c1.metric("Tarifa hoje (R$/kWh)", brl(atual["tarifa_kwh"], 4),
          # o Streamlit decide a seta pelo sinal "-" comum, então aqui não trocamos pelo "−" tipográfico
          f"{pct(atual['tarifa_kwh'] / mediana_brasil - 1).replace('−', '-')} vs. mediana Brasil",
          delta_color="inverse")
if pd.notna(atual["variacao_12m"]):
    c2.metric("Variação em 12 meses", pct(atual["variacao_12m"]))
else:
    c2.metric("Variação em 12 meses", "—")
c3.metric("Posição no ranking", f"{int(atual['ranking_mais_cara'])}º de {len(vig)}",
          help="1º = tarifa mais cara do país")
c4.metric("Parte que paga a rede (TUSD)", f"{atual['participacao_tusd'] * 100:.0f}%".replace(".", ","),
          help="O resto da tarifa (TE) paga a energia em si")

# ---------- Histórico ----------

st.subheader(f"Como a tarifa da {nome} evoluiu")

serie = hist.loc[hist["cnpj"] == cnpj, ["inicio_vigencia", "fim_vigencia", "tarifa_kwh"]].copy()
# Para desenhar em degraus: um ponto no início de cada vigência e um no fim da última
ultimo = serie.iloc[[-1]].assign(inicio_vigencia=min(serie["fim_vigencia"].iloc[-1], data_ref))
degraus = pd.concat([serie, ultimo], ignore_index=True).rename(columns={"inicio_vigencia": "data"})
degraus["serie"] = nome
degraus["tarifa_txt"] = degraus["tarifa_kwh"].map(lambda v: brl(v, 4))

anos = evo[evo["distribuidoras"] >= 0.9 * evo["distribuidoras"].max()]
mediana = pd.DataFrame({
    "data": pd.to_datetime(anos["ano"].astype(str) + "-07-01"),
    "tarifa_kwh": anos["mediana_kwh"],
    "serie": "Mediana do Brasil (1º de julho)",
    "ano": anos["ano"],
})
mediana["tarifa_txt"] = mediana["tarifa_kwh"].map(lambda v: brl(v, 4))
mediana = mediana[mediana["data"] >= degraus["data"].min()]

cores = alt.Scale(domain=[nome, "Mediana do Brasil (1º de julho)"], range=[AZUL, LARANJA])
eixo_y = alt.Y("tarifa_kwh:Q", title="R$/kWh", axis=alt.Axis(labelExpr=EIXO_BRL))
linha = alt.Chart(degraus).mark_line(interpolate="step-after", strokeWidth=2.5).encode(
    x=alt.X("data:T", title=None),
    y=eixo_y,
    color=alt.Color("serie:N", scale=cores, legend=alt.Legend(orient="top", title=None, labelLimit=0)),
    tooltip=[alt.Tooltip("data:T", title="Início da vigência", format="%d/%m/%Y"),
             alt.Tooltip("tarifa_txt:N", title="Tarifa")],
)
pontos = alt.Chart(mediana).mark_line(strokeDash=[4, 3], point=True, strokeWidth=1.5).encode(
    x="data:T", y=eixo_y,
    color=alt.Color("serie:N", scale=cores),
    tooltip=[alt.Tooltip("ano:O", title="Ano"),
             alt.Tooltip("tarifa_txt:N", title="Mediana do Brasil")],
)
st.altair_chart((linha + pontos).properties(height=360), width="stretch")

# ---------- Comparação com o país ----------

st.subheader("Onde ela fica entre as distribuidoras do país")

comparacao = vig.assign(
    destaque=vig["cnpj"].eq(cnpj).map({True: nome, False: "Demais distribuidoras"}),
    # Espalha os pontos na vertical para não ficarem um em cima do outro (sempre na mesma posição)
    espalhamento=(vig["ranking_mais_cara"] * 0.618) % 1,
    tarifa_txt=vig["tarifa_kwh"].map(lambda v: brl(v, 4)),
)
cores_pontos = alt.Scale(domain=[nome, "Demais distribuidoras"], range=[AZUL, AZUL_CLARO])
dispersao = alt.Chart(comparacao).mark_circle(opacity=0.85).encode(
    x=alt.X("tarifa_kwh:Q", title="Tarifa hoje (R$/kWh)", axis=alt.Axis(labelExpr=EIXO_BRL),
            scale=alt.Scale(zero=False)),
    y=alt.Y("espalhamento:Q", title=None, axis=None, scale=alt.Scale(domain=[-0.3, 1.3])),
    size=alt.condition(alt.datum.destaque == nome, alt.value(260), alt.value(70)),
    color=alt.Color("destaque:N", scale=cores_pontos, legend=alt.Legend(orient="top", title=None)),
    tooltip=[alt.Tooltip("nome_exibicao:N", title="Distribuidora"),
             alt.Tooltip("tarifa_txt:N", title="Tarifa"),
             alt.Tooltip("ranking_mais_cara:Q", title="Ranking")],
)
regra = alt.Chart(pd.DataFrame({"x": [mediana_brasil]})).mark_rule(
    color=LARANJA, strokeDash=[4, 3], strokeWidth=1.5).encode(x="x:Q")
st.altair_chart((dispersao + regra).properties(height=200), width="stretch")
st.caption(f"Linha laranja: mediana do Brasil, {brl(mediana_brasil, 4)}/kWh. Passe o mouse sobre os pontos.")

# ---------- Tabela ----------

st.subheader("Ranking completo")
tabela = vig.sort_values("ranking_mais_cara")[
    ["ranking_mais_cara", "nome_exibicao", "tarifa_kwh", "variacao_12m", "participacao_tusd", "inicio_vigencia"]
].assign(
    participacao_tusd=lambda d: d["participacao_tusd"] * 100,
    variacao_12m=lambda d: d["variacao_12m"].round(3),   # 0.0574 -> 0.057, exibido como 5,7%
)
st.dataframe(
    tabela,
    hide_index=True,
    width="stretch",
    column_config={
        "ranking_mais_cara": st.column_config.NumberColumn("Ranking", format="%dº"),
        "nome_exibicao": "Distribuidora",
        "tarifa_kwh": st.column_config.NumberColumn("Tarifa (R$/kWh)", format="localized"),
        "variacao_12m": st.column_config.NumberColumn("Variação 12 meses", format="percent"),
        "participacao_tusd": st.column_config.ProgressColumn("Parte da rede (TUSD)", format="%.0f%%",
                                                             min_value=0, max_value=100),
        "inicio_vigencia": st.column_config.DateColumn("Vigente desde", format="DD/MM/YYYY"),
    },
)

st.divider()
st.caption(
    "Projeto de portfólio de Pedro Stevanato · pipeline ETL em Python, pandas, DuckDB e SQL · "
    "[código no GitHub](https://github.com/pehppo/pipeline-tarifas-aneel)"
)
