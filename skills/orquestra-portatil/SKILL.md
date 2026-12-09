---
name: orquestra-portatil
description: Configura, inicia ou retoma trabalhos em projetos locais com Orca, Git worktrees e Claude Code, Codex, Antigravity ou Gemini CLI. Use para organizar a sessão principal, encaminhar tasks a devs ou preparar a passagem entre agentes.
---

# Orquestra Portátil

Abra o [manual de uso](references/manual.md) na seção que corresponde ao pedido. Execute comandos a partir do host do projeto e use `scripts/orquestra.py` ao lado desta skill. Faça prévia antes de criar configuração ou abrir sessões quando a operação ainda estiver em levantamento.

## Primeiro uso

1. Descubra a raiz Git real e identifique a topologia. Repositório único, monorepo ou pasta global com vários repositórios. Em WSL, abra terminal no host WSL 2 e use os caminhos Linux do projeto.
2. Consulte apenas as instruções aplicáveis já existentes, como `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` ou README. Em uma tarefa concreta, use o ticket, briefing ou especificação aprovado. SDD é opcional. Evite ler todo o acervo do projeto para abrir a orquestra.
3. Detecte as ferramentas com `doctor`. Pergunte em conjunto apenas o que faltar sobre agentes autorizados e ordem de troca, alvos, número de devs, branch base e se pode usar o setup do Orca. Apresente a prévia de `init`. Use `--apply` para executar as escolhas já autorizadas.
4. Abra a principal na raiz do projeto ou da coleção. Para tarefas de implementação, use `start` com alvo exato. Em monorepo, a sessão inicia na raiz Git do worktree e o briefing fixa as subpastas do escopo. Separe tarefas que disputam os mesmos arquivos, migrações ou recursos de ambiente.

## Retomada

- Trabalhe na mesma pasta e branch da tarefa. Peça ou confirme a interrupção do editor anterior e reúna escopo, alterações sem commit, SHA, testes, bloqueios e próxima ação em um arquivo curto. Use `resume` com a confirmação de que o executor anterior parou. Remeta os documentos pertinentes por caminho. Preserve o histórico do fornecedor original.
- Se o Orca não confirmar uma operação, consulte `status` e o estado real do Orca. Use `recover` antes de repetir. `complete` libera a vaga depois da entrega e preserva o worktree.
- Respeite as regras do projeto e da empresa para código, credenciais, serviços externos, Git e publicação. Separe recursos de teste quando rodar tarefas simultâneas. O limite local não inclui sessões abertas manualmente.
