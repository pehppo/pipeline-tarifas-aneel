# exploracao/exploracao.py — primeiro contato com os dados (rascunho, não faz parte do pipeline)
# Para rodar, da raiz do projeto:  python exploracao/exploracao.py
from pathlib import Path

import pandas as pd
import requests

URL = (
    "https://dadosabertos.aneel.gov.br/dataset/5a583f3e-1646-4f67-bf0f-69db4203e89e/resource/"
    "fcf2906c-7c32-4b9b-a637-054e7a5234f4/download/tarifas-homologadas-distribuidoras-energia-eletrica.csv"
)
RAIZ = Path(__file__).resolve().parents[1]   # pasta do projeto, de onde quer que o script rode
DESTINO = RAIZ / "data" / "raw" / "tarifas.csv"

# 1. Baixa o arquivo só se ele ainda não existir
if not DESTINO.exists():
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    print("Baixando o arquivo da ANEEL (91 MB, pode levar alguns minutos)...")
    resposta = requests.get(URL, timeout=300)
    resposta.raise_for_status()          # se o site devolver erro, para aqui com a mensagem
    DESTINO.write_bytes(resposta.content)

# 2. Lê tudo como texto, para ver os valores exatamente como vieram
df = pd.read_csv(DESTINO, sep=";", dtype=str)

print("Linhas e colunas:", df.shape)
print("\nColunas:", df.columns.tolist())
print("\nPrimeira linha:\n", df.iloc[0])
print("\nAlguns valores de TUSD:", df["VlrTUSD"].head(10).tolist())
print("\nSubgrupos mais comuns:\n", df["DscSubGrupo"].value_counts().head(8))

# 3. Investigando os problemas
print("\nUnidades:\n", df["DscUnidadeTerciaria"].value_counts())

com_ponto = df.loc[df["VlrTUSD"].str.contains(".", regex=False, na=False), "VlrTUSD"]
print("\nTUSD com ponto de milhar:", com_ponto.head(5).tolist())

print("\nConversão ingênua:", pd.to_numeric(df["VlrTUSD"].head(5), errors="coerce").tolist())

print("\nPeríodo:", df["DatInicioVigencia"].min(), "até", df["DatInicioVigencia"].max())
