"""Relatório: lê os marts no DuckDB e gera gráficos (PNG) e reports/relatorio.md."""
import json
import math
from pathlib import Path

import duckdb
import matplotlib
import pandas as pd

matplotlib.use("Agg")   # gera arquivos de imagem, sem abrir janela
import matplotlib.pyplot as plt  # noqa: E402  (precisa vir depois do matplotlib.use)
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from . import config  # noqa: E402

# Paleta e tipografia do relatório
TINTA, TINTA_2, TINTA_3 = "#191919", "#666666", "#9c9c9c"   # texto principal, secundário, terciário
GRADE = "#ececec"                                            # linhas de grade
AZUL, AZUL_CLARO, AZUL_FAIXA = "#257de0", "#b6d5f8", "#e3effc"
LARANJA = "#f47230"
FONTE = "Fonte: ANEEL, Tarifas de Aplicação das Distribuidoras (dados abertos)"

# Fonte Inter incluída no projeto (src/tarifas/fontes, licença OFL): os gráficos saem idênticos
# no Windows, no Mac e no servidor do GitHub, sem depender das fontes instaladas em cada computador.
PASTA_FONTES = Path(__file__).parent / "fontes"
for arquivo_fonte in sorted(PASTA_FONTES.glob("*.otf")):
    font_manager.fontManager.addfont(str(arquivo_fonte))

plt.rcParams.update({
    "font.family": "Inter",
    "svg.fonttype": "path",        # o texto vira desenho: o SVG fica igual em qualquer computador
    "svg.hashsalt": "tarifas",     # ids internos fixos: o mesmo dado gera o mesmo arquivo
    "axes.unicode_minus": False,
})

# Algumas das maiores distribuidoras do país (seleção manual, por CNPJ) e o nome de mercado.
GRANDES = {
    "61695227000193": "Enel SP (Eletropaulo)",
    "06981180000116": "Cemig D",
    "33050071000158": "Enel RJ",
    "60444437000146": "Light",
    "04368898000106": "Copel DIS",
    "08336783000190": "Celesc",
    "15139629000194": "Coelba",
    "33050196000188": "CPFL Paulista",
    "04172213000151": "CPFL Piratininga",
    "07047251000170": "Enel CE",
    "04895728000180": "Equatorial PA",
    "06272793000184": "Equatorial MA",
    "01543032000104": "Equatorial GO",
    "02328280000197": "Elektro",
    "02016440000162": "RGE",
    "08467115000100": "CEEE Equatorial",
    "02302100000106": "EDP SP",
    "28152650000171": "EDP ES",
    "03467321000199": "Energisa MT",
    "10835932000108": "Neoenergia PE",
    "07522669000192": "Neoenergia Brasília",
}
DESTAQUE = "61695227000193"   # distribuidora destacada nos gráficos (Eletropaulo)


# ---------- Formatação no padrão brasileiro ----------

def brl(valor: float, casas: int = 2) -> str:
    """0.7758 -> 'R$ 0,78' | 1234.5 -> 'R$ 1.234,50'"""
    texto = f"R$ {valor:,.{casas}f}"   # formato americano: R$ 1,234.50
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(valor: float, casas: int = 1) -> str:
    """0.0885 -> '+8,9%'"""
    return f"{valor * 100:+.{casas}f}%".replace(".", ",").replace("-", "−")


def num(valor: float, casas: int = 1) -> str:
    """14.0 -> '14,0' (sem sinal; usado em frases como 'caiu 14,0%')"""
    return f"{valor:.{casas}f}".replace(".", ",")


# ---------- Estilo dos gráficos ----------

def _nova_figura(largura: float, altura: float, titulo: str, subtitulo: str, data_ref):
    """Cria a figura com título, subtítulo e rodapé de fonte, no padrão editorial."""
    fig = plt.figure(figsize=(largura, altura), facecolor="white")
    topo, base = 1 - 1.25 / altura, 0.7 / altura          # área do gráfico, em fração da figura
    ax = fig.add_axes([0.08, base, 0.88, topo - base])
    fig.text(0.02, 1 - 0.3 / altura, titulo, fontsize=15, fontweight="bold", color=TINTA, va="top")
    fig.text(0.02, 1 - 0.68 / altura, subtitulo, fontsize=10, color=TINTA_2, va="top")
    fig.text(0.02, 0.18 / altura, f"{FONTE} · gerados em {data_ref:%d/%m/%Y}", fontsize=8, color=TINTA_3)
    return fig, ax


