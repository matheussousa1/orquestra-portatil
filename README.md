# Orquestra Portátil

Várias sessões de IA trabalhando no mesmo projeto ao mesmo tempo, sem pisar uma na outra. Uma sessão **principal** conversa com você e distribui as tarefas, e **postos** fixos (`dev2`, `dev3`, `auditor`) executam, cada um na sua pasta e com o seu nome. Feito para o [Orca](https://orca.dev): é ele que cria as pastas, registra os projetos e abre cada sessão numa aba com nome. Funciona com Claude Code, Codex e Google Antigravity ou Gemini CLI, em Windows, WSL 2 e macOS.

```text
Projetos/
├── orquestra-portatil/     este kit
├── meu-projeto/            principal - meu-projeto   (você conversa aqui)
├── meu-projeto-dev2/       dev2 - meu-projeto        (tarefas pesadas)
├── meu-projeto-dev3/       dev3 - meu-projeto        (tarefas leves)
└── meu-projeto-auditor/    auditor - meu-projeto     (só quando você pede)
```

## Passo a passo

Você faz duas coisas. A principal faz o resto.

**1. Clone o kit na pasta onde ficam os seus projetos**, ao lado deles:

```text
cd Projetos
git clone https://github.com/matheussousa1/orquestra-portatil.git
```

**2. No Orca, abra um terminal na pasta do projeto, inicie o agente (por exemplo, `claude`) e cole:**

> Leia `../orquestra-portatil/skills/orquestra-portatil/SKILL.md` e monte a orquestra neste projeto.

A principal trabalha em três fases:

1. **Pergunta**, numa mensagem só, o que ela precisa saber: quantos devs, se você quer auditor (ela explica o que ele faz), a branch base, os agentes e o modo de permissão. Cada pergunta vem com a recomendação dela.
2. **Simula** a montagem sem criar nada: a árvore de pastas como vai ficar no disco, o nome e o modelo de cada sessão, o que vai para o Orca. E pergunta: *"É isso que você quer? Posso aplicar?"*
3. **Só com o seu sim**, aplica, abre as sessões no Orca e te diz cada passo. Se algo travar, ela para, explica e recomenda o que fazer.

Se faltar algo na máquina (Git, Python 3.10+, o [Orca](https://orca.dev/docs/install) ou o agente autenticado), ela diz o que instalar. No WSL, use um [host WSL 2 registrado no Orca do Windows](https://orca.dev/docs/wsl-hosts).

## Prompts prontos para a principal

Cole e troque o que está entre `< >`.

**Mandar uma tarefa**

> Tarefa `<ID>`: `<título>`. `<texto da tarefa ou link do ticket>`. Fora do escopo: `<o que não mexer>`. Classifique o peso, me diga para qual posto vai e com qual modelo, e espere o meu OK.

**Liberar o envio** (nada vai a um posto sem isso)

> Pode mandar.

**Ver como está tudo**

> Como estamos? Status de cada posto, PRs abertas, o que espera a minha decisão e o que você recomenda fazer agora.

**Pedir auditoria** (para tarefa de risco: dados pessoais, autorização, concorrência, migração)

> Manda a tarefa `<ID>` para o auditor, branch `<branch>`, SHA `<sha>`.

**Abrir a PR**

> Rode a verificação completa da tarefa `<ID>` e, se passar, faça o push e abra a PR com a saída dos testes na descrição. Me mande o link.

**Corrigir o que a revisão apontou**

> A revisão da PR `<número>` pediu `<resumo>`. Mande para o dev que fez a tarefa, corrija a classe toda e não só o exemplo, e me avise quando passar.

**Trocar de fornecedor quando a cota acabar**

> A cota acabou. Salve a passagem de cada tarefa aberta no `localkit/` (tarefa, posto, branch, SHA, testes, próximo passo) e me diga o comando para abrir a nova principal.

**Depois de um `/clear`**

> Releia as regras do seu papel, o `localkit/MEMORIA.md` e o `localkit/REGRAS-FORNECEDORES.md`, e me diga onde paramos.

## As regras que valem em todas as sessões

O kit põe essas regras em cada sessão ao abri-la ([principal](skills/orquestra-portatil/references/regras-principal.md), [dev](skills/orquestra-portatil/references/regras-dev.md), [auditor](skills/orquestra-portatil/references/regras-auditor.md), [fornecedor](skills/orquestra-portatil/references/regras-fornecedor.md)). O resumo:

- **Nome e ID.** Toda sessão tem o nome `<posto> - <projeto>` (ex.: `dev2 - vestbem`), na sessão e na aba. Ela também tem um ID: o da sessão do agente, o `orca_session_id` e o handle `term_...` do Orca. Para achar uma sessão, procure primeiro pelo nome e, se não achar, pelo ID. Nunca abra um posto sem nome, nem na pasta de outro posto.
- **Mesmo modo de permissão.** Todas as sessões abrem no mesmo modo (`auto` por padrão). Com modos diferentes, as mensagens entre elas ficam retidas esperando aprovação.
- **Nada sem o seu OK.** A principal não manda tarefa a um posto sem você liberar, e toda decisão que ela traz vem com a recomendação dela e o motivo.
- **Uma verificação de cada vez.** A suíte completa, os testes com banco e o pré-PR rodam só na principal, um por vez, porque a memória e o banco de teste são compartilhados. Os devs rodam só os testes do que mudaram.
- **Pesada no dev2, leve no dev3.** Com mais devs, a principal distribui entre os livres e nunca põe duas tarefas que mexem nos mesmos arquivos, na mesma migração ou no mesmo ambiente ao mesmo tempo.
- **Correção volta para quem fez.** Um ajuste pedido na revisão vai ao dev que escreveu a tarefa.
- **Auditor só quando pedido**, ou quando a tarefa tem risco real.
- **Um fornecedor por rodada.** Claude conversa só com Claude, Codex com Codex, Google com Google. Quando a cota acaba, quem troca é você, nunca o agente; o trabalho continua pela passagem salva no `localkit/`.
- **Nunca matar processo por nome ou padrão.** Cada sessão para só o PID ou a porta que ela mesma abriu; um kill por padrão derruba os servidores das outras sessões.
- **Cada posto instala as próprias dependências.** Nunca crie link para o `node_modules` ou o `vendor` de outra pasta: um `git worktree remove` segue o link e apaga as dependências da principal.

Na montagem, a principal também oferece um bloco curto para as suas instruções globais (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md` ou `~/.gemini/GEMINI.md`), para as regras de nome e ID e o pedido de recomendação valerem até numa sessão aberta à mão: [regras-globais.md](skills/orquestra-portatil/references/regras-globais.md).

**Modelo e `/clear`.** Antes de cada tarefa, a principal te diz numa linha o posto, o modelo e o que digitar naquela aba, por exemplo: *"Pesada, vai para o `dev2`. Nessa aba, digite `/clear` e `/model opus`."* O `/clear` vem sempre entre uma tarefa e outra. Pesada e auditoria vão no modelo mais forte; leve, no mais barato.

## Comandos

A principal roda estes comandos por você; eles ficam aqui para consulta. Rode de dentro da pasta do projeto. No macOS e no WSL, use `python3` no lugar de `py -3`. **Sem `--apply`, todo comando só mostra a prévia.**

```text
py -3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py doctor
py -3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py init --layout repo --providers claude,codex,gemini --base-ref main --apply
py -3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py postos --apply
py -3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py barra --apply
py -3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py principal --agent claude --apply
```

| Comando | Para quê |
| --- | --- |
| `doctor` | Confere o sistema, o Orca e os agentes instalados. |
| `init` | Cria a configuração do projeto (`.orquestra.json`). |
| `postos` | Cria as pastas `dev2`, `dev3` e `auditor` a partir de `origin/<base>`. `--add dev5` cria mais um. |
| `barra` | Põe a mesma barra de status (modelo, branch, contexto, custo, limites de 5 h e da semana) no Claude, no Codex e no Gemini. Uma vez por máquina. |
| `principal` | Abre a principal com nome, modo e regras. |
| `start <tarefa> --post dev2` | Cria a branch da tarefa no posto e abre a sessão dele. |
| `resume <tarefa>` | Retoma a tarefa no mesmo posto, por exemplo depois de trocar de fornecedor. |
| `status` / `complete <tarefa>` / `recover <tarefa>` | Mostra as reservas, libera o posto ao fim da tarefa, reconcilia uma tentativa interrompida. |

**Layouts:** `--layout repo` para um repositório, `--layout monorepo` para um repositório com vários alvos, `--layout colecao` para uma pasta com vários Gits (cada posto recebe um worktree de cada Git). **Quantos devs quiser:** `init --posts dev2,dev3,dev4,auditor`. **Um worktree por tarefa** em vez de postos fixos: `init --posts none`.

## Mais detalhes

- [Manual de instalação e utilização](skills/orquestra-portatil/references/manual.md): tabela de modos de permissão por agente, atualizar uma orquestra já aberta, troca de fornecedor passo a passo.
- [Skill para os agentes](skills/orquestra-portatil/SKILL.md).
- **Onde fica o quê:** os postos e as tarefas ficam registrados no host; as conversas, em cada fornecedor; as notas curtas e as passagens, no `localkit/` do projeto, fora do Git.

Use a tag `v0.6.0` para reproduzir esta versão. O kit é distribuído sob a [licença MIT](LICENSE).
