"""Testes da formatação no padrão brasileiro."""
from tarifas.formatting import brl, num, pct


def test_brl():
    assert brl(0.7758) == "R$ 0,78"
    assert brl(1234.5) == "R$ 1.234,50"      # ponto de milhar, vírgula decimal
    assert brl(0.78938, 4) == "R$ 0,7894"


def test_pct_sempre_mostra_o_sinal():
    assert pct(0.089) == "+8,9%"
    assert pct(-0.14, 0) == "−14%"            # sinal de menos tipográfico


def test_num_sem_sinal():
    assert num(14.0) == "14,0"
