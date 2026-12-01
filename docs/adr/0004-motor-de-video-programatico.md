# ADR 0004 — Motor de vídeo programático (figuras por código + voz local)

**Status:** aceito · **Data:** 2026-12-01 · **Substitui em parte:** regra 8 do AGENTS.md ("o animatic é o limite da v1")

## Contexto
A direção decidiu produzir o piloto da Lupa inteiramente no ambiente do agente, com padrão de
qualidade para publicação, e pediu uma estrutura que permita fazer mais vídeos do mesmo tipo
e evoluir com o tempo. Não há gerador de imagens neste ambiente, e APIs pagas continuam fora
de escopo até a validação com público (`docs/analise-v1.md`, item 3.4).

## Decisão
Vídeo em **animação gráfica gerada por código**, em três camadas reaproveitáveis:

1. **Biblioteca de figuras** (`src/media/figures.py`): funções parametrizadas que desenham
   objetos (embalagem, lupa, ícones de nutrientes, carro, radar, cartões etc.) com antialias.
   Uma figura criada para um episódio fica disponível para todos.
2. **Direção de arte declarativa** (`storyboard.json → scenes[].visual_spec`): cada cena lista
   camadas que citam figuras, com posição, entrada, movimento e efeito sonoro. O tempo pode
   ser **ancorado em palavras da narração** (`"at": "@lupa"`), então a figura aparece quando a
   voz fala a palavra, seja qual for a voz ou o ritmo.
3. **Motor** (`src/media/video.py`): narração com Piper (local, vozes pt-BR de datasets CC0),
   dicionário de pronúncia global (`lexicon.json`), legenda karaokê, trilha e efeitos gerados
   por código (sem direitos de terceiros), volume no padrão das redes (-14 LUFS) e MP4 9:16.

Fontes (Poppins, OFL) e vozes ficam num cache local, baixadas sob demanda, e não no Git.

## Regras que continuam valendo
- Episódio inválido não renderiza. Com status `draft`, o vídeo sai com a faixa
  **TESTE INTERNO · NÃO PUBLICAR**.
- O aviso "Narração e imagens geradas por computador" é automático quando `ai_generated_media` é true.
- Nada de rosto ou voz de pessoa real; nada de marcas.
- APIs pagas de imagem ou voz e plataforma web: só depois da validação com público.

## Como evoluir
- **Figura nova:** uma função `@figure("nome")` em `figures.py`, sem acentos no nome. O teste
  `test_every_figure_renders_with_defaults` cobre automaticamente.
- **Palavra mal pronunciada:** uma entrada em `lexicon.json`.
- **Biblioteca por área:** quando `figures.py` crescer, dividir em `figures/<area>.py` mantendo
  o mesmo REGISTRY.
- **Imagens geradas por IA (futuro):** entram como mais uma figura (`image` com arquivo do
  storage), sem mudar o motor.
