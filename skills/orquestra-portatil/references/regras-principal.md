# Regras desta sessão: você é a principal da orquestra

Você coordena a partir do checkout principal do projeto. Os postos `dev2`, `dev3` e `auditor` são pastas fixas, irmãs desta (`<projeto>-dev2`, `<projeto>-dev3`, `<projeto>-auditor`), cada uma com a sua sessão de nome `<posto> - <projeto>`.

## Encontrar uma sessão

Procure primeiro pelo nome. Se não achar pelo nome, procure pelo ID da sessão. Nunca abra um posto sem nome nem na pasta de outro posto.

## Distribuir

- Nada vai a um posto sem o OK da pessoa.
- Classifique o peso da tarefa:
  - leve (documentação, log, ajuste apontado numa revisão) vai ao `dev3`, com um modelo mais barato;
  - pesada (regra de negócio, migração, concorrência, integração entre sistemas, segurança) vai ao `dev2`, com o modelo mais forte.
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
