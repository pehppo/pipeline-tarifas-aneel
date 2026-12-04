# exploracao/consulta.py — rascunho para consultar o warehouse (não faz parte do pipeline)
# Para rodar, da raiz do projeto, depois de python -m tarifas:  python exploracao/consulta.py
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
con = duckdb.connect(str(RAIZ / "data" / "warehouse.duckdb"), read_only=True)

print("Distribuidoras que mudaram de nome:")
print(con.sql("SELECT * FROM dim_distribuidora WHERE qtd_nomes > 1"))

print("Buscando a distribuidora de São Paulo:")
print(con.sql("""
    SELECT cnpj, nome_atual
    FROM dim_distribuidora
    WHERE nome_atual ILIKE '%paulo%'
"""))

print("Tarifas mais recentes da distribuidora de São Paulo:")
print(con.sql("""
    SELECT d.nome_atual, f.inicio_vigencia, f.fim_vigencia, f.tusd_kwh, f.te_kwh, f.tarifa_total_kwh
    FROM fct_tarifa_residencial f
    JOIN dim_distribuidora d USING (cnpj)
    WHERE d.cnpj = '61695227000193'
    ORDER BY f.inicio_vigencia DESC
    LIMIT 5
"""))

print("5 tarifas mais caras hoje:")
print(con.sql("""
    SELECT ranking_mais_cara, distribuidora, tarifa_kwh, variacao_12m
    FROM mart_tarifa_vigente ORDER BY ranking_mais_cara LIMIT 5
"""))

print("Eletropaulo hoje:")
print(con.sql("SELECT * FROM mart_tarifa_vigente WHERE cnpj = '61695227000193'"))

print("Evolução anual:")
print(con.sql("SELECT * FROM mart_evolucao_anual"))

print("Maiores reajustes da história:")
print(con.sql("""
    SELECT distribuidora, inicio_vigencia, tarifa_anterior_kwh, tarifa_kwh, variacao
    FROM mart_reajustes ORDER BY variacao DESC LIMIT 5
"""))
