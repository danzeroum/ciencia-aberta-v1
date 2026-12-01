# ADR 0003 — Travas de publicação: fact-check, fonte verificada e consentimento

**Status:** aceito · **Data:** 2026-12-01

## Contexto
O maior risco do projeto não é técnico: é um vídeo viral com um erro plausível gerado por IA,
ou usar a imagem e a história de um pesquisador sem o aval dele. Os dois casos destroem a tese
central ("confiança vem de rastreabilidade"). A primeira versão do piloto já mostrou o risco:
o roteiro associava a tese a um tema que ela não aborda.

## Decisão
Nenhum episódio sai de `draft` sem:
1. `fact_check` com todas as afirmações `verified` ou `removed`;
2. fonte sem `TODO` e com `source.verified: true`;
3. para trabalhos acadêmicos, `consent.author_consent: true`;
4. entrada em `review.history`.

Essas regras rodam no CI (`src/review/validate.py`).

## Consequências
- Publicar fica mais lento que "no mesmo dia". Para pautas quentes, a saída é preparar o
  rascunho rápido e acionar o autor imediatamente: o consentimento vira canal de distribuição
  (o autor valida e compartilha).
