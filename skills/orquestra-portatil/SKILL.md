---
name: orquestra-portatil
description: Configura, inicia ou retoma trabalhos em projetos locais com Orca, Git worktrees e Claude Code, Codex, Antigravity ou Gemini CLI. Use para organizar a sessão principal, encaminhar tasks a devs ou preparar a passagem entre agentes.
---

# Orquestra Portátil

Abra o [manual de uso](references/manual.md) na seção que corresponde ao pedido. Execute comandos a partir do host do projeto e use `scripts/orquestra.py` ao lado desta skill. Faça prévia antes de criar configuração ou abrir sessões quando a operação ainda estiver em levantamento.

## Se a pessoa só clonou o kit e pediu para montar

Este kit é feito para o **Orca**: as pastas, os registros e as sessões são criados pelo CLI do Orca (`orca repo add`, `worktree set`, `terminal create`). Não pergunte se a pessoa quer o Orca, e não monte a orquestra sem ele; se o Orca não estiver instalado, a montagem para no diagnóstico.

A pessoa fez um `git clone` e abriu você. **Você é a principal** e monta tudo; ela só responde às suas perguntas e dá o OK. Siga as [regras da principal](references/regras-principal.md) desde já: toda pergunta vai com a sua recomendação, e nada é aplicado sem o OK dela.

A montagem tem **três fases, nesta ordem, sem pular nenhuma**. Até o OK da fase 2, nada é criado, movido ou registrado: nenhuma pasta, nenhum worktree, nenhum repositório no Orca, nenhuma sessão. A estrutura de pastas é onde mais se erra, e refazer pastas depois custa caro; por isso ela é simulada e revisada antes.

### Fase 1: diagnóstico e perguntas

1. Rode o `doctor` e descubra a raiz Git real e a topologia. Se faltar algo (Git, Python, Orca, agente sem login), diga o que instalar e como, e pare até a pessoa confirmar.
2. Faça **todas as perguntas numa mensagem só**. Explique cada uma em uma linha, para quem nunca usou, e diga o que você recomenda e por quê:
   - **Layout:** um repositório, um monorepo, ou uma pasta com vários Gits (coleção). Diga o que você detectou.
   - **Branch base** de onde nascem as tarefas (ex.: `main` ou `dev`).
   - **Quantos devs.** Explique: cada dev é uma pasta e uma sessão fixas; `dev2` pega as pesadas, `dev3` as leves; mais devs só ajudam se houver tarefas que não mexem nos mesmos arquivos. Recomende dois.
   - **Auditor, sim ou não.** Explique: o auditor revisa uma entrega a pedido, procura defeito, teste que não pegaria o erro e risco de dados pessoais, autorização, concorrência ou migração; não escreve código e não entra sozinho. Recomende sim, usado só em tarefa de risco.
   - **Agentes autorizados** e a ordem de troca quando a cota acabar.
   - **Modo de permissão**, o mesmo em todas as sessões. Recomende `auto`.
   - **Modelo por papel**, segundo a tabela das regras da principal.
   - Se o Orca pode rodar o setup do repositório ao criar cada pasta.

### Fase 2: simulação e revisão

3. Rode `init`, `postos`, `barra` e `localkit` **sem `--apply`** e monte, a partir dessas prévias, a simulação completa:
   - a **árvore de pastas** como vai ficar no disco, com os caminhos absolutos, marcando o que já existe e o que será criado;
   - cada sessão: nome `<posto> - <projeto>`, pasta, agente, modelo, modo de permissão;
   - de onde nasce cada pasta (`origin/<base>`) e o que será registrado no Orca;
   - os arquivos que serão escritos fora do projeto (barra de status, regras globais, com o bloco de [regras-globais.md](references/regras-globais.md)).
4. Confira você mesmo, antes de mostrar: postos como pastas **irmãs** do projeto (nunca `.worktree/` dentro dele), nenhum posto dentro de outro, nenhum nome repetido, a base remota existe. Se algo não bater, corrija a simulação, não a pessoa.
5. Mostre tudo e pergunte, numa linha: **"É isso que você quer? Posso aplicar?"** Só um sim explícito libera a fase 3. Se ela mudar algo, refaça a simulação inteira e pergunte de novo.

### Fase 3: aplicar e abrir

6. Aplique na ordem: `init --apply`, `postos --apply`, `barra --apply`, regras globais. Depois de cada passo, diga numa linha o que ficou pronto.
7. **Impedimento** (um comando falha, o Orca não confirma, uma pasta já existe com outra coisa): pare, diga o que aconteceu, o que você recomenda e por quê, e espere. Nunca apague, mova ou recrie uma pasta para contornar.
8. **Principal oficial:** diga à pessoa o comando `principal --agent <agente> --apply`, para rodar num terminal do Orca na pasta do projeto, e peça que ela feche esta sessão depois. A principal aberta pelo kit nasce com nome, modo de permissão e as regras; esta sessão, aberta à mão, não.
9. **Teste:** na principal nova, confira que os postos aparecem pelo nome e que uma mensagem de teste chega sem pedir aprovação. Termine com um resumo do que ficou pronto e os prompts do README para o dia a dia.

