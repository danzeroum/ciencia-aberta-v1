# src/media

## Agora (v1): `animatic.py`, o rascunho de vídeo
Decisão de sequenciamento: **o primeiro vídeo é montado à mão.** Automação completa
(TTS + geração de imagem + montagem) só depois de 3 a 5 vídeos validados com público
(`docs/analise-v1.md`, item 3.4).

O animatic transforma `storyboard.json` em:
- `animatic.mp4`: cartelas 1080x1920 com texto de tela, área reservada para a imagem
  (com o prompt e o tipo visual) e **legenda queimada** no tempo exato de cada cena;
- `legendas.srt`: legenda pronta para o editor/plataforma;
- `kit-producao.md`: roteiro de montagem com tempos, falas, prompts, guardrails, as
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

## Depois (v1.1+): gerador completo
TTS + imagens por `visual_prompt` + overlay de selo e aviso de IA → MP4 final, com controle
de custo por API. Chaves só por variável de ambiente (`.env.example`). Nunca gerar rosto ou
voz de pessoa real.
