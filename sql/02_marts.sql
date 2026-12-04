-- Marts: tabelas prontas para análise e relatório.

-- Data de referência = data em que a ANEEL gerou o arquivo (não a data de hoje).
CREATE OR REPLACE TABLE ref AS
SELECT MAX(data_geracao) AS data_ref FROM stg_tarifas;

-- "Função" que devolve a tarifa vigente de cada distribuidora em um dia qualquer.
-- Se duas vigências cobrirem o mesmo dia, vale a que começou por último.
CREATE OR REPLACE MACRO tarifa_em(dia) AS TABLE
    SELECT * EXCLUDE (rn) FROM (
        SELECT
            f.*,
            ROW_NUMBER() OVER (PARTITION BY f.cnpj ORDER BY f.inicio_vigencia DESC) AS rn
        FROM fct_tarifa_residencial f
        WHERE dia BETWEEN f.inicio_vigencia AND f.fim_vigencia
    )
    WHERE rn = 1;

-- 1) Tarifa vigente hoje, por distribuidora, com a variação em 12 meses.
CREATE OR REPLACE TABLE mart_tarifa_vigente AS
WITH hoje AS (
    SELECT * FROM tarifa_em((SELECT data_ref FROM ref))
),
ha_um_ano AS (
    SELECT cnpj, tarifa_total_kwh AS tarifa_12m_atras
    FROM tarifa_em((SELECT data_ref - INTERVAL 1 YEAR FROM ref)::DATE)
)
SELECT
    d.nome_atual                                            AS distribuidora,
    h.cnpj,
    h.inicio_vigencia,
    h.fim_vigencia,
    h.resolucao,
    h.tusd_kwh,
    h.te_kwh,
    h.tarifa_total_kwh                                      AS tarifa_kwh,
    ROUND(h.tusd_kwh / h.tarifa_total_kwh, 4)               AS participacao_tusd,
    a.tarifa_12m_atras                                      AS tarifa_kwh_12m_atras,
    ROUND(h.tarifa_total_kwh / a.tarifa_12m_atras - 1, 4)   AS variacao_12m,
    RANK() OVER (ORDER BY h.tarifa_total_kwh DESC)          AS ranking_mais_cara
FROM hoje h
JOIN dim_distribuidora d USING (cnpj)
LEFT JOIN ha_um_ano a USING (cnpj)
ORDER BY tarifa_kwh DESC, h.cnpj;   -- o CNPJ desempata: a ordem não muda de uma execução para outra

-- 2) Evolução anual: retrato das tarifas vigentes em 1º de julho de cada ano.
CREATE OR REPLACE TABLE mart_evolucao_anual AS
WITH anos AS (
    SELECT UNNEST(GENERATE_SERIES(2010, YEAR((SELECT data_ref FROM ref)))) AS ano
),
retratos AS (
    SELECT
        a.ano,
        f.cnpj,
        f.tarifa_total_kwh,
        f.tusd_kwh / f.tarifa_total_kwh AS part_tusd,
        ROW_NUMBER() OVER (PARTITION BY a.ano, f.cnpj ORDER BY f.inicio_vigencia DESC) AS rn
    FROM anos a
    JOIN fct_tarifa_residencial f
      ON MAKE_DATE(a.ano, 7, 1) BETWEEN f.inicio_vigencia AND f.fim_vigencia
)
SELECT
    ano,
    COUNT(*)                                          AS distribuidoras,
    ROUND(QUANTILE_CONT(tarifa_total_kwh, 0.25), 4)   AS p25_kwh,
    ROUND(MEDIAN(tarifa_total_kwh), 4)                AS mediana_kwh,
    ROUND(QUANTILE_CONT(tarifa_total_kwh, 0.75), 4)   AS p75_kwh,
    ROUND(MEDIAN(part_tusd), 4)                       AS mediana_part_tusd
FROM retratos
WHERE rn = 1
GROUP BY ano
ORDER BY ano;

-- 3) Reajustes: variação entre vigências consecutivas de cada distribuidora.
-- Vigências que repetem o valor anterior (ex.: Eletropaulo em 2026-01-01) não são reajuste e ficam de fora.
CREATE OR REPLACE TABLE mart_reajustes AS
WITH com_anterior AS (
    SELECT
        d.nome_atual                                AS distribuidora,
        f.cnpj,
        f.inicio_vigencia,
        f.resolucao,
        f.tarifa_total_kwh                          AS tarifa_kwh,
        LAG(f.tarifa_total_kwh) OVER w              AS tarifa_anterior_kwh
    FROM fct_tarifa_residencial f
    JOIN dim_distribuidora d USING (cnpj)
    WINDOW w AS (PARTITION BY f.cnpj ORDER BY f.inicio_vigencia)
)
SELECT
    *,
    ROUND(tarifa_kwh / tarifa_anterior_kwh - 1, 4)  AS variacao
FROM com_anterior
WHERE tarifa_anterior_kwh IS NOT NULL
  AND tarifa_kwh <> tarifa_anterior_kwh
ORDER BY cnpj, inicio_vigencia;
