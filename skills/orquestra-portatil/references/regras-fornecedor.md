# Regra do fornecedor ativo

A equipe usa **vários agentes do mesmo fornecedor em uma rodada**. Principal, devs e auditor podem trabalhar em paralelo ou em sequência com modelos diferentes desse fornecedor. Um segundo fornecedor dá continuidade ao trabalho quando a conta em uso chega à sua cota, como a janela de cinco horas ou a semanal onde existirem. A barra ajuda o operador a decidir. Planos e janelas podem variar por conta.

## Comunicação na mesma rodada

- Identifique o agente que executa sua sessão e confirme o agente da sessão de destino. Nome do posto, pasta, nome do usuário e modo de permissão não comprovam o fornecedor. Em caso de dúvida, devolva ao operador.
- Envie tasks, dúvidas, avisos e relatórios exclusivamente a sessões do mesmo agente, no mesmo projeto e na rodada ativa. A Principal Claude só distribui para Claude. A Principal Codex só distribui para Codex. A mesma regra vale para a opção Google escolhida. Gemini CLI e Antigravity usam superfícies de sessão diferentes, portanto a rodada escolhe um deles.
- Vale para qualquer meio, inclusive mensagens do Orca, ferramentas nativas de agentes, delegação, respostas e notificações. Um briefing de continuidade é salvo no projeto para leitura posterior. Ele nunca é enviado diretamente a outro fornecedor.
- O agente registra o estado e avisa o operador quando bater a cota. Nenhum agente escolhe ou abre automaticamente outro fornecedor nem usa `--operator-switch` pela pessoa.

## Troca manual pelo operador

1. Quando chegar ao limite da janela ou da semana, pause a edição, preserve alterações locais e prepare uma passagem curta no `localkit/` ou `local/`. Registre tarefa, posto, pasta, branch, SHA, alterações pendentes, testes e primeira ação. Mantenha o histórico de cada conta naquela ferramenta.
2. Pare os executores da rodada anterior e encerre a aba da Principal anterior no Orca. Em um terminal comum, abra a nova Principal pela CLI do kit com o agente escolhido. Exemplo de argumentos: `principal --agent codex --operator-switch --previous-stopped --apply`.
3. A nova Principal lê as regras e a passagem, distribui apenas para as sessões da nova rodada e, quando necessário, reabre o executor no mesmo worktree com `resume`. Confirme que a edição anterior parou e confira a branch antes de retomar. O kit preserva os arquivos pendentes.
4. Quando a cota anterior voltar, o operador pode manter o fornecedor em uso ou repetir a troca na direção inversa. A seleção é do operador, inclusive quando houver mais de uma conta ou plano.

## Persistência

O kit mantém esta regra em `localkit/REGRAS-FORNECEDORES.md` ou no diretório `local/` configurado. A configuração operacional registra a Principal ativa no estado do projeto neste host, fora do Git. Siga a regra também depois de limpar o contexto ou reabrir uma sessão. Em projetos em que a regra deve ser partilhada pelo Git, acrescente à documentação oficial um ponteiro para as referências da orquestra adotada pela equipe.

O CLI do kit valida os caminhos de lançamento e retomada que ele executa. Mensagens enviadas diretamente pelas ferramentas do Orca ou dos fornecedores seguem as regras de papel e a revisão humana. Confirme o destinatário antes de usar esses canais.
