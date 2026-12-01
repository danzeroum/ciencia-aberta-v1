# Fluxo de revisão e selos de confiança

O status vive em `meta.json → review.status`. As travas abaixo são **aplicadas por código**
(`src/review/validate.py`) e rodam no CI em todo PR: a regra não depende de alguém lembrar.

## Estados

| Status | Selo público | Exige |
|---|---|---|
| `draft` | não aparece na vitrine | nada; é onde a IA e as pessoas rascunham |
| `community_review` | **Em revisão pela comunidade** | fonte sem `TODO`, `source.verified: true`, todo `fact_check` verificado ou removido, consentimento do autor (se acadêmico), entrada em `history` |
| `specialist_reviewed` | **Revisado por especialista** | tudo acima + revisor com `role: specialist` |
| `author_approved` | **Validado pelo autor** | tudo acima (exceto especialista) + revisor com `role: author`. Só para trabalhos acadêmicos |

### Por que "especialista" e não "pares"?
"Revisado por pares" já tem significado no meio acadêmico (o próprio trabalho passou por banca
ou periódico). Usar o mesmo termo para a revisão do *vídeo* induziria o público a erro e poderia
ser cobrado como alegação falsa. O selo descreve o que de fato aconteceu: um especialista conferiu
a explicação.

## Transições
- Qualquer mudança de status ou correção científica entra em `review.history` (data, status, nota).
  Esse histórico é público, no modelo da Wikipédia.
- Correção que altere o conceito científico depois de `specialist_reviewed`/`author_approved`
  volta o status para `community_review` até nova validação.
- Errata pública: se um episódio publicado tiver erro, corrija o vídeo **e** registre a nota no
  histórico. Esconder correções destrói exatamente o ativo que o projeto vende: confiança.

## Revisores por área
`.github/CODEOWNERS` mapeia cada `content/<area>/` para os revisores da área. Na v1 o arquivo
traz um modelo comentado: preencha com usuários ou times reais do GitHub.
