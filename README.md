# Ciência Aberta — v1

Framework aberto e *agent-ready* para transformar pesquisa e normas do dia a dia em
explicações curtas (~2 min) no método **Macro → Micro → Macro**: do cotidiano para o
fenômeno (sem fórmulas) e de volta ao impacto real, sempre com link para a fonte primária.

> **Inteligência não é privilégio de quem tem diploma; é direito de quem tem curiosidade respondida.**

## Duas portas, um motor
| Porta | Pasta | Papel |
|---|---|---|
| **Do bolso** — ciência no consumo (rótulos, publicidade x evidência) | `content/consumo/` | Atrai público que nunca consumiu ciência |
| **Da tese** — pesquisa brasileira explicada | `content/<area>/` | Dá credibilidade, oferta de conteúdo e um divulgador nato (o autor) |

## Selos de confiança
Cada episódio mostra o selo atual: **Em revisão pela comunidade**, **Revisado por especialista**
ou **Validado pelo autor**, com link para a fonte. Detalhes em [`docs/fluxo-revisao.md`](docs/fluxo-revisao.md).

## Começando
```bash
pip install -r requirements.txt
python src/review/validate.py
python -m pytest -q
python src/web/build.py --include-drafts   # abre dist/index.html
python src/media/animatic.py content/consumo/lupa-rotulagem-frontal   # vídeo-rascunho em out/
python src/media/video.py content/consumo/lupa-rotulagem-frontal      # vídeo final em out/
```

## Estrutura
- [`AGENTS.md`](AGENTS.md) — contexto completo para agentes de código (`CLAUDE.md` importa ele).
- [`docs/`](docs/) — método, fluxo de revisão, análise da v1 e ADRs.
- [`schemas/`](schemas/) — contratos JSON.
- [`content/`](content/) — episódios por área.
- [`src/`](src/) — validador, vitrine mínima e módulos reservados.

## Episódios-piloto (status `draft`)
- `content/fisica/gregory-niobato-litio/` — tese do "Doutor Cria" (Unicamp, 2026).
- `content/consumo/lupa-rotulagem-frontal/` — a lupa "ALTO EM" nos rótulos (Parte 1).
- `content/consumo/excesso-no-corpo/` — o que o excesso de sódio, gordura saturada e açúcar faz no corpo (Parte 2).
- `content/consumo/escolhas-no-mercado/` — na prática: como escolher melhor no mercado (Parte 3).
- `content/consumo/disfarces-do-acucar/` — os outros nomes do açúcar e a tabela nutricional (Parte 4).
- `content/consumo/teste-da-cozinha/` — o teste da cozinha: como reconhecer um ultraprocessado (Parte 5).

## Licenças
- Código: MIT ([`LICENSE`](LICENSE)).
- Conteúdo autoral em `content/` (roteiros, storyboards): CC BY 4.0 ([`LICENSE-CONTENT.md`](LICENSE-CONTENT.md)).
  As obras citadas (teses, normas) continuam sob os direitos dos seus titulares.