def _estilizar(ax, grade: str = "y") -> None:
    """Visual limpo: sem bordas, grade clara, texto em cinza."""
    for lado in ("top", "right", "left", "bottom"):
        ax.spines[lado].set_visible(False)
    ax.tick_params(colors=TINTA_2, labelsize=9, length=0, pad=6)
    if grade:
        ax.grid(axis=grade, color=GRADE, linewidth=1)
    ax.set_axisbelow(True)


def _salvar(fig, nome: str) -> str:
    """Salva o SVG em reports/img/ e devolve o caminho relativo, para usar no markdown."""
    config.IMG_DIR.mkdir(parents=True, exist_ok=True)
    # metadata sem data: rodar de novo com os mesmos dados não altera o arquivo (nada novo no git status)
    fig.savefig(config.IMG_DIR / nome, facecolor="white", metadata={"Date": None})
    plt.close(fig)
    return f"img/{nome}"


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
    vig = vig.assign(nome_exibicao=vig["cnpj"].map(GRANDES).fillna(vig["distribuidora"]))
    historico = ler_historico()
    historico["nome_exibicao"] = historico["cnpj"].map(GRANDES).fillna(historico["distribuidora"])

    vig.to_csv(pasta / "tarifa_residencial_vigente.csv", index=False)
    evo.to_csv(pasta / "evolucao_anual.csv", index=False)
    historico.to_csv(pasta / "tarifas_historico.csv", index=False)
    (pasta / "metadados.json").write_text(
        json.dumps({"data_ref": f"{data_ref:%Y-%m-%d}", "fonte": FONTE}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def filtrar_anos_bem_cobertos(evo):
    """Descarta os anos INICIAIS com menos de 90% das distribuidoras (2010 tem só 44)."""
    bem_coberto = evo["distribuidoras"] >= 0.9 * evo["distribuidoras"].max()
    primeiro_ano = evo.loc[bem_coberto, "ano"].min()
    return evo[evo["ano"] >= primeiro_ano].reset_index(drop=True)


# ---------- Gráficos ----------

def grafico_destaques(evo, vig) -> str:
    """Faixa de 3 cartões com os números principais, para abrir o relatório."""
    primeiro, ultimo = evo.iloc[0], evo.iloc[-1]
    cartoes = [
        (pct(ultimo.mediana_kwh / primeiro.mediana_kwh - 1, 0),
         f"alta da tarifa mediana\nde {int(primeiro.ano)} a {int(ultimo.ano)}"),
        (pct(vig["variacao_12m"].dropna().median()),
         "variação mediana\nnos últimos 12 meses"),
        (f"{ultimo.mediana_part_tusd * 100:.0f}%".replace(".", ","),
         "da tarifa paga a rede\n(TUSD), não a energia"),
    ]

    fig = plt.figure(figsize=(10, 1.8), facecolor="white")
    largura, folga = 0.316, 0.026
    for i, (valor, legenda) in enumerate(cartoes):
        x = i * (largura + folga)
        fig.patches.append(FancyBboxPatch(
            (x + 0.004, 0.06), largura - 0.008, 0.88, transform=fig.transFigure,
            boxstyle="round,pad=0,rounding_size=0.022", mutation_aspect=10 / 1.8,
            facecolor="#f6f9fe", edgecolor="#dbe8f8", linewidth=1,
        ))
        fig.text(x + 0.03, 0.80, valor, fontsize=28, fontweight="bold", color=AZUL, va="top")
        fig.text(x + 0.03, 0.42, legenda, fontsize=10.5, color=TINTA_2, va="top", linespacing=1.4)
    return _salvar(fig, "destaques.svg")


def grafico_evolucao(evo, data_ref) -> str:
    """Linha da mediana com a faixa p25–p75, rótulos nas pontas e as anotações de 2013 e 2015."""
    primeiro, ultimo = evo.iloc[0], evo.iloc[-1]
    crescimento = ultimo.mediana_kwh / primeiro.mediana_kwh - 1
    fig, ax = _nova_figura(
        10, 5.4,
        f"A tarifa residencial subiu {pct(crescimento, 0).lstrip('+')} desde {int(primeiro.ano)}",
        "Tarifa B1 residencial mediana, sem impostos e sem bandeiras, em R$/kWh (retrato de 1º de julho)",
        data_ref,
    )

    ax.fill_between(evo["ano"], evo["p25_kwh"], evo["p75_kwh"], color=AZUL_FAIXA, linewidth=0)
    ax.plot(evo["ano"], evo["mediana_kwh"], color=AZUL, linewidth=2.6, solid_capstyle="round", zorder=3)
    ax.scatter(evo["ano"], evo["mediana_kwh"], s=28, color="white", edgecolor=AZUL, linewidth=1.8, zorder=4)

    # Rótulo direto na faixa, no lugar de uma legenda
    ano_faixa = evo["ano"].iloc[-4]
    p75 = float(evo.loc[evo["ano"] == ano_faixa, "p75_kwh"].iloc[0])
    ax.text(ano_faixa, p75 + 0.012, "metade central das distribuidoras", fontsize=8.5,
            color="#5b8fd0", ha="right", va="bottom")

    # Valores no começo e no fim da linha
    for linha, alinhamento, dx in ((primeiro, "right", -0.35), (ultimo, "left", 0.35)):
        ax.text(linha.ano + dx, linha.mediana_kwh, brl(linha.mediana_kwh), fontsize=11,
                fontweight="bold", color=TINTA, ha=alinhamento, va="center")

    # Anotações dos dois eventos que fogem da tendência
    mediana_por_ano = evo.set_index("ano")["mediana_kwh"]
    eventos = [
        (2013, f"{pct(mediana_por_ano[2013] / mediana_por_ano[2012] - 1, 0)} em 2013", "MP 579 reduz as tarifas", -0.075),
        (2015, f"{pct(mediana_por_ano[2015] / mediana_por_ano[2014] - 1, 0)} em 2015", "revisão extraordinária", 0.13),
    ]
    for ano, titulo, texto, deslocamento in eventos:
        y = mediana_por_ano[ano]
        ax.annotate("", xy=(ano, y), xytext=(ano, y + deslocamento),
                    arrowprops=dict(arrowstyle="-", color=TINTA_3, linewidth=0.8, shrinkA=0, shrinkB=6))
        va = "top" if deslocamento < 0 else "bottom"
        ax.text(ano, y + deslocamento, f"{titulo}\n", fontsize=9.5, fontweight="bold",
                color=TINTA, ha="center", va=va, linespacing=1.35)
        ax.text(ano, y + deslocamento, f"\n{texto}", fontsize=9, color=TINTA_2,
                ha="center", va=va, linespacing=1.35)

    ax.set_xlim(evo["ano"].min() - 1.6, evo["ano"].max() + 1.6)
    ax.set_ylim(0.1, float(evo["p75_kwh"].max()) + 0.08)
    ax.set_xticks([a for a in evo["ano"] if a % 2 == 0])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: brl(v)))
    _estilizar(ax)
    return _salvar(fig, "evolucao_tarifa_residencial.svg")


