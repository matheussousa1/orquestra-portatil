# Orquestra Portátil

Orquestração de tarefas no Orca para quem usa Claude Code, Codex e Google Antigravity ou Gemini CLI em projetos diferentes. Um kit para Windows, WSL 2 e macOS, com Python e Git no host de trabalho.

- A principal coordena a partir da pasta global do projeto.
- Cada tarefa de implementação recebe um worktree próprio na raiz Git correta. Um auditor pode atuar sob demanda.
- A ordem dos agentes e o número de devs simultâneos são configuráveis. A troca de fornecedor reaproveita o worktree e inicia outra conversa com um resumo curto.
- O kit aceita a documentação que já existe. SDD é opcional. A pasta local `localkit/` guarda orientação curta e passagens úteis, fora do Git.

## Comece aqui

Clone o kit ao lado do projeto. Abra um terminal Orca **na pasta do projeto e no host em que ele roda**. Mantenha duas pastas distintas, uma com este kit e outra com o código.

```text
git clone https://github.com/matheussousa1/orquestra-portatil.git
```

[Manual de instalação e utilização](skills/orquestra-portatil/references/manual.md) · [Skill para os agentes](skills/orquestra-portatil/SKILL.md)

## Requisitos

Git, Python 3.10+ e Orca com `repo add --kind`, `worktree create` e `agent launch`. Cada agente precisa de instalação e autenticação no host em que executará. Em Windows e macOS, use Orca nativo. Em WSL, use um **host WSL 2 registrado no Orca do Windows**. [Instalação do Orca](https://orca.dev/docs/install) · [Hosts WSL](https://orca.dev/docs/wsl-hosts)

## Como o kit guarda a continuidade

Configuração guiada pela skill, diagnóstico, instalação no projeto, abertura da principal, criação de worktrees por tarefa, limite local de devs e passagem assistida entre agentes. Contexto e histórico completo das conversas ficam nos fornecedores. O `localkit/` guarda notas de trabalho no diretório do projeto, fora da configuração dos fornecedores. O registro de vagas e worktrees fica no host que executa as tarefas. O manual explica como levar as notas a outra máquina pelos canais autorizados.

Use a tag `v0.2.0` para reproduzir esta versão. O kit é distribuído sob a [licença MIT](LICENSE).
