# Bloco para as instruções globais da pessoa

A principal oferece este bloco na montagem e só grava com o OK da pessoa. Ele vale em todos os projetos dela, até numa sessão aberta à mão, fora do kit.

Onde gravar, por agente (acrescente ao fim do arquivo; crie se não existir; nunca apague o que já está lá):

| Agente | Arquivo |
| --- | --- |
| Claude Code | `~/.claude/CLAUDE.md` |
| Codex | `~/.codex/AGENTS.md` |
| Gemini CLI | `~/.gemini/GEMINI.md` |

Se o arquivo já tiver uma seção `## Orquestra de sessões`, não duplique: mostre a diferença e pergunte.

```markdown
## Orquestra de sessões: nomes e IDs

- Toda sessão de uma orquestra tem o nome do seu posto: `principal`, `devX` (dev2, dev3...) e `auditorX` (auditor, auditor2...), no formato `<posto> - <projeto>` (ex.: `dev2 - meu-projeto`), na sessão e na aba.
- Cada sessão também tem um ID (sessão do agente, `orca_session_id`, handle `term_...` do Orca).
- Para achar uma sessão: primeiro pelo nome; se não achar pelo nome, sempre pelo ID.
- Nunca abrir um posto sem nome nem na pasta de outro posto.

## Sugestões

- Em toda resposta com decisão, status, plano ou pergunta, trazer a recomendação, a ordem e o porquê. Não entregar só opções ou perguntas sem dizer o que eu faria.
```