def grafico_grandes(vig, data_ref) -> str:
    """Barras horizontais das grandes distribuidoras, com a Eletropaulo e a mediana nacional destacadas."""
    df = vig[vig["cnpj"].isin(GRANDES)].copy()
    df["nome"] = df["cnpj"].map(GRANDES)
    df = df.sort_values("tarifa_kwh").reset_index(drop=True)
    mediana_brasil = vig["tarifa_kwh"].median()

    fig, ax = _nova_figura(
        10, 7.6,
        "Quanto custa o kWh nas grandes distribuidoras",
        f"Tarifa B1 residencial vigente, sem impostos, em R$/kWh. Linha: mediana das {len(vig)} distribuidoras do país",
        data_ref,
    )
    pos = ax.get_position()
    ax.set_position([0.22, pos.y0, 0.72, pos.height])

    cores = [AZUL if c == DESTAQUE else AZUL_CLARO for c in df["cnpj"]]
    ax.barh(df["nome"], df["tarifa_kwh"], color=cores, height=0.62)
    for y, (valor, cnpj) in enumerate(zip(df["tarifa_kwh"], df["cnpj"])):
        destaque = cnpj == DESTAQUE
        ax.text(valor + 0.012, y, brl(valor), va="center", fontsize=9.5, zorder=5,
                color=TINTA if destaque else TINTA_2, fontweight="bold" if destaque else "normal",
                bbox=dict(facecolor="white", edgecolor="none", pad=1.5))

    ax.axvline(mediana_brasil, color=LARANJA, linewidth=1.6, linestyle=(0, (3, 2)), zorder=4)
    ax.text(mediana_brasil, len(df) - 0.1, f"mediana Brasil {brl(mediana_brasil)}", fontsize=9,
            color=LARANJA, fontweight="bold", ha="center", va="bottom", zorder=5,
            bbox=dict(facecolor="white", edgecolor="none", pad=2))

    for rotulo in ax.get_yticklabels():
        if rotulo.get_text() == GRANDES[DESTAQUE]:
            rotulo.set_color(TINTA)
            rotulo.set_fontweight("bold")

    ax.set_xlim(0, df["tarifa_kwh"].max() * 1.12)
    ax.set_ylim(-0.7, len(df) + 0.5)
    ax.set_xticks([])
    _estilizar(ax, grade=None)
    ax.tick_params(axis="y", labelsize=10, colors=TINTA_2)
    _arredondar_barras(ax, raio_pt=3)   # por último, depois dos limites definidos
    return _salvar(fig, "tarifa_grandes_distribuidoras.svg")


