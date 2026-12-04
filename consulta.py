# consulta.py — rascunho para consultar o warehouse (não faz parte do pipeline)
import duckdb

con = duckdb.connect("data/warehouse.duckdb", read_only=True)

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