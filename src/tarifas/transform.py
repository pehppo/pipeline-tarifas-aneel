"""Transform: tipagem e limpeza do CSV bruto da ANEEL.

O arquivo vem com tudo como texto, no formato brasileiro:
decimais com vírgula, às vezes sem zero à esquerda (",00"), e CNPJ como texto.
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import config


def converter_decimal_br(valor) -> float:
    """Converte um número no formato brasileiro em float.

    "1,85" -> 1.85 | ",00" -> 0.0 | "1.234,56" -> 1234.56 | "" -> nan
    """
    if pd.isna(valor):
        return float("nan")

    texto = str(valor).strip()
    if texto == "":
        return float("nan")

    texto = texto.replace(".", "")    # 1º tira o ponto de milhar: "1.234,56" -> "1234,56"
    texto = texto.replace(",", ".")   # 2º troca a vírgula decimal: "1234,56" -> "1234.56"
    return float(texto)


def normalizar_cnpj(valor) -> str | None:
    """Mantém só os dígitos e completa com zeros à esquerda até 14 posições."""
    if pd.isna(valor):
        return None

    digitos = re.sub(r"\D", "", str(valor))
    if digitos == "":
        return None
    return digitos.zfill(14)


def ler_bruto(caminho: Path) -> pd.DataFrame:
    """Lê o CSV como texto e confere se todas as colunas esperadas vieram."""
    df = pd.read_csv(caminho, sep=";", dtype=str, encoding="utf-8", keep_default_na=False)

    faltando = set(config.SOURCE_COLUMNS) - set(df.columns)
    if faltando:
        raise ValueError(f"Colunas ausentes no arquivo de origem: {sorted(faltando)}")

    return df[config.SOURCE_COLUMNS]


def transformar(bruto: pd.DataFrame) -> pd.DataFrame:
    """Renomeia, limpa e tipa as colunas. Não altera o DataFrame recebido."""
    df = bruto.rename(columns=config.RENAME).copy()

    # 1. Tira espaços sobrando das colunas de texto
    colunas_texto = [c for c in df.columns if c not in {"tusd", "te"}]
    for coluna in colunas_texto:
        df[coluna] = df[coluna].str.strip()

    # 2. Texto -> data
    for coluna in ("data_geracao", "inicio_vigencia", "fim_vigencia"):
        df[coluna] = pd.to_datetime(df[coluna], format="%Y-%m-%d", errors="coerce").dt.date

    # 3. Os conversores da parte 1
    df["cnpj"] = df["cnpj"].map(normalizar_cnpj)
    df["tusd"] = df["tusd"].map(converter_decimal_br)
    df["te"] = df["te"].map(converter_decimal_br)

    # 4. Colunas calculadas: a ANEEL publica em R$/MWh; a conta de luz mostra R$/kWh
    df["tarifa_total"] = df["tusd"] + df["te"]
    por_mwh = df["unidade"].eq("MWh")
    df["tarifa_total_kwh"] = np.where(por_mwh, df["tarifa_total"] / 1000, np.nan)

    # 5. Remove linhas repetidas
    antes = len(df)
    df = df.drop_duplicates()
    removidas = antes - len(df)
    if removidas:
        print(f"  {removidas} linhas duplicadas removidas")

    return df.reset_index(drop=True)


def executar(caminho_bruto: Path) -> Path:
    """Lê o bruto, transforma e salva em data/processed/tarifas.parquet."""
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    df = transformar(ler_bruto(caminho_bruto))

    saida = config.PROCESSED_DIR / "tarifas.parquet"
    df.to_parquet(saida, index=False)
    print(f"  {len(df)} linhas tratadas -> {saida.name}")
    return saida


if __name__ == "__main__":
    executar(config.RAW_DIR / config.RAW_FILENAME)
