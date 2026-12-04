"""Load: carrega o parquet tratado no DuckDB e executa os modelos SQL."""
from pathlib import Path

import duckdb

from . import config


def carregar(caminho_parquet: Path) -> Path:
    """Cria o staging a partir do parquet e roda os arquivos da pasta sql/ em ordem."""
    config.WAREHOUSE.parent.mkdir(parents=True, exist_ok=True)

    with duckdb.connect(str(config.WAREHOUSE)) as con:
        # Staging: o parquet entra como tabela, sem alteração
        con.execute(
            "CREATE OR REPLACE TABLE stg_tarifas AS SELECT * FROM read_parquet(?)",
            [str(caminho_parquet)],
        )

        # Correções manuais de nome (config.NOMES_CORRIGIDOS), usadas pela dim_distribuidora
        con.execute("CREATE OR REPLACE TABLE seed_nomes_corrigidos (cnpj VARCHAR, nome VARCHAR)")
        con.executemany("INSERT INTO seed_nomes_corrigidos VALUES (?, ?)", list(config.NOMES_CORRIGIDOS.items()))

        # Modelos SQL, em ordem alfabética: 01_..., 02_...
        for arquivo_sql in sorted(config.SQL_DIR.glob("*.sql")):
            con.execute(arquivo_sql.read_text(encoding="utf-8"))
            print(f"  executado {arquivo_sql.name}")

        # Resumo: quantas linhas ficou cada tabela
        tabelas = con.execute("SELECT table_name FROM information_schema.tables ORDER BY 1").fetchall()
        for (tabela,) in tabelas:
            linhas = con.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]
            print(f"  {tabela}: {linhas} linhas")

    return config.WAREHOUSE


if __name__ == "__main__":
    carregar(config.PROCESSED_DIR / "tarifas.parquet")
