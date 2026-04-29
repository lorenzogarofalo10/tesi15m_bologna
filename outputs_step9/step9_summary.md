# Step 9 — Decomposizione Public vs. Private
## Classificazione delle categorie
**PUBLIC** (localizzazione regolata): Healthcare, Education, Civic services, Transport, Parks & green
**PRIVATE** (localizzazione di mercato): Groceries, Daily services, Sport & fitness, Dining, Culture

## Coefficiente β del reddito mediano (km per 1.000€)
| Spec | N | β OLS | p | | β SEM | p | | ΔP% |
|---|---|---|---|---|---|---|---|---|
| Baseline (10 cat.) | 809 | 0.0312 | 0.000 | *** | 0.0020 | 0.467 |  | -93.6% |
| Public (5 cat.) | 809 | 0.0215 | 0.001 | *** | 0.0034 | 0.196 |  | -84.2% |
| Private (5 cat.) | 809 | 0.0370 | 0.000 | *** | 0.0053 | 0.061 | * | -85.7% |
| Public strict (4 cat.) | 809 | 0.0215 | 0.001 | *** | 0.0033 | 0.205 |  | -84.5% |
| Private+Transp (6 cat.) | 809 | 0.0370 | 0.000 | *** | 0.0052 | 0.065 | * | -86.0% |

## Interpretazione
- **β_pub** misura se il sistema di provision pubblica discrimina per reddito.
- **β_prv** misura il sorting di mercato.
- La differenza **β_prv − β_pub** isola il canale di mercato.
- OLS: β_prv − β_pub = 0.0155 km per 1.000€ (mercato più diseguale)
- SEM: β_prv − β_pub = 0.0019 km per 1.000€

## Robustezza: classificazione di Transport
Transport ha criterio di localizzazione più debole per legge (segue domanda/densità,
non un criterio puramente demografico come SSN e scuole).
Varianti testate:
- **Public strict** (4 cat., senza Transport): β_OLS=0.0215 (p=0.001***), β_SEM=0.0033 (p=0.205)
- **Private+Transport** (6 cat.): β_OLS=0.0370 (p=0.000***), β_SEM=0.0052 (p=0.065*)
Conclusione robustezza: se β_pub_strict rimane non significativo nel SEM, il risultato è robusto alla classificazione di Transport.
