# src/pipeline (reservado, próxima etapa)

Transforma uma fonte (resumo/PDF da tese ou texto da norma) num rascunho de episódio.

**Contrato:** entrada = arquivo da fonte + `area` + `slug`. Saída = `content/<area>/<slug>/`
com `meta.json` (status `draft`, `fact_check` preenchido com `pending`), `script.md` e
`storyboard.json` que passem em `python src/review/validate.py`.

Regras: nunca inventar dados da fonte (usar `TODO`); toda afirmação factual vai para `fact_check`.
