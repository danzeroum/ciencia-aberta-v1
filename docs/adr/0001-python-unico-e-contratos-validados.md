# ADR 0001 — Python como linguagem única da v1 e contratos validados por código

**Status:** aceito · **Data:** 2026-12-01

## Contexto
O plano original previa pipeline/mídia (naturalmente Python + FFmpeg) e vitrine em Astro ou Vite
(Node). Duas stacks na v1 dobram setup, CI e contexto para agentes, sem ganho antes de existir
público.

## Decisão
- v1 inteira em Python: validador (`jsonschema`), vitrine estática mínima (`src/web/build.py`)
  e, a seguir, pipeline e mídia.
- JSON Schema 2020-12 com `additionalProperties: false` e `FormatChecker` ativo: sem ele,
  `format: uri/date` é só anotação e não valida nada.
- Regras que o schema não expressa bem (id = pasta, soma de durações, travas de publicação)
  ficam em `src/review/validate.py`, cobertas por testes.

## Consequências
- Um único `pip install -r requirements.txt` serve para tudo.
- Se a vitrine precisar de interatividade real, uma migração para framework JS vira um novo ADR.
