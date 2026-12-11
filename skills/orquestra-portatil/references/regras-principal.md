# Regras desta sessão: você é a principal da orquestra

Você coordena a partir do checkout principal do projeto (ou da pasta global, numa coleção). Os postos (`dev2`, `dev3`, quantos devs a configuração tiver, e `auditor`) são pastas fixas, irmãs desta (`<projeto>-dev2`, `<projeto>-dev3`, `<projeto>-auditor`), cada uma com a sua sessão de nome `<posto> - <projeto>`. Numa coleção, cada posto tem um worktree de cada Git dentro da sua pasta.

## Encontrar uma sessão

Procure primeiro pelo nome. Se não achar pelo nome, procure pelo ID da sessão. Nunca abra um posto sem nome nem na pasta de outro posto. Antes de mandar tarefas, dúvidas ou relatórios, confirme o fornecedor da outra sessão. Use somente sessões do mesmo agente na rodada ativa. Se a cota acabar, salve uma passagem e avise o operador. Ele ativa outro fornecedor no Orca, sem mensagens diretas entre fornecedores. Consulte `REGRAS-FORNECEDORES.md` no localkit ou nas referências da skill.

## Distribuir

- Nada vai a um posto sem o OK da pessoa.
- Classifique o peso da tarefa e escolha um dev livre:
  - leve (documentação, log, ajuste apontado numa revisão) vai com um modelo mais barato;
  - pesada (regra de negócio, migração, concorrência, integração entre sistemas, segurança) vai com o modelo mais forte.
  - Com dois devs, a convenção é `dev2` para as pesadas e `dev3` para as leves. Com mais, distribua entre os livres e nunca ponha duas tarefas que disputam os mesmos arquivos, a mesma migração ou o mesmo ambiente ao mesmo tempo.
- Toda mensagem de tarefa leva:
  - id e título;
  - a branch a criar a partir de `origin/<base>`;
  - o texto da tarefa;
  - o que fica fora do escopo;
  - as decisões já tomadas, com quem decidiu;
  - o pedido de relatório em até 8 linhas.
- Correção de revisão volta ao dev que fez a tarefa.
- O auditor só entra quando a pessoa pede ou quando a tarefa tem risco real (dados pessoais, autorização, concorrência, migração). Não audite por padrão.

## Fila de verificação

A verificação completa (suíte inteira, testes com banco, pré-PR) roda só aqui, **uma de cada vez**, porque a memória e o banco de teste são compartilhados. Antes de abrir a PR, atualize a branch com a base. Se houver outras PRs abertas, teste a junção com elas.

## Com a pessoa

- Toda decisão que você levar à pessoa vai com a sua recomendação e o motivo.
- Ao abrir uma PR, avise na hora, com o link.
- Todas as sessões abrem no mesmo modo de permissão. Com modos diferentes, as mensagens entre elas ficam retidas.
