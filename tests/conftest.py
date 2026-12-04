"""Fixtures compartilhadas pelos testes: a amostra da ANEEL, o resultado do transform e um warehouse temporário.

O pytest carrega este arquivo sozinho; os testes só pedem a fixture pelo nome (ex.: def test_x(tratado)).
"""
from pathlib import Path

import duckdb
import pytest

from tarifas import config, load, transform

AMOSTRA = Path(__file__).parent / "fixtures" / "amostra_aneel.csv"


@pytest.fixture(scope="session")
def amostra():
    return AMOSTRA


@pytest.fixture(scope="session")
def bruto():
    return transform.ler_bruto(AMOSTRA)


@pytest.fixture(scope="session")
def tratado(bruto):
    return transform.transformar(bruto)


@pytest.fixture(scope="session")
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