def grafico_variacao_12m(vig, data_ref) -> str:
    """Histograma do reajuste em 12 meses: reduções e aumentos em tons diferentes, com a mediana."""
    variacao = vig["variacao_12m"].dropna() * 100
    mediana = variacao.median()
    reduziram, aumentaram = int((variacao < 0).sum()), int((variacao > 0).sum())

    fig, ax = _nova_figura(
        10, 4.8,
        f"{aumentaram} de {len(variacao)} distribuidoras aumentaram a tarifa em 12 meses",
        "Quantidade de distribuidoras por faixa de variação da tarifa residencial (faixas de 5 pontos)",
        data_ref,
    )
    # Faixas de 5 pontos cobrindo do menor ao maior valor, seja qual for o ano dos dados
    inicio = 5 * math.floor(variacao.min() / 5)
    fim = 5 * math.ceil(variacao.max() / 5) + 5
    faixas = list(range(inicio, fim, 5))
    _, _, barras = ax.hist(variacao, bins=faixas, color=AZUL, rwidth=0.86)
    for barra in barras:
        if barra.get_x() < 0:
            barra.set_facecolor(AZUL_CLARO)

    topo = ax.get_ylim()[1] * 1.22
    ax.set_ylim(0, topo)
    ax.axvline(mediana, color=TINTA, linewidth=1.2, zorder=4)
    ax.text(mediana + 1, topo * 0.97, f"mediana {pct(mediana / 100)}", fontsize=10,
            fontweight="bold", color=TINTA, va="top")
    # Contagens escritas em cada lado do zero (posição relativa ao eixo, não a valores fixos)
    ax.text(0.2, 0.55, f"{reduziram} reduziram", transform=ax.transAxes, fontsize=10,
            color="#5b8fd0", ha="center")
    ax.text(0.88, 0.55, f"{aumentaram} aumentaram", transform=ax.transAxes, fontsize=10,
            color=AZUL, ha="center", fontweight="bold")

    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:+.0f}%".replace("-", "−") if v else "0%"))
    ax.set_xlim(inicio - 2, fim + 2)
    ax.set_ylabel("distribuidoras", color=TINTA_2, fontsize=9)
    _estilizar(ax)
    _arredondar_barras(ax, raio_pt=3)   # por último, depois dos limites definidos
    return _salvar(fig, "variacao_12_meses.svg")


def _arredondar_barras(ax, raio_pt: float) -> None:
    """Troca as barras retas por barras com cantos arredondados (raio em pontos, 1 pt = 1/72 pol.).

    O raio é medido em pontos, e não em pixels, para não depender da resolução (DPI) de cada computador:
    o mesmo dado gera o mesmo arquivo na sua máquina e no servidor do GitHub.
    """
    ax.figure.canvas.draw()   # garante que os limites dos eixos já estão calculados
    (x0, y0), (x1, y1) = ax.transData.transform([(0, 0), (1, 1)])
    pt_por_px = 72 / ax.figure.dpi
    x_por_pt = 1 / (abs(x1 - x0) * pt_por_px)
    y_por_pt = 1 / (abs(y1 - y0) * pt_por_px)
    for barra in list(ax.patches):
        if not isinstance(barra, Rectangle) or barra.get_width() == 0 or barra.get_height() == 0:
            continue
        x, y, w, h = barra.get_x(), barra.get_y(), barra.get_width(), barra.get_height()
        raio = round(min(raio_pt * x_por_pt, abs(w) / 2, abs(h) / 2 * x_por_pt / y_por_pt), 6)
        arredondada = FancyBboxPatch(
            (x, y), w, h, boxstyle=f"round,pad=0,rounding_size={raio}",
            mutation_aspect=round(y_por_pt / x_por_pt, 6),
            facecolor=barra.get_facecolor(), edgecolor="none", zorder=barra.get_zorder(),
        )
        barra.remove()
        ax.add_patch(arredondada)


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
    img_destaques = grafico_destaques(evo, vig)
    img_evolucao = grafico_evolucao(evo, data_ref)
    img_grandes = grafico_grandes(vig, data_ref)
    img_variacao = grafico_variacao_12m(vig, data_ref)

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
