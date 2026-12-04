# Relatório: tarifas residenciais das distribuidoras de energia

> Gerado automaticamente por `python -m tarifas`. Dados da ANEEL gerados em 03/12/2026.
> Tarifa de Aplicação do subgrupo B1 residencial convencional, **sem tributos (ICMS, PIS/Cofins) e sem bandeiras**.

![Destaques](img/destaques.svg)

## Principais números

- A tarifa residencial mediana foi de **R$ 0,3579/kWh** em 2011 para **R$ 0,7758/kWh** em 2026 (+117%).
- Em 2013 a mediana caiu 14,0% (redução da MP 579) e, em 2015, subiu 30,4% (revisão tarifária extraordinária).
- A participação da TUSD (uso da rede) na tarifa mediana passou de 61% em 2011 para 68% em 2026.
- Nos últimos 12 meses, a variação mediana entre as 102 distribuidoras foi de **+8,7%**, indo de −47,5% a +39,7%.

![Evolução da tarifa residencial](img/evolucao_tarifa_residencial.svg)

![Grandes distribuidoras](img/tarifa_grandes_distribuidoras.svg)

![Variação em 12 meses](img/variacao_12_meses.svg)

## Tarifas mais altas hoje

| Distribuidora | Tarifa (R$/kWh) | Variação 12 meses |
|---|---:|---:|
| CERES | R$ 1,5692 | +5,7% |
| CERCI | R$ 1,5009 | +8,5% |
| COOPERNORTE | R$ 1,3711 | +32,7% |
| CERTREL | R$ 1,2242 | +8,6% |
| CEDRAP | R$ 1,2191 | +11,8% |

## Tarifas mais baixas hoje

| Distribuidora | Tarifa (R$/kWh) | Variação 12 meses |
|---|---:|---:|
| CERSAD DISTRIBUI | R$ 0,4050 | −38,7% |
| COOPERZEM | R$ 0,4840 | −39,0% |
| CERGRAL | R$ 0,4903 | −47,5% |
| CERGAPA | R$ 0,5451 | −23,8% |
| CEGERO | R$ 0,5860 | +9,6% |

As pontas são, em geral, cooperativas e permissionárias pequenas, com mercados e custos bem diferentes das grandes concessionárias.

## Qualidade dos dados

| Regra | Nível | Resultado |
|---|---|---|
| campos obrigatórios preenchidos | erro | ok |
| CNPJ com 14 dígitos | erro | ok |
| fim da vigência depois do início | erro | ok |
| valores negativos só no SCEE | aviso | 145 linhas negativas fora do SCEE (2622 no SCEE, esperadas) |
| um nome por CNPJ | aviso | 2 CNPJs com mais de um nome. Ex.: RGE / RGE SUL; CPFL JAGUARI / CPFL Santa Cruz |
| nome da distribuidora informado | aviso | ok |
