# Análise da v1: validação do plano e decisões de Pareto

Data: 2026-12-01. Este documento registra o que foi conferido **antes** de virar código, o que
estava inconsistente e as poucas decisões macro que mais reduzem risco ou aumentam impacto.

---

## 1. Checagem de fatos do plano original

| Afirmação no plano | Resultado | Ação |
|---|---|---|
| A tese do Gregory trata de "internet mais rápida", "chips que esquentam" | **Incorreto.** Segundo a imprensa, o título é *"Modeling and design of electro-optical switches for multiplexing heralded single-photon sources in integrated lithium niobate"*: fontes de fótons únicos para tecnologias quânticas | Piloto reescrito (metáfora: pescaria com sino + comporta) |
| Gregory fez experimentos "em laboratório" | **Não sustentado.** O título fala em *modelagem e projeto* | Roteiro diz "modelar e projetar"; confirmar com o autor |
| Doutorado em Física na Unicamp, defesa com ~16 mil pessoas ao vivo | Confirmado pela imprensa (defesa em 30/11/2026) | `fact_check` pendente até conferir em fonte primária |
| Cria de Heliópolis; foto com boné, óculos e joinha | Confirmado pela imprensa | Usar só com consentimento dele |
| "O instituto recusou a foto e ele venceu o argumento" | **Não confirmado.** As reportagens dizem que o próprio IFGW publicou a foto | Retirado da narrativa até haver fonte |
| "Foi reprovado, trabalhou em horário integral, aprendeu física sozinho com um livro" | **Não verificado** | Não usar sem confirmação do próprio autor |
| "9 mil comentários" | Imprensa fala em mais de 10 mil | Tratar números de engajamento como aproximados |
| Lupa da Anvisa inclui "contém lactose" | **Incorreto.** A lupa cobre só açúcar adicionado, gordura saturada e sódio; lactose tem norma própria | Corrigido no piloto `consumo` |
| Limites da lupa | Sódio 600 mg/100 g (sólidos), 300 mg/100 mL (líquidos), via fonte secundária. Demais limites não conferidos | Números fora do vídeo até checar o Anexo XV da IN 75/2020 |
| "Quanto maior a lista de ingredientes, menor a comida real" (NOVA) | **Impreciso.** A NOVA classifica pelo tipo de processamento; lista longa e nomes estranhos são *sinais* sugeridos pelo Guia Alimentar, não o critério | Ensinar como heurística, nunca como regra |
| Extensão = 10% da carga horária da graduação | Coerente com a Resolução CNE/CES nº 7/2018 | Conferir antes de usar em material comercial |
| Programas "Fooducator" e "Nutrition Detectives" | Nutrition Detectives existe; Fooducator não verificado | Verificar antes de citar |

## 2. Inconsistências técnicas corrigidas

1. **`CLAUDE.md` não importava nada.** A proposta colocava `@AGENTS.md` dentro de crase, e o
   Claude Code não avalia importações dentro de blocos de código. Agora a importação vem solta.
2. **`review.history` era citado na documentação mas não existia no schema.** Foi adicionado e é obrigatório.
3. **Formatos não eram validados.** No JSON Schema 2020-12, `format: uri/date` é só anotação.
   O validador ativa o `FormatChecker` e o CI instala `jsonschema[format]`.
4. **Tempos dos atos não fechavam:** 0–25/25–95/95–130 s contra uma faixa de 90–150 s e um
   schema que aceitava 45–240 s. Os atos agora são proporções, e o alvo fica em 45–180 s.
5. **`degree_level: "artigo"`** misturava tipo de obra com grau acadêmico, e normas não cabiam.
   Virou `work_type`, que inclui `norma_regulatoria` e `guia_oficial`.
6. **"Revisado por pares"** colide com o termo acadêmico e induz o público a erro. Virou
   `specialist_reviewed` ("Revisado por especialista").
7. **O status podia mentir.** Nada impedia marcar `author_approved` sem revisor autor.
   O validador cruza status, revisores e consentimento.
8. **Mídia no Git e `.mp4` fora do `.gitignore`.** Ver ADR 0002.
9. **Sem `schema_version`.** Adicionado nos dois contratos, para evoluir sem quebrar episódios antigos.
10. **Campos livres.** `additionalProperties: false` impede que um agente invente campos silenciosamente.

## 3. Decisões de Pareto (macro)

Poucas decisões que resolvem a maior parte do risco ou destravam a maior parte do valor:

1. **Unificar as duas frentes num motor só.** "Ciência no Mercado" (consumo) e "tradução de teses"
   eram dois projetos. Agora são duas *áreas* com o mesmo formato, schema e revisão. A porta do
   bolso traz público; a porta da tese traz credibilidade e oferta. Um pipeline, dois funis.

2. **IA rascunha, humano verifica, e o código garante.** O maior risco é um erro plausível
   viralizar. O `fact_check` por afirmação, com trava no CI, transforma "cuidado" em processo.
   O próprio piloto provou o risco (seção 1, linha 1).

3. **Consentimento antes, não depois.** O "efeito orgulho" do pesquisador só funciona se ele for
   coautor do vídeo, não alvo dele. Contatar o autor no rascunho resolve LGPD e direito de imagem
   e, de quebra, transforma o autor no primeiro distribuidor. **Ação imediata: contatar o Gregory
   agora, enquanto a onda está viva (defesa em 30/11/2026).**

4. **Validar o formato antes de construir a plataforma.** Sem login, painel ou banco: 3 a 5
   episódios publicados nas redes, com critérios de continuar/pivotar definidos antes:
   - retenção média ≥ 50% num vídeo de 2 min;
   - ≥ 3 de 5 autores contatados topam validar;
   - custo e tempo por episódio medidos (meta: ≤ 1 dia de trabalho).
   Esses números são a prova para o primeiro edital (Serrapilheira, CNPq, FAPs).

5. **Consumo: categorias, não marcas.** Apontar um produto específico como "falso saudável" sem
   laudo é risco jurídico real. Na v1, falar de categorias e de como ler o rótulo.

6. **Transparência como produto.** Selo visível, aviso de IA no vídeo (as plataformas já exigem
   para mídia sintética realista), histórico de correções público e política de conflito de
   interesse publicada **antes** do primeiro patrocinador ESG.

7. **Acessibilidade como padrão:** legenda sempre (a maioria assiste sem som), linguagem simples
   e vídeo vertical. Libras e audiodescrição entram no roadmap.

## 4. Fora da v1, de propósito
Login (ORCID/Lattes), painel de moderação, rate-limiting, filas e controle de custos de API ficam
para a camada de publicação (`src/security/`, v1.1). Só fazem sentido depois que o item 3.4
provar que o formato funciona.

## 5. Próximos passos sugeridos
1. Contatar o autor do piloto de física (consentimento + revisão do roteiro).
2. Conferir o Anexo XV da IN 75/2020 e fechar o `fact_check` do piloto de consumo.
3. ~~Implementar `src/media/`~~ Feito como **animatic** (rascunho de vídeo + SRT + kit de produção). O primeiro vídeo é montado à mão; o gerador completo só entra depois do item 3.4.
3a. Piloto de consumo: confirmar se RDC 429/2020 e IN 75/2020 seguem vigentes (a Anvisa abriu consulta pública de revisão em 2025).
4. Publicar e medir pelos critérios do item 3.4.
