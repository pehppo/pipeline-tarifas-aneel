-- Camada core: dimensão de distribuidoras e fato da tarifa residencial.
-- Entrada: tabela stg_tarifas (carregada a partir de data/processed/tarifas.parquet).

-- Distribuidora = CNPJ. O nome muda com fusões e renomeações, então guardamos o mais recente.
-- "Não Informado" só é usado se não houver outro nome; a seed_nomes_corrigidos tem a palavra final.
CREATE OR REPLACE TABLE dim_distribuidora AS
WITH nomes AS (
    SELECT
        cnpj,
        distribuidora,
        ROW_NUMBER() OVER (
            PARTITION BY cnpj
            ORDER BY distribuidora = 'Não Informado', inicio_vigencia DESC, distribuidora
        ) AS rn
    FROM stg_tarifas
)
SELECT
    s.cnpj,
    COALESCE(c.nome, n.distribuidora)   AS nome_atual,
    COUNT(DISTINCT s.distribuidora)     AS qtd_nomes,
    MIN(s.inicio_vigencia)              AS primeira_vigencia,
    MAX(s.fim_vigencia)                 AS ultima_vigencia
FROM stg_tarifas s
JOIN nomes n ON n.cnpj = s.cnpj AND n.rn = 1
LEFT JOIN seed_nomes_corrigidos c ON c.cnpj = s.cnpj
GROUP BY s.cnpj, n.distribuidora, c.nome;

-- Tarifa residencial convencional (subgrupo B1), sem tributos e sem bandeiras.
-- "Tarifa de Aplicação" é o valor homologado que vai para a conta; a "Base Econômica" fica de fora.
CREATE OR REPLACE TABLE fct_tarifa_residencial AS
WITH base AS (
    SELECT
        cnpj,
        resolucao,
        inicio_vigencia,
        fim_vigencia,
        ROUND(tusd / 1000.0, 5)         AS tusd_kwh,
        ROUND(te / 1000.0, 5)           AS te_kwh,
        ROUND(tarifa_total_kwh, 5)      AS tarifa_total_kwh,
        ROW_NUMBER() OVER (
            PARTITION BY cnpj, inicio_vigencia
            ORDER BY fim_vigencia DESC, resolucao DESC
        ) AS rn
    FROM stg_tarifas
    WHERE subgrupo = 'B1'
      AND base_tarifaria = 'Tarifa de Aplicação'
      AND classe = 'Residencial'
      AND subclasse = 'Residencial'
      AND modalidade = 'Convencional'
      AND detalhe = 'Não se aplica'
      AND unidade = 'MWh'
)
SELECT cnpj, resolucao, inicio_vigencia, fim_vigencia, tusd_kwh, te_kwh, tarifa_total_kwh
FROM base
WHERE rn = 1;
