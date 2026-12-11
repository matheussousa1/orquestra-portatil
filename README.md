# Orquestra Portátil

Orquestração de sessões no Orca para quem usa Claude Code, Codex e Google Antigravity ou Gemini CLI. Um kit para Windows, WSL 2 e macOS, com Python e Git no host de trabalho.

O modelo é o de **postos fixos**: uma sessão principal e postos permanentes, cada um na sua pasta e com o seu nome.

```text
Projetos/
├── meu-projeto/            principal - meu-projeto   (checkout principal)
├── meu-projeto-dev2/       dev2 - meu-projeto        (tarefas pesadas)
├── meu-projeto-dev3/       dev3 - meu-projeto        (tarefas leves)
└── meu-projeto-auditor/    auditor - meu-projeto     (só quando pedido)
```

- Os postos são worktrees Git **irmãos** do projeto, nunca uma pasta `.worktree/` dentro dele. Nascem da base remota (`origin/<base>`), nunca do HEAD da principal.
- A pasta do posto é reaproveitada. Cada tarefa recebe uma branch nova nela.
- Cada sessão abre com o nome `<posto> - <projeto>`, no mesmo modo de permissão das outras, e com as regras do seu papel: [principal](skills/orquestra-portatil/references/regras-principal.md), [dev](skills/orquestra-portatil/references/regras-dev.md) e [auditor](skills/orquestra-portatil/references/regras-auditor.md).
- A principal distribui, só com o OK da pessoa, e é a única que roda a verificação completa, faz push e abre PR, uma de cada vez.
- Cada rodada usa um só fornecedor. Quando a conta chega à cota, o operador abre a nova Principal no Orca e retoma as tarefas com uma passagem salva. Claude conversa só com Claude, Codex com Codex e a ferramenta Google escolhida com sessões dela. [Regra do fornecedor ativo](skills/orquestra-portatil/references/regras-fornecedor.md)
- O kit aceita a documentação que já existe. A pasta `localkit/`, fora do Git, guarda notas curtas e passagens.

Todas as sessões mostram a mesma barra de status (modelo, pasta, branch, contexto, custo e limites de 5 h e da semana) no Claude, no Codex e no Gemini: `barra --apply`, uma vez por máquina.

Quantos devs quiser: `init --posts dev2,dev3,dev4,auditor` ou, depois, `postos --add dev5`. Funciona nos três layouts: repositório, monorepo e coleção (pasta global com vários Gits, em que cada posto recebe um worktree de cada Git). Para um projeto que prefere um worktree por tarefa, use `init --posts none`.

## Comece aqui

Clone o kit ao lado do projeto. Abra um terminal Orca **na pasta do projeto e no host em que ele roda**.

```text
git clone https://github.com/matheussousa1/orquestra-portatil.git
cd meu-projeto
py -3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py init --layout repo --providers claude,codex,gemini --base-ref main --apply
py -3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py postos --apply
py -3 ../orquestra-portatil/skills/orquestra-portatil/scripts/orquestra.py principal --agent claude --apply
```

No macOS e no WSL, use `python3` no lugar de `py -3`. Cada comando sem `--apply` mostra antes uma prévia do que vai fazer.

[Manual de instalação e utilização](skills/orquestra-portatil/references/manual.md) · [Skill para os agentes](skills/orquestra-portatil/SKILL.md)

## Requisitos

Git, Python 3.10+ e Orca com `repo add --kind`, `worktree set`, `terminal create` e `agent launch`. Claude Code, Codex e Gemini abrem numa aba de terminal com o comando completo (nome, modo de permissão e regras do papel). O Antigravity abre por `agent launch`. Cada agente precisa de instalação e autenticação no host em que executará. Em Windows e macOS, use o Orca nativo. Em WSL, use um **host WSL 2 registrado no Orca do Windows**. [Instalação do Orca](https://orca.dev/docs/install) · [Hosts WSL](https://orca.dev/docs/wsl-hosts)

## Como o kit guarda a continuidade

O registro dos postos e das tarefas fica no host que as executa. O contexto e o histórico das conversas ficam nos fornecedores. O `localkit/` guarda notas, passagens e uma cópia da regra de fornecedores no diretório do projeto. O manual explica como levar as notas a outra máquina pelos canais autorizados.

Use a tag `v0.5.0` para reproduzir esta versão. O kit é distribuído sob a [licença MIT](LICENSE).
