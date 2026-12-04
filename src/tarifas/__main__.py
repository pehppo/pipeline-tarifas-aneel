"""Ponto de entrada do pipeline.

    python -m tarifas              roda todas as etapas, em ordem
    python -m tarifas run          o mesmo que acima
    python -m tarifas transform    roda só uma etapa
    python -m tarifas run --forcar baixa o CSV da ANEEL de novo, mesmo que já exista
"""
import argparse
import time

import pandas as pd

from . import config
from .extract import extrair
from .load import carregar
from .quality import garantir_qualidade
from .report import gerar_relatorio
from .transform import executar as transformar_csv

ETAPAS = ["extract", "transform", "quality", "load", "report"]


def rodar_etapa(nome: str, forcar: bool = False) -> None:
    """Executa uma etapa do pipeline pelo nome."""
    bruto = config.RAW_DIR / config.RAW_FILENAME
    parquet = config.PROCESSED_DIR / "tarifas.parquet"

    if nome == "extract":
        extrair(forcar=forcar)
    elif nome == "transform":
        transformar_csv(bruto)
    elif nome == "quality":
        garantir_qualidade(pd.read_parquet(parquet))
    elif nome == "load":
        carregar(parquet)
    elif nome == "report":
        gerar_relatorio()


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m tarifas",
        description="Pipeline ETL das tarifas residenciais das distribuidoras de energia (dados abertos da ANEEL).",
    )
    parser.add_argument("etapa", nargs="?", default="run", choices=["run", *ETAPAS],
                        help="etapa a executar (padrão: run, que roda todas)")
    parser.add_argument("--forcar", action="store_true",
                        help="baixa o CSV da ANEEL de novo, mesmo que ele já exista")
    args = parser.parse_args(argv)

    etapas = ETAPAS if args.etapa == "run" else [args.etapa]
    inicio_total = time.perf_counter()

    for numero, etapa in enumerate(etapas, start=1):
        print(f"[{numero}/{len(etapas)}] {etapa}")
        inicio = time.perf_counter()
        rodar_etapa(etapa, forcar=args.forcar)
        print(f"  ok em {time.perf_counter() - inicio:.1f}s\n")

    print(f"Pipeline concluído em {time.perf_counter() - inicio_total:.1f}s")


if __name__ == "__main__":
    main()
