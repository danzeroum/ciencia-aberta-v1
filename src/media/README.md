# src/media (reservado, próxima etapa)

Gera o vídeo a partir de `storyboard.json`: narração (TTS) → imagens por cena (`visual_prompt`)
→ legenda queimada → overlay de selo de revisão e aviso de IA → MP4 (FFmpeg).

**Contrato:** entrada = pasta do episódio válida. Saída fora do Git (ADR 0002); o link vai em
`meta.json → production.media_url`. Chaves de API só via variáveis de ambiente (`.env.example`).
Nunca gerar rosto ou voz de pessoa real.
