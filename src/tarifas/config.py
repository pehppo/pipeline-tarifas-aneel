"""Caminhos e parâmetros do pipeline — tudo que é configurável fica aqui."""
from pathlib import Path

# parents[2] sobe: config.py -> tarifas/ -> src/ -> raiz do projeto
ROOT = Path(__file__).resolve().parents[2]

# Dados (fora do Git)
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
WAREHOUSE = DATA_DIR / "warehouse.duckdb"

# Modelos SQL e saídas do pipeline (no Git)
SQL_DIR = ROOT / "sql"
REPORTS_DIR = ROOT / "reports"
IMG_DIR = REPORTS_DIR / "img"

# Fonte: "Tarifas de Aplicação das Distribuidoras de Energia Elétrica" — Portal de Dados Abertos da ANEEL
CSV_URL = (
    "https://dadosabertos.aneel.gov.br/dataset/5a583f3e-1646-4f67-bf0f-69db4203e89e/resource/"
    "fcf2906c-7c32-4b9b-a637-054e7a5234f4/download/tarifas-homologadas-distribuidoras-energia-eletrica.csv"
)
RAW_FILENAME = "tarifas.csv"

# Colunas esperadas no CSV de origem (conferidas antes de qualquer transformação)
SOURCE_COLUMNS = [
    "DatGeracaoConjuntoDados", "DscREH", "SigAgente", "NumCNPJDistribuidora",
    "DatInicioVigencia", "DatFimVigencia", "DscBaseTarifaria", "DscSubGrupo",
    "DscModalidadeTarifaria", "DscClasse", "DscSubClasse", "DscDetalhe",
    "NomPostoTarifario", "DscUnidadeTerciaria", "SigAgenteAcessante", "VlrTUSD", "VlrTE",
]

# Nomes padronizados (snake_case) usados daqui em diante
RENAME = {
    "DatGeracaoConjuntoDados": "data_geracao",
    "DscREH": "resolucao",
    "SigAgente": "distribuidora",
    "NumCNPJDistribuidora": "cnpj",
    "DatInicioVigencia": "inicio_vigencia",
    "DatFimVigencia": "fim_vigencia",
    "DscBaseTarifaria": "base_tarifaria",
    "DscSubGrupo": "subgrupo",
    "DscModalidadeTarifaria": "modalidade",
    "DscClasse": "classe",
    "DscSubClasse": "subclasse",
    "DscDetalhe": "detalhe",
    "NomPostoTarifario": "posto_tarifario",
    "DscUnidadeTerciaria": "unidade",
    "SigAgenteAcessante": "agente_acessante",
    "VlrTUSD": "tusd",
    "VlrTE": "te",
}

# Correções manuais de nome, por CNPJ. A ANEEL publica estas distribuidoras sem nome ("Não Informado").
# O nome foi conferido pelo CNPJ no cadastro da Receita Federal.
NOMES_CORRIGIDOS = {
    "89435598000155": "CRERAL",   # Cooperativa Regional de Eletrificação Rural do Alto Uruguai (Erechim/RS)
}

# Texto da fonte dos dados, usado nos gráficos e no app
FONTE = "Fonte: ANEEL, Tarifas de Aplicação das Distribuidoras (dados abertos)"

# Algumas das maiores distribuidoras do país (seleção manual, por CNPJ) e o nome de mercado.
GRANDES = {
    "61695227000193": "Enel SP (Eletropaulo)",
    "06981180000116": "Cemig D",
    "33050071000158": "Enel RJ",
    "60444437000146": "Light",
    "04368898000106": "Copel DIS",
    "08336783000190": "Celesc",
    "15139629000194": "Coelba",
    "33050196000188": "CPFL Paulista",
    "04172213000151": "CPFL Piratininga",
    "07047251000170": "Enel CE",
    "04895728000180": "Equatorial PA",
    "06272793000184": "Equatorial MA",
    "01543032000104": "Equatorial GO",
    "02328280000197": "Elektro",
    "02016440000162": "RGE",
    "08467115000100": "CEEE Equatorial",
    "02302100000106": "EDP SP",
    "28152650000171": "EDP ES",
    "03467321000199": "Energisa MT",
    "10835932000108": "Neoenergia PE",
    "07522669000192": "Neoenergia Brasília",
}
DESTAQUE = "61695227000193"   # distribuidora destacada nos gráficos (Eletropaulo)
