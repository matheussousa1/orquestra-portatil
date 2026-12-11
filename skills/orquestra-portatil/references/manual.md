# Manual de utilização

Este kit organiza quem trabalha em cada tarefa e em qual checkout. **SDD** significa desenvolvimento guiado por especificações. Quando a equipe usa SDD, a principal consulta o requisito e os testes pertinentes à tarefa. Um ticket ou briefing com objetivo e critério de aceite atende a projetos com outro fluxo. A configuração abaixo trata de agentes, caminhos e paralelismo. Os documentos e convenções do projeto já existente continuam a definir seu trabalho.

## 1. Prepare o host

| Host | Onde executar | Python |
| --- | --- | --- |
| Windows | Orca nativo e terminal PowerShell no checkout Windows, por exemplo `C:\Projetos\SaaS`. | `py -3` ou `python` |
| WSL 2 | Na aplicação Orca do Windows, abra **Settings → Remote Orca servers → Add WSL distro**. Cadastre o projeto nesse host e abra um terminal gerenciado nele. Use caminhos Linux, por exemplo `/home/seu-usuario/projetos/SaaS`. | `python3` |
| macOS | Orca nativo e terminal do projeto, por exemplo `~/Projetos/SaaS`. | `python3` |

Escolher WSL como shell do terminal Windows e cadastrar o **host WSL** são operações diferentes. Para um repositório WSL, mantenha Git, Python, CLI de agente, login, projeto e worktrees na mesma distro. Prefira guardar o código no sistema de arquivos Linux da distro. Abra o terminal do projeto pelo Orca para receber o CLI correspondente. Um kit chamado no terminal nativo do Windows rejeita caminhos UNC da distro. [Hosts WSL](https://orca.dev/docs/wsl-hosts) · [Terminais do Orca](https://orca.dev/docs/terminal)

Instale e autentique os agentes que sua empresa permite. Em contas individuais do Google, confira o Antigravity. Gemini CLI pode ser a opção em ambientes empresariais que ainda o usam. O diagnóstico mostra quais CLIs o Orca enxerga. Faça um teste de sessão para confirmar o login e o acesso ao modelo. [Google](https://developers.googleblog.com/an-important-update-transitioning-gemini-cli-to-antigravity-cli/) · [Agentes no Orca](https://orca.dev/docs/agents/supported)

## 2. Escolha onde as sessões abrem

| Estrutura real | Principal | Devs e auditor |
| --- | --- | --- |
| **Um repositório**. O Git está na própria raiz do projeto. | Raiz desse projeto. | Postos fixos nas pastas irmãs `projeto-dev2/`, `projeto-dev3/` e `projeto-auditor/`, uma branch por tarefa. |
| **Monorepo**. `SaaS/` tem o Git e `frontend/` e `backend/` são apenas subpastas. | Raiz `SaaS/`. | Cada posto é um worktree do monorepo, irmão de `SaaS/`. A configuração limita o escopo de trabalho à subpasta. Use uma task transversal se a alteração fizer parte da mesma entrega. |
| **Coleção**. `SaaS/` contém repositórios Git separados, por exemplo `frontend/` e `backend/`. | Pasta global `SaaS/`, cadastrada como workspace de pasta no Orca. | Cada posto tem um worktree de cada Git (`SaaS-dev2/frontend/`, `SaaS-dev2/backend/`), e a tarefa vai para o Git do aplicativo afetado. Os worktrees ficam associados à pasta global no Orca. Se a entrega atravessar dois repositórios, use duas tarefas vinculadas à mesma entrega. |

Descubra cada raiz com `git rev-parse --show-toplevel` dentro da pasta candidata. Isso distingue agrupamento de pastas de uma raiz Git real.

## 3. Instale e configure

Exemplos supõem esta estrutura de diretórios irmãos. Saia do clone do kit e rode os comandos **de dentro de `SaaS/`**.

```text
Projetos/
  orquestra-portatil/
  SaaS/
    localkit/             # notas globais e passagem local, fora do Git
    frontend/
      .git/
    backend/
      .git/
```

Nos exemplos abaixo substitua `python3` por `py -3` no Windows. O mesmo caminho relativo com `/` funciona no PowerShell. Os comandos de instalação, configuração e abertura têm prévia por padrão. Após revisar a prévia, repita o comando com `--apply` para aplicar.

```console
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py doctor
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py install-skill --providers claude,codex,antigravity
```

Em uma coleção, instale a skill na raiz global para a principal. Para descobri-la também dentro de cada repositório filho, use `--root frontend` ou `--root backend` **antes** de `install-skill`. Esse passo pode criar arquivos no projeto escolhido. Combine com a equipe onde manter a skill do projeto.

A instalação usa uma fonte canônica. Codex e os agentes Google usam `.agents/skills`. Claude usa `.claude/skills`. Ao atualizar, confira a versão da cópia já instalada e substitua deliberadamente a pasta da skill. Cópias diferentes são preservadas pelo instalador. [Codex](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills) · [Claude Code](https://code.claude.com/docs/en/skills) · [Antigravity](https://antigravity.google/docs/skills/) · [Gemini CLI](https://geminicli.com/docs/cli/skills/)

Para uma **coleção com dois repositórios**:

```console
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py init --layout colecao --target front=frontend --target api=backend --providers claude,codex,antigravity --max-workers 10
```

Para um **monorepo** use `--layout monorepo --target front=frontend --target api=backend`. Para **um repositório** use `--layout repo`. Nesse caso o único alvo se chama `repo`.

O comando `init` configura `.orquestra.json`. Use os agentes na ordem em que você prefere disponibilizá-los. `--base-ref` fixa uma referência Git aprovada. Sem esse parâmetro, vale a base do Orca de cada repositório. `--setup-hooks` permite que o Orca execute o setup conhecido do repositório ao criar o worktree. Sem ele, o kit pede `--setup skip`. Adicione modelos em `models` por agente e papel, por exemplo a estrutura `{"codex":{"dev":{"model":"ID disponível","effort":"medium"}}}`. Deixe vazio para usar o padrão de cada agente. O suporte a IDs e níveis depende do agente e da versão do Orca.

## 4. Mantenha memória curta no projeto

`init --apply` prepara `localkit/` na raiz escolhida. Se a equipe usa `local/`, informe `--memory-dir local` na configuração inicial. Para um projeto que já está configurado, preserve `.orquestra.json` e use o comando `localkit`. Para usar o nome alternativo após instalar, defina `"memory_dir": "local"` no arquivo de configuração. Versões anteriores da configuração usam `localkit` por padrão.

```console
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py localkit
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py localkit --apply
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py localkit --target api --apply
```

O padrão para uma coleção é manter em `SaaS/localkit/` as decisões operacionais comuns ao front-end e ao back-end. Crie `backend/localkit/` ou `frontend/localkit/` quando houver notas próprias de um repositório. O kit prepara a exclusão pelo Git e preserva arquivos existentes. Se a pasta já contém arquivos versionados, escolha uma pasta local dedicada antes de guardar notas ali.

| Onde registrar | O que guardar |
| --- | --- |
| `localkit/MEMORIA.md` | Índice curto de regras recorrentes, comandos de teste, decisões confirmadas e ponteiros para a documentação oficial. |
| `localkit/REGRAS-FORNECEDORES.md` | Regra gerada pelo kit. Confira ao abrir ou retomar a sessão, especialmente depois de limpar o contexto. |
| `localkit/MODELO-PASSAGEM.md` | Modelo que você pode copiar para uma passagem por tarefa, com branch, SHA, mudanças, testes e próxima ação. |
| Documentos aprovados do projeto | Requisitos, critérios de aceite, decisões oficiais e regras que a equipe precisa receber com o Git. |
| Histórico do fornecedor | Conversas e detalhes de trabalho que não precisam acompanhar cada retomada. |

A abertura da sessão referencia a memória por caminho quando ela existe. O agente carrega apenas os trechos pertinentes. O worktree pode estar fora do checkout original. Se o agente estiver restrito à sua pasta, inclua as informações necessárias no briefing autorizado. Evite registrar credenciais, dados de clientes ou transcrições inteiras na memória.

**Em outra máquina**, o clone traz os documentos versionados. A pasta ignorada só acompanha o trabalho se você a copiar ou sincronizar por um local autorizado pela empresa. Use uma cópia privada aprovada para notas e passagens, e mantenha as regras compartilhadas nos documentos versionados do projeto. O kit usa arquivos simples e independe de uma pasta de configuração do Claude, do Codex ou do Google.

## 5. Postos fixos no Orca

Os postos fixos são o padrão: o `init` já grava `"posts": ["dev2", "dev3", "auditor"]`. O número de devs é livre: use `--posts dev2,dev3,dev4,dev5,auditor` no `init`, ou acrescente depois com `postos --add dev6` (ou `auditor2`), que grava na configuração e prepara só os novos. Com postos, o limite de devs simultâneos é o número de postos dev, porque cada posto guarda uma tarefa por vez. Vale para os três layouts: num repositório e num monorepo o posto é uma pasta irmã; numa coleção, `SaaS-dev4/` recebe um worktree de cada Git (`SaaS-dev4/frontend/`, `SaaS-dev4/backend/`) e as sessões se chamam `dev4 - SaaS · frontend`. Para voltar ao modelo de um worktree por tarefa, use `--posts none`. Prepare as pastas com `postos --apply`, depois de conferir a prévia do comando `postos`.

O posto nasce da **base remota**, nunca do HEAD do checkout da principal. O kit roda `git fetch origin` e usa `origin/<base-ref>` quando essa referência existe. Sem `--base-ref`, usa `origin/HEAD`. Sem remoto e sem `--base-ref`, recusa, porque a principal costuma estar numa branch de trabalho e o posto herdaria commits que não são dele. A branch de cada tarefa segue a mesma regra.

| Posto | Nome da sessão e da aba | Recebe |
| --- | --- | --- |
| principal | `principal - <projeto>` | Coordena, roda a verificação completa, faz push e abre PR. [Regras](regras-principal.md) |
| dev2 | `dev2 - <projeto>` | Tarefas pesadas: regra de negócio, migração, concorrência, integração, segurança. [Regras](regras-dev.md) |
| dev3 | `dev3 - <projeto>` | Tarefas leves: documentação, log, ajuste apontado numa revisão. [Regras](regras-dev.md) |
| auditor | `auditor - <projeto>` | Uma auditoria por vez, só quando pedida. [Regras](regras-auditor.md) |

### Como cada sessão abre

O kit abre cada sessão numa aba de terminal do Orca (`orca terminal create`), com o título `<posto> - <projeto>`, e roda nela o comando completo do agente. Com o **Claude Code**:

```text
claude -n "dev2 - meu-projeto" --permission-mode auto --append-system-prompt-file "<kit>/references/regras-dev.md" "Leia o arquivo <estado>/sessoes/dev2-meu-projeto.md e siga as instruções dele."
```

- `-n` dá o nome da sessão. É por ele que a principal acha o posto (`SendMessage`, `ListAgents`).
- `--permission-mode` é o mesmo em todas as sessões (padrão `auto`; mude com `init --permission-mode`). Com modos diferentes, as mensagens entre as sessões ficam retidas esperando aprovação.
- As regras do papel entram como prompt de sistema. Elas valem também depois de um `/clear`, o que não acontece quando vão só na primeira mensagem.
- O briefing da tarefa vai num arquivo na pasta de estado do kit (`status` mostra onde), lido na primeira mensagem.
- Quando o Orca fecha e reabre, ele restaura a aba e retoma a mesma conversa.

Com o **Codex** e o **Gemini CLI**, o comando é este:

```text
codex -s workspace-write -a on-request [-m <modelo>] [-c model_reasoning_effort=<esforço>] "Leia o arquivo <estado>/sessoes/dev2-meu-projeto.md e siga as instruções dele."
gemini --approval-mode auto_edit [-m <modelo>] -i "Leia o arquivo <estado>/sessoes/dev2-meu-projeto.md e siga as instruções dele."
```

Eles não têm nome de sessão nem prompt de sistema por arquivo. Por isso o nome fica no título da aba e na abertura do prompt, e as regras do papel vão no arquivo lido na primeira mensagem. Depois de limpar a conversa, peça para a sessão ler o arquivo de novo.

O modo de permissão da configuração vale para os três agentes:

| `permission_mode` | Claude | Codex | Gemini |
| --- | --- | --- | --- |
| `auto` (padrão) | `--permission-mode auto` | `-s workspace-write -a on-request` | `--approval-mode auto_edit` |
| `acceptEdits` | `--permission-mode acceptEdits` | `-s workspace-write -a on-request` | `--approval-mode auto_edit` |
| `default` | `--permission-mode default` | `-s workspace-write -a untrusted` | `--approval-mode default` |
| `plan` | `--permission-mode plan` | `-s read-only -a on-request` | `--approval-mode plan` |

O kit não usa `orca agent launch` para esses três agentes, porque esse comando não aceita nome, modo de permissão nem prompt de sistema. Com ele a sessão nascia sem nome e no modo padrão. Só o **Antigravity**, que não tem CLI de terminal, continua abrindo por `orca agent launch`, com o nome e as regras no prompt de abertura. O Gemini não aceita esforço na linha de comando: deixe só o modelo para ele na configuração.

Para achar uma sessão, procure primeiro pelo nome. Se não achar pelo nome, procure pelo ID.

### Atualizar uma orquestra que já está aberta

Sessões abertas por uma versão anterior do kit continuam sem nome e no modo padrão. Para corrigir, feche cada uma e reabra pelo kit, ou à mão, numa aba do Orca na pasta do posto:

1. Na aba do posto, encerre a sessão com `/exit`. Anote antes o ID da conversa se quiser continuar a mesma (`claude -r <id>`).
2. Reabra com o comando do agente acima, trocando nome, papel e caminho das regras. Para continuar a conversa anterior: no Claude, acrescente `-r <id>` logo depois de `claude`; no Codex, use `codex resume <id>` com os mesmos `-s` e `-a`; no Gemini, use `gemini --resume latest` com o mesmo `--approval-mode`.
3. Faça o mesmo com a principal, com `principal - <projeto>` e `regras-principal.md`.
4. Confira na principal que todas aparecem pelo nome (`ListAgents`) e que uma mensagem de teste chega sem pedir aprovação.

Cada posto instala as próprias dependências (`npm ci`, `composer install`). Nunca crie link para o `node_modules` ou o `vendor` de outra pasta: um `git worktree remove` segue o link e apaga as dependências da principal.

Ao abrir uma sessão de posto fixo, o kit atualiza no localkit do worktree cópias ignoradas de MEMORIA.md do projeto e do repositório, quando disponíveis. A sessão usa os caminhos relativos à própria pasta. As notas originais seguem na raiz de cada projeto.

Em um repositório, ficam as pastas irmãs `projeto-dev2/`, `projeto-dev3/` e `projeto-auditor/`. Em uma coleção, cada posto pode ter um worktree de front-end e outro de back-end em sua própria pasta. Ambos aparecem vinculados à pasta principal de coordenação no Orca.

Atribua a tarefa com `start tarefa-123 --target backend --post dev2 --brief briefing.md --apply`. O kit cria a branch no checkout fixo. Um posto ocupado, uma branch já existente ou alterações locais impedem a próxima atribuição. Use `complete` após verificar a entrega. Para auditor use `--post auditor --role auditor`.

### Barra de status padrão

O operador usa a barra de status para decidir se precisa trocar de fornecedor quando a conta chega ao limite. A rodada pode começar no Claude, continuar no Codex e depois no Gemini, conforme a configuração e a cota. A barra mostra os indicadores que cada ferramenta disponibiliza, inclusive os limites de 5 h ou da semana quando disponíveis.

```console
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py barra
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py barra --apply
```

| Agente | O que o kit grava | Mostra |
| --- | --- | --- |
| Claude Code | copia `assets/statusline.js` para `~/.claude/orquestra-statusline.js` e grava `statusLine` no `~/.claude/settings.json` | `Opus ·high │ 📁 projeto ⎇ branch │ ctx ██░░ 16% │ 💰 $1.20 │ 5h 40% ⟳2h10m │ 7d 12% ⟳4d │ #221 │ ⏱ 48m` |
| Codex | `tui.status_line` no `~/.codex/config.toml` | modelo com esforço, projeto, branch, contexto, custo estimado, limite de 5 h, limite semanal, PR e estado |
| Gemini CLI | `ui.footer.items` no `~/.gemini/settings.json` | modelo, pasta, branch, contexto, cota do dia e linhas alteradas |

- O comando mexe só na chave da barra e preserva o resto de cada arquivo, inclusive os comentários do `config.toml`.
- Uma barra que já existe é mantida, e a prévia mostra qual é. Para trocar, use `--force`. Para um agente só, use `--agents codex`.
- O Claude precisa de Node.js no host. O Codex e o Gemini não rodam script: eles têm uma lista fixa de itens, e o kit escolhe os equivalentes.
- A configuração é do usuário do host, não do projeto. Rode uma vez em cada máquina (no WSL, dentro do WSL) e reabra as sessões.
- Os itens do Codex foram conferidos no Codex 0.172 e os do Gemini no Gemini CLI 0.41. Numa versão que não conheça um item, ele é ignorado.

## 6. Abra a principal e execute uma tarefa

Use `principal --apply` para o Orca abrir a coordenadora na raiz global ou no checkout principal. Em projetos com vários agentes configurados, esse comando identifica o fornecedor ativo para o envio de tarefas. Se a Principal já estiver aberta, reutilize a sessão. No chat da Principal, você também pode escrever:

> Use a skill orquestra-portatil. Configure este projeto respeitando a estrutura Git e o ambiente local. Use os tickets e especificações que já temos. Mostre a prévia com os alvos, a ordem dos agentes e o limite de devs.

Crie um briefing curto, com escopo, resultado esperado e caminhos relativos para os documentos da tarefa. Envie apenas material permitido pelo projeto de trabalho. O arquivo é lido pelo kit, e seu conteúdo é passado ao agente escolhido.

```console
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py principal --agent claude --apply
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py start tarefa-123 --target backend --post dev2 --brief briefing-tarefa-123.md
```

Depois da prévia, repita com `--apply`. O executor usa o mesmo agente da Principal ativa. Se passar `--agent`, ele precisa coincidir com o fornecedor da rodada. Para uma revisão isolada, use outra chave de trabalho e `--role auditor` com a referência Git desejada no projeto. Para trabalhar com dez devs, configure `--max-workers 10` e encaminhe tarefas independentes. O limite considera reservas do kit nesse projeto e host. Sessões abertas diretamente no Orca ficam fora dessa contagem. A principal acompanha a fila, abre trabalhos que caibam no limite e adia os que disputam o mesmo código ou ambiente.

Worktrees isolam checkouts Git. Quando a tarefa levanta o sistema ou grava dados, use portas, bancos, volumes ou containers separados por checkout conforme as regras locais. Para o Claude Code, o modo de permissão vem da configuração (`permission_mode`, padrão `auto`). Para os outros agentes, configure no Orca permissões adequadas ao ambiente. [Worktrees no Orca](https://orca.dev/docs/model/worktrees) · [Permissões dos agentes no Orca](https://orca.dev/docs/agents/supported)

Para reservar e criar apenas o worktree, inclua a opção --prepare-only em start. Abra o agente depois com resume. Uma tarefa preparada ocupa vaga até ficar concluída.

## 7. Troque de fornecedor ou recupere uma tentativa

A orquestra usa vários agentes em paralelo e uma conta de cada vez por rodada. O motivo para manter outros fornecedores configurados é continuar o trabalho enquanto a cota da conta em uso se recupera. Durante a rodada, Principal, devs e auditor enviam tarefas, dúvidas e relatórios somente a sessões do mesmo agente. Essa regra vale também ao usar mensagens nativas do Orca ou da ferramenta. [Regra do fornecedor ativo](regras-fornecedor.md)

1. Ao atingir a cota, o agente registra uma passagem no `localkit/` e avisa o operador. A passagem inclui tarefa, posto, branch, SHA, alterações sem commit, testes e próxima ação.
2. O operador pausa os executores, encerra a Principal da rodada anterior e abre a nova Principal pelo Orca. Por exemplo, para passar do Claude ao Codex, execute o comando abaixo em um terminal comum.
3. Na nova rodada, releia a passagem e o arquivo `REGRAS-FORNECEDORES.md`. Retome no mesmo worktree com `resume`. A sessão nova reutiliza a pasta, a branch e os arquivos pendentes. O histórico de cada conversa segue disponível no fornecedor de origem.
4. Se quiser voltar ao Claude quando a cota se renovar, o operador usa o mesmo comando com `--agent claude`. O kit informa quando o agente escolhido estiver indisponível e espera a decisão do operador.

```console
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py status
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py principal --agent codex --operator-switch --previous-stopped --apply
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py resume tarefa-123 --brief localkit/passagem-tarefa-123.md --previous-stopped --apply
python3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py complete tarefa-123
```

Se o projeto já existia antes desta regra, rode `localkit --apply` com o kit novo para gravar a política dentro do projeto. Reabra a Principal pelo comando `principal --agent <agente> --apply` quando as sessões antigas tiverem sido pausadas. Os comandos de lançamento usam o registro da Principal neste host. Para sessões abertas por fora do kit, confirme o agente de destino antes de usar os comandos nativos de mensagem.

`complete` registra o término e libera uma vaga. Confira o estado da tarefa e feche a sessão pelo Orca quando apropriado. A pasta, a branch e os arquivos permanecem disponíveis.

Se a criação ou retomada perder a confirmação, confira o Orca e o `status`. `recover tarefa-123` procura o worktree pelo identificador da reserva. Se ele não existe, após conferir o host, use `recover tarefa-123 --absent` para liberar a reserva. Se a incerteza for sobre qual agente abriu na retomada, confira a sessão no Orca e use `recover tarefa-123 --observed-agent codex`. O estado fica na pasta mostrada por `status`, fora do Git. Cada host guarda seu próprio estado. Confirme a operação antes de liberar um bloqueio de processo interrompido.

Se o agente estiver num serviço em nuvem sem acesso ao terminal desse Orca, as instruções da skill podem ser lidas ali e a etapa de operação deve ocorrer no host local ou remoto conectado onde está o checkout.

## 8. Confira a versão

Use `doctor` para conferir host, versões e detecção dos agentes. No caso de falha, confira se o Orca está aberto e se o terminal pertence ao host do projeto. A versão inicial usa a interface observada no Orca 1.4.292 do Windows. O kit usa os mesmos comandos documentados no WSL e no macOS. Na versão inicial, a suíte executou em Windows e WSL. Um teste real no Orca para Windows criou e associou o worktree de um repositório filho ao workspace da coleção, sem iniciar um agente. O host Orca do WSL e o macOS não passaram por teste de ponta a ponta. A troca entre agentes autenticados foi simulada na suíte.
