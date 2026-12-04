"""Testes dos modelos SQL (core e marts), rodando num DuckDB temporário com a amostra."""
CNPJ_RGE, CNPJ_CRERAL, CNPJ_ENEL_CE = "02016440000162", "89435598000155", "07047251000170"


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