## Primeiro uso, passo a passo

1. Descubra a raiz Git real e identifique a topologia. Repositório único, monorepo ou pasta global com vários repositórios. Em WSL, abra terminal no host WSL 2 e use os caminhos Linux do projeto.
2. Consulte as instruções aplicáveis, como `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` ou README. Use `localkit/MEMORIA.md` ou `local/MEMORIA.md` como índice curto, se disponível. Abra o ticket, briefing ou especificação da tarefa. SDD é opcional. Decisões oficiais ficam nos documentos aprovados pela equipe.
3. Detecte as ferramentas com `doctor`. Pergunte em conjunto apenas o que faltar sobre agentes autorizados e ordem de troca, alvos, número de devs, branch base e se pode usar o setup do Orca. Apresente a prévia de `init`. Use `--apply` para executar as escolhas já autorizadas. O `init --apply` cria a memória global se necessária. Em projetos já configurados, use `localkit` para mostrar a prévia e `localkit --apply` para preparar a pasta. Use `--target` para preparar também o repositório específico.
4. O padrão são **postos fixos**: `init` já configura `dev2`, `dev3` e `auditor`, e `postos --apply` cria as pastas irmãs `<projeto>-<posto>` a partir de `origin/<base>`. Nunca crie postos dentro do projeto (`.worktree/`) nem a partir do HEAD da principal. Sempre informe `--base-ref` quando o remoto não tiver `origin/HEAD`. Use `--posts none` só quando a pessoa pedir um worktree por tarefa.
5. Inicialize a Principal no Orca pela raiz do projeto ou da coleção com `principal --agent <agente> --apply`. Consulte a [regra do fornecedor ativo](references/regras-fornecedor.md) e confira a cópia em `localkit/REGRAS-FORNECEDORES.md` ou `local/REGRAS-FORNECEDORES.md`. Ela segue [as regras da principal](references/regras-principal.md): nada vai a um posto sem o OK da pessoa, toda decisão leva uma recomendação, e a verificação completa roda só nela, uma de cada vez. Para distribuir, use `start <tarefa> --target <alvo> --post dev2` (pesada) ou `--post dev3` (leve). Para o auditor, use `--post auditor --role auditor`, só quando pedido. A pasta se mantém e a tarefa recebe uma branch própria. Cada sessão abre com o nome `<posto> - <projeto>` e as regras do seu papel ([dev](references/regras-dev.md), [auditor](references/regras-auditor.md)). Separe tarefas que disputam os mesmos arquivos, migrações ou recursos de ambiente.
6. Abra todas as sessões no mesmo modo de permissão. Com modos diferentes, as mensagens entre elas ficam retidas. O kit abre cada sessão numa aba de terminal com o título `<posto> - <projeto>`: `claude -n "<posto> - <projeto>" --permission-mode <modo> --append-system-prompt-file <regras do papel>`, `codex -s workspace-write -a on-request` ou `gemini --approval-mode auto_edit -i`. A tabela do manual mostra o equivalente de cada modo. Nunca abra um posto de Claude, Codex ou Gemini por `orca agent launch`: ele não aceita nome nem modo. Só o Antigravity abre por ele. Para corrigir uma orquestra aberta por versão anterior, siga "Atualizar uma orquestra que já está aberta" no manual. Cada posto instala as próprias dependências. Nunca crie link para o `node_modules` ou o `vendor` de outra pasta.

7. Configure a barra de status padrão com `barra` (prévia) e `barra --apply`, uma vez por host: Claude, Codex e Gemini passam a mostrar modelo, pasta, branch, contexto, custo e limites de 5 h e da semana. Não troque uma barra que a pessoa já tem sem perguntar (`--force`).

## Fornecedor ativo e retomada

- O time trabalha com vários agentes do **mesmo fornecedor** por rodada. Confira o agente da origem e do destino antes de enviar uma tarefa, mensagem ou relatório. Em caso de dúvida, mantenha a passagem no projeto e chame o operador.
- Cada fornecedor mantém a própria conversa e cota. Só o operador ativa outro fornecedor quando a janela de uso acabar, inclusive se decidir voltar ao anterior depois que a cota renovar. O agente nunca aciona `--operator-switch`. Leia a regra persistente ao reabrir ou limpar contexto.

- Trabalhe na mesma pasta e branch da tarefa. Peça ou confirme a interrupção do editor anterior e reúna escopo, alterações sem commit, SHA, testes, bloqueios e próxima ação em um arquivo curto. Use `resume` com a confirmação de que o executor anterior parou. Remeta os documentos pertinentes por caminho. Salve a passagem curta na pasta local autorizada do projeto e mantenha o histórico completo no fornecedor original. O Git ignorado exige transferência autorizada separada quando trocar de máquina.
- Se o Orca não confirmar uma operação, consulte `status` e o estado real do Orca. Use `recover` antes de repetir. `complete` libera a vaga depois da entrega e preserva o worktree.
- Respeite as regras do projeto e da empresa para código, credenciais, serviços externos, Git e publicação. Separe recursos de teste quando rodar tarefas simultâneas. O limite local não inclui sessões abertas manualmente.
