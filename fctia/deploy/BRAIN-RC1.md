# Segundo Cérebro RC1 — procedimento de homologação

Estado: candidato experimental, não autorizado para publicação externa.

## Preparação
- Selecionar um commit imutável revisado, com CI aprovado. Não executar o HEAD de uma branch pública em um runner institucional.
- Usar diretórios exclusivos em /opt/fctia-office; não modificar serviços existentes.
- Confirmar capacidade de disco, backup restaurável do banco dedicado e identidade Linux sem privilégios.
- Preparar um ambiente virtual novo com prepare_brain_venv.sh; revisar e congelar versões resolvidas antes de promover.
- Selecionar revisão SHA completa do intfloat/multilingual-e5-small e preparar modelo com prepare_embeddings.py.
- Proteger modelo e manifesto contra escrita pelo usuário do serviço. Registrar hash do manifesto em evidência administrativa separada.

## Qualificação
1. Executar brain_preflight com caminho e revisão do modelo.
2. Após migrações explicitamente autorizadas no banco dedicado, executar brain_qualify com DSN protegido.
3. Iniciar servidor exclusivamente em loopback, usando provedor OIDC aprovado e credenciais protegidas.
4. Executar oidc_qualify com token de serviço e alvos explicitamente provisionados. Não registrar tokens em logs.
5. Verificar expiração e renovação do token. A renovação depende do provedor; não ativar timer antes desse teste.
6. Executar testes dos quatro perfis com corpus sintético e modelo real em banco de homologação.
7. Testar navegador, isolamento entre unidades, revogação, curadoria e histórico.

## Ativação
- Somente após aprovação administrativa: instalar arquivos systemd revisados, validar com systemd-analyze verify e executar um lote manual.
- Conferir resultado e journal sem credenciais. Ativar timer somente após renovação de credencial e validação de autorização.
- Não publicar o servidor HTTP experimental diretamente na Internet. Revisar proxy, HTTPS, origens, autenticação, limites e papéis de banco antes de publicação.

## Rollback
- Parar e desabilitar apenas fctia-index.timer; aguardar ou parar fctia-index.service.
- Retirar apenas a rota/serviço novo, se criado; preservar aplicações existentes.
- Restaurar release e ambiente anteriores compatíveis, se houver.
- Não executar downgrade destrutivo de migrações. Se necessário, restaurar backup verificado em banco isolado após aprovação, com plano para preservar dados posteriores.
- Manter evidências e registrar incidente. Não apagar automaticamente conhecimentos ou experimentos.

## Critérios de liberação
CI aprovado, manifesto verificado, PostgreSQL e pgvector qualificados, OIDC real e renovação comprovados, quatro perfis testados com embeddings reais, navegador e segurança homologados, backup restaurável e autorização explícita.
