"""Checagens de qualidade de dados.

Regras de nível "erro" interrompem o pipeline; as de nível "aviso" só vão para o relatório.
"""
import json
from dataclasses import asdict, dataclass

import pandas as pd

from . import config


@dataclass
class Checagem:
    regra: str
    nivel: str      # "erro" ou "aviso"
    ok: bool
    detalhe: str


def verificar_qualidade(df: pd.DataFrame) -> list[Checagem]:
    """Roda todas as regras e devolve o resultado de cada uma."""
    checagens = []

    def registrar(regra, nivel, falhas, detalhe):
        checagens.append(Checagem(regra, nivel, falhas == 0, detalhe))

    # 1. Campos que não podem faltar
    obrigatorias = ["distribuidora", "cnpj", "inicio_vigencia", "fim_vigencia", "subgrupo", "tusd", "te"]
    nulos = int(df[obrigatorias].isna().sum().sum())
    registrar("campos obrigatórios preenchidos", "erro", nulos,
              f"{nulos} valores vazios em colunas obrigatórias")

    # 2. CNPJ com 14 dígitos
    cnpj_invalido = int((df["cnpj"].str.len() != 14).sum())
    registrar("CNPJ com 14 dígitos", "erro", cnpj_invalido,
              f"{cnpj_invalido} linhas com CNPJ inválido")

    # 3. Vigência coerente
    invertida = int((df["fim_vigencia"] < df["inicio_vigencia"]).sum())
    registrar("fim da vigência depois do início", "erro", invertida,
              f"{invertida} linhas com vigência invertida")

    # 4. Valores negativos
    negativo = (df["tusd"] < 0) | (df["te"] < 0)
    scee = df["detalhe"].eq("SCEE")
    fora_scee = int((negativo & ~scee).sum())
    no_scee = int((negativo & scee).sum())
    registrar("valores negativos só no SCEE", "aviso", fora_scee,
              f"{fora_scee} linhas negativas fora do SCEE ({no_scee} no SCEE, esperadas)")

    # 5. Um nome por CNPJ
    nomes_por_cnpj = df.groupby("cnpj")["distribuidora"].nunique()
    varios_nomes = nomes_por_cnpj[nomes_por_cnpj > 1]
    exemplos = (
        df[df["cnpj"].isin(varios_nomes.index)]
        .groupby("cnpj")["distribuidora"].unique()
        .head(3)
        .map(lambda nomes: " / ".join(sorted(nomes)))
        .tolist()
    )
    detalhe = f"{len(varios_nomes)} CNPJs com mais de um nome"
    if exemplos:
        detalhe += f". Ex.: {'; '.join(exemplos)}"
    registrar("um nome por CNPJ", "aviso", len(varios_nomes), detalhe)

    # 6. Nome da distribuidora informado (as que estão em config.NOMES_CORRIGIDOS já têm correção)
    sem_nome = df["distribuidora"].str.lower().eq("não informado")
    sem_correcao = sem_nome & ~df["cnpj"].isin(config.NOMES_CORRIGIDOS)
    registrar("nome da distribuidora informado", "aviso", int(sem_correcao.sum()),
              f"{int(sem_nome.sum())} linhas com 'Não Informado'; "
              f"{int(sem_correcao.sum())} sem correção em config.NOMES_CORRIGIDOS")

    return checagens


def garantir_qualidade(df: pd.DataFrame) -> list[Checagem]:
    """Roda as regras, salva reports/qualidade.json e para o pipeline se houver erro."""
    checagens = verificar_qualidade(df)

    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    caminho = config.REPORTS_DIR / "qualidade.json"
    caminho.write_text(
        json.dumps([asdict(c) for c in checagens], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    for c in checagens:
        status = "ok" if c.ok else ("ERRO" if c.nivel == "erro" else "aviso")
        print(f"  [{status}] {c.regra}: {c.detalhe}")

    erros = [c for c in checagens if c.nivel == "erro" and not c.ok]
    if erros:
        raise ValueError(f"{len(erros)} regra(s) de qualidade falharam; veja {caminho.name}")
    return checagens


if __name__ == "__main__":
    tabela = pd.read_parquet(config.PROCESSED_DIR / "tarifas.parquet")
    garantir_qualidade(tabela)
