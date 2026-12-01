# src/media

## `video.py`: vídeo final (ADR 0004)
```bash
python src/media/video.py content/consumo/lupa-rotulagem-frontal            # voz faber
python src/media/video.py content/consumo/lupa-rotulagem-frontal --voice jeff --pace 1.1
python src/media/video.py content/consumo/lupa-rotulagem-frontal --scenes 3 --fps 10   # prévia rápida
```
Saída em `out/<area>/<slug>/`: `video.mp4`, `capa.png`, `legendas.srt`, `relatorio.md`
(diferença de tempo entre storyboard e vídeo, e afirmações pendentes).

| Arquivo | Papel |
|---|---|
| `figures.py` | Biblioteca de figuras (REGISTRY). Para um tema novo, crie figuras aqui |
| `video.py` | Motor: camadas, animação, âncoras "@palavra", legenda karaokê, montagem |
| `tts.py` + `lexicon.json` | Voz Piper local e dicionário de pronúncia global |
| `audio.py` | Trilha, efeitos (pop, whoosh, click, ding) e mixagem com ducking |
| `assets.py` | Baixa fontes e vozes para `~/.cache/ciencia-aberta` (fora do Git) |

### Exemplo de camada (`storyboard.json → scenes[].visual_spec.layers[]`)
```json
{"figure": "lupa_alto_em", "params": {"width": 300}, "x": 540, "y": 1135,
 "at": "@lupa", "enter": "pop", "sfx": "pop",
 "motion": [{"at": "@esconder", "scale": 1.3, "dur": 0.45, "ease": "back"}]}
```
Tela 1080x1920: título em y≈250, palco entre y≈420 e 1450, legenda em y≈1610.

## `animatic.py`: rascunho de tempo e roteiro
Cartelas com prompt e legenda; útil para conferir ritmo ou montar o vídeo à mão.

O animatic transforma `storyboard.json` em:
- `animatic.mp4`: cartelas 1080x1920 com texto de tela, área reservada para a imagem
  (com o prompt e o tipo visual) e **legenda queimada** no tempo exato de cada cena;
- `legendas.srt`: legenda pronta para o editor/plataforma;
- `kit-producao.md`: roteiro marcado para locução (`/` pausa curta, `//` pausa de frase),
  mapa de encaixe por tempo (figuras por código ou cartela), falas, guardrails, as
  afirmações ainda pendentes e o checklist de publicação.

```bash
python src/media/animatic.py content/consumo/lupa-rotulagem-frontal
python src/media/animatic.py content/consumo/lupa-rotulagem-frontal --audio narracao.m4a
```
Saída em `out/<area>/<slug>/` (fora do Git, ADR 0002). Episódio inválido não renderiza.
Enquanto o status for `draft`, toda cartela leva a faixa **RASCUNHO · NÃO PUBLICAR**.

### Fluxo manual sugerido para o 1º vídeo
1. Gere o animatic e assista: o ritmo funciona? A legenda acompanha?
2. Grave a narração (pessoa real) e rode de novo com `--audio` para conferir o encaixe.
3. Produza as imagens de cada cena seguindo `kit-producao.md` (prompt + "Não pode").
4. Monte no editor usando o animatic como trilha-guia e o `legendas.srt`.

## Depois da validação com público
Entram APIs pagas (imagens realistas a partir de `visual_prompt`, vozes premium) como
novas figuras ou vozes do mesmo motor, com controle de custo por API. Chaves só por variável de ambiente (`.env.example`). Nunca gerar rosto ou
voz de pessoa real.
