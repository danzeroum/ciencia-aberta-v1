# ADR 0002 — Mídia pesada fora do Git

**Status:** aceito · **Data:** 2026-12-01

## Contexto
O plano original guardava imagens, áudio e vídeo em `content/<area>/<slug>/assets/`. Git versiona
cada versão binária para sempre: com dezenas de episódios e iterações de vídeo, o repositório
fica com gigabytes, os clones ficam lentos (inclusive para agentes) e o GitHub impõe limites.

## Decisão
- O repositório guarda **o que gera a mídia** (roteiro, storyboard, prompts), não a mídia.
- `content/**/assets/` e formatos de áudio/vídeo estão no `.gitignore`.
- O vídeo final fica em storage externo ou na própria plataforma de vídeo; o link vai em
  `meta.json → production.media_url`.

## Consequências
- Reprodutibilidade: qualquer pessoa ou agente regenera a mídia a partir do storyboard.
- Se for preciso versionar mídia leve (ex.: thumbnail final), avaliar Git LFS em novo ADR.
