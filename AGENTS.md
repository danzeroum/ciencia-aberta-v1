# AGENTS.md — Guia universal para agentes de código

Fonte única de verdade (SSOT) para qualquer agente (Claude Code, OpenCode, Codex, Gemini).
`CLAUDE.md` apenas importa este arquivo. **Não duplique regras em outro lugar.**

## 1. Missão
Traduzir pesquisa (teses, dissertações, TCCs, artigos) e normas que afetam o dia a dia
(ex.: rotulagem de alimentos) em episódios curtos (~2 min) no método
**Macro → Micro → Macro**, sem equações, com rastreabilidade total à fonte primária.

Duas "portas de entrada", um único motor:
- **Porta do bolso** (`content/consumo/`): ciência aplicada ao consumo — traz audiência.
- **Porta da tese** (`content/<area>/`): pesquisa brasileira explicada — traz credibilidade e oferta de conteúdo.

## 2. Mapa do repositório
| Caminho | O que é |
|---|---|
| `docs/metodo-macro-micro.md` | Regra pedagógica (proporções dos 3 atos) |
| `docs/fluxo-revisao.md` | Estados de revisão e as travas de publicação |
| `docs/analise-v1.md` | Validação do plano original e decisões Pareto |
| `docs/adr/` | Decisões de arquitetura (uma por arquivo) |
| `schemas/` | Contratos JSON (`episode`, `storyboard`) |
| `content/<area>/<slug>/` | Um episódio = `meta.json` + `script.md` + `storyboard.json` |
| `src/review/validate.py` | Validador (schema + regras cruzadas). Roda no CI |
| `src/web/build.py` | Gera vitrine estática mínima em `dist/` |
| `src/media/animatic.py` | Storyboard → vídeo-rascunho + `legendas.srt` + kit de produção manual (saída em `out/`) |
| `src/media/video.py` | Vídeo final: figuras por código (`figures.py`) + voz local (`tts.py`, `lexicon.json`) + trilha (`audio.py`). Ver ADR 0004 |
| `src/pipeline/`, `src/security/` | Reservados (só README com o contrato esperado) |

## 3. Comandos
```bash
pip install -r requirements.txt
python src/review/validate.py          # valida todo content/
python -m pytest -q                    # testes do validador
python src/web/build.py --include-drafts   # gera dist/index.html
python src/media/animatic.py content/<area>/<slug>   # animatic em out/ (precisa de ffmpeg)
python src/media/video.py content/<area>/<slug>      # vídeo final em out/ (voz faber; --voice cadu|jeff)
```
**Toda mudança em `content/`, `schemas/` ou `src/review/` precisa passar nos dois primeiros comandos.**

## 4. Regras inegociáveis
1. **Contratos primeiro.** Mudou um campo? Atualize o schema, o validador, os testes e os episódios no mesmo PR. Suba `schema_version` em mudanças incompatíveis.
2. **IA rascunha, humano verifica.** Toda afirmação factual do roteiro entra em `meta.json → fact_check` com a evidência. Nada sai de `draft` com item `pending`.
3. **Nunca invente dados da fonte.** Título, autor, link, ano, números: se não souber, escreva `TODO` — o validador bloqueia publicação com `TODO`.
4. **Consentimento antes do público.** Trabalho acadêmico só sai de `draft` com `consent.author_consent: true`. Nunca gerar rosto/voz de pessoa real por IA.
5. **Metáfora pode simplificar, nunca ensinar o mecanismo errado.** Cada cena tem `scientific_guardrail`. Prompts visuais: metáforas ou cenas reais, nunca diagramas/equações gerados por IA.
6. **Consumo: categorias, não marcas.** Não citar marca/produto específico como negativo na v1 (risco jurídico).
7. **Sem segredos no Git.** Chaves só por variável de ambiente (`.env`, ignorado). Veja `.env.example`.
8. **Custo zero antes da validação.** O vídeo é feito com o motor programático (`src/media/video.py`: figuras por código + voz local), conforme o ADR 0004. APIs pagas de imagem ou voz e plataforma web só entram depois de 3–5 vídeos validados com público. Cena nova: componha figuras existentes em `visual_spec`; figura nova vai para `figures.py`, nunca para dentro do episódio.
9. **Mídia pesada fora do Git.** Vídeo/áudio/imagens finais vão para storage externo; no repo fica só o que gera a mídia (roteiro, storyboard, prompts). Ver ADR 0002.
10. **Pastas:** área e slug em minúsculas, sem acento, `[a-z0-9-]`. `id` = nome da pasta; `area` = pasta-pai.
11. **Português do Brasil** em conteúdo e documentação; código e chaves JSON em inglês.

## 5. Como criar um episódio novo
1. Copie a pasta de um episódio existente para `content/<area>/<slug>/`.
2. Preencha `meta.json` (status `draft`), escreva `script.md` com os 3 atos e gere `storyboard.json` coerente com o roteiro (soma das cenas ≈ `target_duration_sec`, tolerância de ±10%).
3. Liste cada afirmação factual em `fact_check`.
4. Rode o validador. Abra PR.
