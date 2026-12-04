"""Testes das regras de qualidade."""
import pytest

from tarifas import config, quality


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
