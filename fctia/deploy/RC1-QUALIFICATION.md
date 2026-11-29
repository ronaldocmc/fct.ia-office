# FCT.IA Office — Segundo Cérebro RC1
## Relatório consolidado de homologação — 29/11/2026

**Resultado:** qualificação experimental aprovada nas revisões abaixo; implantação institucional não autorizada nem realizada.

### Evidências verificadas no GitHub Actions

| Componente | Revisão testada | Execução | Resultado |
|---|---|---|---|
| PostgreSQL, regressão e renovação simulada | fb62b316fe7e7da603e1b7976941b103e0987bef | [46269970209](https://github.com/ronaldocmc/fct.ia-office/actions/runs/46269970209) | aprovado |
| Requisitos | fb62b316fe7e7da603e1b7976941b103e0987bef | [46269970121](https://github.com/ronaldocmc/fct.ia-office/actions/runs/46269970121) | aprovado |
| Docker preflight | e6a71a60f8ec0bdb53a6475ba28aa7ee607b3844 | [46269935713](https://github.com/ronaldocmc/fct.ia-office/actions/runs/46269935713) | aprovado |
| Privilégios mínimos do indexador | 366ff9f3c3354e44db486f914ad9668cee10346c | [46268482022](https://github.com/ronaldocmc/fct.ia-office/actions/runs/46268482022) | aprovado |
| Chromium / Playwright, API simulada | bef2f51df88f22dc00655c2bad9826d17d123614 | [46268521519](https://github.com/ronaldocmc/fct.ia-office/actions/runs/46268521519) | aprovado |
| Embeddings reais e quatro perfis | 837f53241c3c084fa47ee31dcbae4db4c0f7d19f | [46264859327](https://github.com/ronaldocmc/fct.ia-office/actions/runs/46264859327) | aprovado |

### Resultado experimental preliminar

Modelo intfloat/multilingual-e5-small, revisão fd1525a9fd15316a2d503bf26ab031a61d056e98, CPU, 384 dimensões, 15 arquivos verificados.
Consulta: Como solicitar manutenção? Similaridade com texto relacionado: 0.9070848140664421; não relacionado: 0.8103574759918376.
Tempo de codificação dos três textos: 37.239112 ms. Teste integrado dos quatro perfis: 5.221 s (um caso de teste).
Artefato [15311537735](https://github.com/ronaldocmc/fct.ia-office/actions/runs/46264859327/artifacts/15311537735), SHA256 dcdd8e5dea4c373d3c06e3cfea1f53f99aeaa380452d8a538c20a8cd8ad948e9, expiração 13/12/2026. Preservar em armazenamento institucional autorizado antes da expiração.

### Limites da evidência

Os resultados acima provêm de revisões diferentes; não equivalem a qualificação integral de um único artefato final. O teste de ordenação não estima acurácia geral. Skills determinísticas não demonstram benefício de LLM. Playwright usa API simulada. OIDC real, renovação junto ao provedor, papéis de banco com privilégio mínimo, E2E institucional, capacidade do servidor e restauração de backup não foram homologados. O código de indexação está implementado, não ativo.

### Decisão de liberação

GO para preparação isolada de candidato revisado; NO-GO para publicação externa ou ativação do timer sem autorização e evidências operacionais.
Aplicar procedimento BRAIN-RC1.md. Consolidar todas as verificações na mesma revisão de release, registrar manifesto de dependências, revisar identidade de serviço, validar restauração e migração do banco dedicado, executar qualificação real e obter aceite administrativo.
Não executar downgrade destrutivo, nem alterar aplicações existentes.
