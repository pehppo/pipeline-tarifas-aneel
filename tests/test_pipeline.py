"""Testes do pipeline. Rodam com uma amostra pequena (tests/fixtures), sem baixar nada da ANEEL.

    pytest            roda tudo
    pytest -v         mostra o nome de cada teste
"""
import math
from datetime import date
from pathlib import Path

import duckdb
import pytest

from tarifas import config, load, quality, transform

AMOSTRA = Path(__file__).parent / "fixtures" / "amostra_aneel.csv"
CNPJ_RGE, CNPJ_CRERAL, CNPJ_ENEL_CE = "02016440000162", "89435598000155", "07047251000170"


# ---------- Conversores ----------

@pytest.mark.parametrize("texto, esperado", [
    ("1,85", 1.85),
    (",00", 0.0),            # sem zero antes da vírgula, como a ANEEL publica
    ("1.234,56", 1234.56),   # ponto de milhar
    ("-,85", -0.85),         # negativo do SCEE
    ("  2,5 ", 2.5),         # espaços sobrando
])
def test_converter_decimal_br(texto, esperado):
    assert transform.converter_decimal_br(texto) == pytest.approx(esperado)


@pytest.mark.parametrize("vazio", ["", None])
def test_converter_decimal_br_vazio_vira_nan(vazio):
    assert math.isnan(transform.converter_decimal_br(vazio))


def test_normalizar_cnpj():
    assert transform.normalizar_cnpj("53.859.112/0001-69") == "53859112000169"
    assert transform.normalizar_cnpj("1234567000189") == "01234567000189"   # devolve o zero perdido
    assert transform.normalizar_cnpj("") is None


# ---------- Transform ----------

@pytest.fixture(scope="module")
def bruto():
    return transform.ler_bruto(AMOSTRA)


@pytest.fixture(scope="module")
def tratado(bruto):
    return transform.transformar(bruto)


def test_ler_bruto_rejeita_arquivo_sem_as_colunas(tmp_path):
    arquivo = tmp_path / "errado.csv"
    arquivo.write_text('"SigAgente";"VlrTE"\n"X";",10"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="Colunas ausentes"):
        transform.ler_bruto(arquivo)


def test_transformar_tipa_e_remove_duplicatas(bruto, tratado):
    assert len(tratado) == len(bruto) - 1                      # a linha repetida saiu
    assert isinstance(tratado.loc[0, "inicio_vigencia"], date)
    assert tratado["cnpj"].str.len().eq(14).all()


def test_transformar_converte_para_kwh_so_o_que_esta_em_mwh(tratado):
    mwh = tratado[tratado["unidade"] == "MWh"]
    kw = tratado[tratado["unidade"] == "kW"]
    assert (mwh["tarifa_total_kwh"] * 1000).round(6).tolist() == (mwh["tusd"] + mwh["te"]).round(6).tolist()
    assert kw["tarifa_total_kwh"].isna().all()


def test_transformar_nao_altera_o_bruto(bruto):
    copia = bruto.copy()
    transform.transformar(bruto)
    assert bruto.equals(copia)


# ---------- Qualidade ----------

def test_qualidade_aprova_a_amostra(tratado):
    checagens = {c.regra: c for c in quality.verificar_qualidade(tratado)}
    assert all(c.ok for c in checagens.values() if c.nivel == "erro")
    assert checagens["valores negativos só no SCEE"].ok          # o único negativo é do SCEE
    assert not checagens["um nome por CNPJ"].ok                  # RGE SUL -> RGE


def test_qualidade_para_o_pipeline_com_cnpj_invalido(tratado, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REPORTS_DIR", tmp_path)        # não sobrescreve o qualidade.json real
    ruim = tratado.copy()
    ruim.loc[0, "cnpj"] = "123"
    with pytest.raises(ValueError, match="qualidade"):
        quality.garantir_qualidade(ruim)


# ---------- SQL (warehouse temporário) ----------

@pytest.fixture(scope="module")
def con(tratado, tmp_path_factory):
    """Carrega a amostra num DuckDB temporário e roda os modelos SQL de verdade."""
    pasta = tmp_path_factory.mktemp("warehouse")
    parquet = pasta / "tarifas.parquet"
    tratado.to_parquet(parquet, index=False)

    original = config.WAREHOUSE
    config.WAREHOUSE = pasta / "warehouse.duckdb"
    try:
        load.carregar(parquet)
        conexao = duckdb.connect(str(config.WAREHOUSE), read_only=True)
        yield conexao
        conexao.close()
    finally:
        config.WAREHOUSE = original


def valor(con, sql, *params):
    return con.execute(sql, list(params)).fetchone()[0]


def test_dim_usa_o_nome_mais_recente(con):
    assert valor(con, "SELECT nome_atual FROM dim_distribuidora WHERE cnpj = ?", CNPJ_RGE) == "RGE"


def test_dim_aplica_a_correcao_de_nome(con):
    assert valor(con, "SELECT nome_atual FROM dim_distribuidora WHERE cnpj = ?", CNPJ_CRERAL) == "CRERAL"


def test_fato_fica_so_com_o_recorte_residencial(con):
    # RGE: 3 vigências; CRERAL: 1; ENEL CE: 1 (a retificação substitui a original)
    linhas = con.execute("SELECT cnpj, COUNT(*) FROM fct_tarifa_residencial GROUP BY 1 ORDER BY 1").fetchall()
    assert dict(linhas) == {CNPJ_RGE: 3, CNPJ_ENEL_CE: 1, CNPJ_CRERAL: 1}


def test_fato_usa_a_resolucao_de_numero_maior(con):
    resolucao = valor(con, "SELECT resolucao FROM fct_tarifa_residencial WHERE cnpj = ?", CNPJ_ENEL_CE)
    assert resolucao.startswith("REH Nº 1.002")                  # e não a Nº 937


def test_reajustes_ignoram_vigencia_sem_mudanca(con):
    reajustes = con.execute(
        "SELECT tarifa_anterior_kwh, tarifa_kwh FROM mart_reajustes WHERE cnpj = ?", [CNPJ_RGE]
    ).fetchall()
    assert reajustes == [(0.70, 0.76)]                           # 2026 repetiu 2025 e ficou de fora


def test_tarifa_vigente_e_ranking(con):
    vigente = con.execute(
        "SELECT distribuidora, tarifa_kwh, ranking_mais_cara FROM mart_tarifa_vigente ORDER BY ranking_mais_cara"
    ).fetchall()
    assert vigente == [("CRERAL", 1.0, 1), ("RGE", 0.76, 2), ("ENEL CE", 0.65, 3)]
