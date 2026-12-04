"""Testes dos conversores e do transform."""
import math
from datetime import date

import pytest

from tarifas import transform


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
