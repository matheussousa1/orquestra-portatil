"""Kit de orquestração local para projetos e worktrees do Orca."""

import argparse
from contextlib import contextmanager
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile


VERSION = "0.5.0"
MEMORY_DIRS = ("localkit", "local")
MEMORY_FILE = "MEMORIA.md"
PROVIDER_POLICY_FILE = "REGRAS-FORNECEDORES.md"
MANAGED_POLICY = "<!-- Gerado pelo Orquestra Portátil. Fonte: references/regras-fornecedor.md. -->\n"
CONFIG = ".orquestra.json"
AGENTS = ("claude", "codex", "antigravity", "gemini")
DEFAULT_POSTS = "dev2,dev3,auditor"
RULES_DIR = Path(__file__).resolve().parent.parent / "references"
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
PERMISSION_MODES = ("auto", "default", "acceptEdits", "plan")
PLAIN_ARGUMENT = re.compile(r"[A-Za-z0-9_./:=-]+\Z")


MEMORY_TEMPLATE = """# Memória local do projeto

Documentos de equipe, especificações e tickets continuam sendo as referências de trabalho.
Registre aqui apenas fatos úteis para retomar o projeto sem reler o histórico.

## Onde começar

- Instruções e documentos vigentes:
- Rotina de início e comandos de verificação:

## Decisões recorrentes

- Decisão confirmada, referência e condição para revisar:
"""

HANDOFF_TEMPLATE = """# Passagem

- Tarefa e referência:
- Repositório, branch e SHA:
- Alterações locais:
- Testes executados e resultado:
- Próximo passo e impedimentos:
"""


class KitError(Exception):
    pass


def identifier(value):
    if not IDENTIFIER.fullmatch(value):
        raise KitError(f"Use um identificador de até 64 letras, números, hífens ou sublinhados: {value!r}")
    return value


def contained(root, relative):
    path = Path(relative)
    if path.is_absolute() or path.drive or ".." in path.parts:
        raise KitError(f"Informe um caminho relativo a {root}: {relative}")
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root):
        raise KitError(f"O caminho aponta para fora do projeto: {relative}")
    return resolved


def execute(argv, *, cwd=None):
    try:
        result = subprocess.run(argv, cwd=cwd, capture_output=True, encoding="utf-8",
                                errors="replace", timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise KitError(f"Falha ao executar {Path(argv[0]).name}: {type(error).__name__}. "
                       "Confira a operação no host antes de tentar novamente.") from error
    return result


def git_root(directory):
    if not directory.is_dir():
        raise KitError(f"Pasta inexistente: {directory}")
    result = execute(["git", "rev-parse", "--show-toplevel"], cwd=directory)
    if result.returncode:
        raise KitError(f"A pasta não pertence a um checkout Git: {directory}")
    return Path(result.stdout.strip()).resolve()


def host_kind():
    system = platform.system()
    if system == "Linux" and ("microsoft" in platform.release().lower() or "WSL_INTEROP" in os.environ):
        return "WSL"
    return {"Darwin": "macOS", "Windows": "Windows"}.get(system, system)


def orca_executable():
    if os.environ.get("ORCA_CLI_COMMAND"):
        return os.environ["ORCA_CLI_COMMAND"]
    if os.environ.get("ORCA_DEV_REPO_ROOT"):
        return "orca-dev"
    return "orca-ide" if platform.system() == "Linux" else "orca"


def orca(*args):
    result = execute([orca_executable(), *args, "--json"])
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise KitError(f"Resposta sem JSON do Orca para {' '.join(args[:2])}. Confira a versão e o host.") from error
    if result.returncode or payload.get("ok") is not True:
        detail = payload.get("error", {})
        code = detail.get("code", "erro") if isinstance(detail, dict) else "erro"
        raise KitError(f"Orca {' '.join(args[:2])}: {code}. Confira o runtime e o estado da operação.")
    return payload.get("result", {})


def providers(raw):
    if not isinstance(raw, list) or not raw or any(agent not in AGENTS for agent in raw) or len(raw) != len(set(raw)):
        raise KitError("Configure uma lista ordenada de agentes distintos: " + ", ".join(AGENTS))
    return raw


def assignments(values):
    result = {}
    for item in values:
        name, separator, path = item.partition("=")
        identifier(name)
        if not separator or not path or name in result:
            raise KitError(f"Informe um alvo único no formato nome=caminho: {item}")
        result[name] = Path(path).as_posix()
    return result


def validate(root, config):
    if config["schema"] != 1 or config["layout"] not in {"repo", "colecao", "monorepo"}:
        raise KitError("Schema ou estrutura de projeto desconhecida.")
    providers(config["providers"])
    fixed = config.get("posts", [])
    if not isinstance(fixed, list) or len(set(fixed)) != len(fixed):
        raise KitError("A lista de postos deve conter nomes únicos.")
    for post in fixed:
        if not re.fullmatch(r"(?:dev[1-9][0-9]*|auditor(?:[1-9][0-9]*)?)", post):
            raise KitError(f"Posto inválido: {post}. Use dev2, dev3 ou auditor.")
    memory_dir(config)
    if config.get("permission_mode", "auto") not in PERMISSION_MODES:
        raise KitError("permission_mode deve ser um de: " + ", ".join(PERMISSION_MODES))
    if type(config["max_workers"]) is not int or config["max_workers"] < 1:
        raise KitError("O limite de devs precisa ser um inteiro positivo.")
    if not isinstance(config["setup_hooks"], bool) or not isinstance(config["models"], dict):
        raise KitError("setup_hooks deve ser booleano e models deve ser um objeto.")
    base = config["base_ref"]
    if base is not None and (not isinstance(base, str) or not base or base.startswith("-")):
        raise KitError("Informe uma referência Git válida ou use a base padrão do Orca.")
    targets = config["targets"]
    if not isinstance(targets, dict) or not targets:
        raise KitError("Configure pelo menos um alvo.")
    if config["layout"] != "colecao" and git_root(root) != root:
        raise KitError("Use a raiz Git real para configurar um repositório ou monorepo.")
    for name, relative in targets.items():
        identifier(name)
        path = contained(root, relative)
        expected = path if config["layout"] == "colecao" else root
        if git_root(path) != expected:
            raise KitError(f"Alvo {name}: a raiz Git esperada é {expected}. Confira se há um Git separado.")
    return config


def write_json(path, payload, *, new=False):
    data = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    if new:
        with path.open("x", encoding="utf-8", newline="\n") as output:
            output.write(data)
        return
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                     dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        output.write(data)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def load_config(root):
    return validate(root, json.loads((root / CONFIG).read_text(encoding="utf-8-sig")))


def memory_dir(config):
    name = config.get("memory_dir", "localkit")
    if name not in MEMORY_DIRS:
        raise KitError("A pasta de memória deve ser localkit ou local.")
    return name


def memory_path(owner, config):
    path = owner / memory_dir(config)
    resolved = contained(owner, memory_dir(config))
    if path != resolved:
        raise KitError(f"Use uma pasta real para a memória local: {path}")
    return resolved


def prepare_memory(owner, config, apply, *, emit=True):
    folder = memory_path(owner, config)
    ignore = contained(folder, ".gitignore")
    policy = contained(folder, PROVIDER_POLICY_FILE)
    if policy != folder / PROVIDER_POLICY_FILE:
        raise KitError(f"Use um arquivo próprio para registrar a regra de fornecedor: {policy}")
    notes = {
        contained(folder, MEMORY_FILE): MEMORY_TEMPLATE,
        contained(folder, "MODELO-PASSAGEM.md"): HANDOFF_TEMPLATE,
    }
    repo_check = execute(["git", "rev-parse", "--is-inside-work-tree"], cwd=owner)
    in_repo = repo_check.returncode == 0 and repo_check.stdout.strip() == "true"
    if in_repo:
        tracked = execute(["git", "ls-files", "-z", "--", memory_dir(config)], cwd=owner)
        if tracked.returncode or tracked.stdout:
            raise KitError(f"A pasta {folder} contém arquivos versionados ou não pôde ser verificada. "
                           "Use uma pasta local dedicada.")
    if folder.exists() and not folder.is_dir():
        raise KitError(f"O caminho da memória não é uma pasta: {folder}")
    if emit:
        display({"pasta_memoria": str(folder), "dentro_de_git": in_repo, "aplicar": apply})
    if not apply:
        return
    folder.mkdir(parents=True, exist_ok=True)
    try:
        with ignore.open("x", encoding="utf-8", newline="\n") as output:
            output.write("*\n")
    except FileExistsError:
        pass
    if in_repo:
        for path in (ignore, policy, *notes):
            relative = path.relative_to(owner).as_posix()
            probe = execute(["git", "check-ignore", "-q", "--no-index", "--", relative], cwd=owner)
            if probe.returncode != 0:
                raise KitError(f"Git não ignora {relative}. Revise as regras da pasta antes de guardar notas.")
    for path, content in notes.items():
        try:
            with path.open("x", encoding="utf-8", newline="\n") as output:
                output.write(content)
        except FileExistsError:
            if not path.is_file():
                raise KitError(f"O caminho reservado para documento não é um arquivo: {path}")
    policy_text = MANAGED_POLICY + (RULES_DIR / "regras-fornecedor.md").read_text(encoding="utf-8")
    if not policy.exists():
        with policy.open("x", encoding="utf-8", newline="\n") as output:
            output.write(policy_text)
    else:
        old_policy = policy.read_text(encoding="utf-8")
        if not old_policy.startswith(MANAGED_POLICY):
            raise KitError(f"{policy} já existe e não é gerado pelo kit. Preserve-o e libere o nome reservado.")
        if old_policy != policy_text:
            policy.write_text(policy_text, encoding="utf-8", newline="\n")


def initialize_memory(root, args):
    config = load_config(root)
    owner = repo_path(root, config, args.target) if args.target else root
    prepare_memory(owner, config, args.apply)


def memory_instruction(owner, root, config, include_global=False):
    owners = [owner]
    if include_global and owner != root:
        owners.append(root)
    references = []
    for current in owners:
        folder = memory_path(current, config)
        source = contained(folder, MEMORY_FILE)
        if source.is_file():
            references.append(str(source))
    if not references:
        return ""
    return (" Memória local, somente quando pertinente e acessível neste host: "
            + " | ".join(references)
            + ". Leia só as seções necessárias. Use as regras e a especificação vigentes para decidir conflitos.")


def state_dir(root):
    if os.name == "nt":
        local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif platform.system() == "Darwin":
        local = Path.home() / "Library" / "Application Support"
    else:
        local = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    key = hashlib.sha256(os.fsencode(os.path.normcase(str(root)))).hexdigest()[:20]
    return local / "orquestra-portatil" / key


def tasks(state):
    return json.loads(state.read_text(encoding="utf-8")) if state.is_file() else {}


@contextmanager
def mutation(state):
    state.parent.mkdir(parents=True, exist_ok=True)
    lock = state.with_suffix(".lock")
    try:
        lock.mkdir()
    except FileExistsError as error:
        raise KitError("Há uma operação em curso ou interrompida. Confira o Orca e o bloqueio em " + str(lock)) from error
    try:
        yield tasks(state)
    finally:
        lock.rmdir()


def installed(*selector):
    return {item["id"] for item in orca("agent", "installed", *selector).get("agents", [])}


def principal_state(root):
    path = state_dir(root) / "principal.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def registered_session(root):
    handle = os.environ.get("ORCA_TERMINAL_HANDLE", "")
    if not handle.startswith("term_") or not IDENTIFIER.fullmatch(handle):
        return {}
    path = state_dir(root) / "sessoes" / f"{handle}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def remember_session(root, result, agent):
    launch = result.get("launch", result)
    handle = result.get("terminal", {}).get("handle") or launch.get("outcome", {}).get("handle")
    if isinstance(handle, str) and handle.startswith("term_") and IDENTIFIER.fullmatch(handle):
        write_json(state_dir(root) / "sessoes" / f"{handle}.json", {"agent": agent})


def active_agent(root, config, requested):
    current = principal_state(root).get("agent")
    if not current and len(config["providers"]) == 1:
        current = config["providers"][0]
    if not current:
        raise KitError("Abra a Principal no Orca para registrar o fornecedor ativo antes de enviar tarefas.")
    if current not in config["providers"]:
        raise KitError("O fornecedor ativo saiu da configuração. O operador precisa ativar outra Principal.")
    caller = registered_session(root).get("agent")
    if (requested and requested != current) or (caller and caller != current):
        raise KitError(f"Esta rodada usa {current}. Envie tarefas apenas entre sessões desse agente. "
                       "Apenas o operador pode trocar o fornecedor da Principal.")
    return current


def check_installed(agent, selector):
    if agent not in installed(*selector):
        raise KitError(f"O agente {agent} não foi detectado no host. Confira o CLI e o login. "
                       "O kit não troca de fornecedor automaticamente.")


def provider_prompt(agent):
    return (f"\nFornecedor ativo desta sessão: {agent}. Envie tarefas, mensagens, dúvidas e relatórios "
            f"somente a sessões verificadas de {agent} neste projeto. Se a cota acabar ou o destino "
            "for incerto, registre uma passagem e chame o operador. A troca é manual. "
            "Agentes não acionam principal --operator-switch. Consulte REGRAS-FORNECEDORES.md no localkit "
            "ou nas referências da skill.")


def model_flags(config, agent, role):
    options = config["models"].get(agent, {}).get(role, {})
    model, effort = options.get("model"), options.get("effort")
    if effort and not model:
        raise KitError(f"Defina o modelo antes de configurar esforço para {agent}/{role}.")
    flags = ["--model", model] if model else []
    return flags + (["--effort", effort] if effort else [])


def repo_path(root, config, target):
    if target not in config["targets"]:
        raise KitError(f"Alvo desconhecido: {target}")
    return contained(root, config["targets"][target]) if config["layout"] == "colecao" else root


def repo_registration(path, kind, registered):
    found = next((item for item in registered if Path(item["path"]).resolve() == path), None)
    if found is not None:
        if found.get("kind", "git") != kind:
            raise KitError(f"A pasta já está cadastrada em outra modalidade no Orca: {path}")
        return str(found["id"])
    result = orca("repo", "add", "--path", str(path), "--kind", kind)
    repo = result.get("repo", result)
    if "id" not in repo:
        raise KitError("O Orca não devolveu o identificador do projeto. Confira o cadastro antes de repetir.")
    return str(repo["id"])


def task_base(repo, config):
    """Ponto de partida de um posto ou de uma branch de tarefa.

    Nunca o HEAD do checkout da principal: ele costuma estar numa branch de
    trabalho, e a tarefa nasceria com commits que não são dela. Com remoto, o
    kit busca antes e prefere a referência remota (origin/<base>)."""
    has_origin = not execute(["git", "remote", "get-url", "origin"], cwd=repo).returncode
    if has_origin:
        fetched = execute(["git", "fetch", "--quiet", "origin"], cwd=repo)
        if fetched.returncode:
            raise KitError(f"git fetch origin falhou em {repo}: {fetched.stderr.strip()}")
    wanted = config["base_ref"]
    if wanted:
        remote = f"origin/{wanted}"
        if has_origin and not wanted.startswith("origin/") and not execute(
                ["git", "rev-parse", "--verify", "--quiet", f"refs/remotes/{remote}"], cwd=repo).returncode:
            return remote
        return wanted
    if has_origin:
        head = execute(["git", "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"], cwd=repo)
        if not head.returncode and head.stdout.strip():
            return head.stdout.strip()
    raise KitError("Defina a branch base (init --base-ref main): sem ela o posto nasceria do HEAD da principal.")


def post_checkout(root, config, post, target):
    if post not in config.get("posts", []):
        raise KitError(f"Posto {post} não configurado.")
    location = contained(root.parent, f"{root.name}-{post}")
    if location != root.parent / f"{root.name}-{post}":
        raise KitError("O posto precisa de pasta própria, sem redirecionamento.")
    if config["layout"] == "colecao":
        return contained(location, config["targets"][target])
    return location


def common_git(repo):
    result = execute(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=repo)
    if result.returncode:
        raise KitError(f"Não foi possível ler a raiz Git comum de {repo}.")
    return Path(result.stdout.strip()).resolve()


def verify_post(path, repo):
    if git_root(path) != path or common_git(path) != common_git(repo):
        raise KitError(f"O posto {path} não é um worktree do repositório {repo}.")


def session_name(post, root, config=None, target=None):
    """Nome da sessão e da aba: `<posto> - <projeto>`, o endereço que a principal usa."""
    name = f"{post} - {root.name}"
    if config is not None and config["layout"] == "colecao" and target:
        name += f" · {target}"
    return name


def add_posts(root, config, raw, apply):
    """Acrescenta postos à configuração: a orquestra não tem número fixo de devs."""
    novos = [name for name in raw.split(",") if name and name not in config.get("posts", [])]
    if not novos:
        return config
    updated = validate(root, {**config, "posts": [*config.get("posts", []), *novos]})
    devs = sum(post.startswith("dev") for post in updated["posts"])
    updated["max_workers"] = max(updated["max_workers"], devs)
    if apply:
        write_json(root / CONFIG, updated)
    display({"postos_acrescentados": novos, "postos": updated["posts"], "executado": apply})
    return updated


def fixed_posts(root, config, args):
    if args.add:
        config = add_posts(root, config, args.add, args.apply)
    names = config.get("posts", [])
    if not names:
        raise KitError("Defina a lista de postos com init --posts ou no arquivo de configuração.")
    selected = [args.post] if args.post else ([n for n in args.add.split(",") if n] if args.add else names)
    targets = list(config["targets"]) if config["layout"] == "colecao" else [next(iter(config["targets"]))]
    plan = []
    for post, target in itertools.product(selected, targets):
        repo = repo_path(root, config, target)
        path = post_checkout(root, config, post, target)
        if path.exists():
            verify_post(path, repo)
        plan.append((post, target, repo, path))
    display([{"posto": post, "alvo": target, "repo": str(repo), "pasta": str(path), "existe": path.exists()}
             for post, target, repo, path in plan])
    if not args.apply:
        return
    registered = orca("repo", "list").get("repos", [])
    kind = "folder" if config["layout"] == "colecao" else "git"
    principal_id = repo_registration(root, kind, registered)
    parent = []
    if kind == "folder":
        parent = ["--parent-worktree", f"path:{root}"]
    else:
        orca("worktree", "set", "--worktree", f"path:{root}", "--display-name", session_name("principal", root))
    registered = orca("repo", "list").get("repos", [])
    repos = {repo: repo_registration(repo, "git", registered) for repo in dict.fromkeys(row[2] for row in plan)}
    for repo_id in set(repos.values()):
        orca("repo", "set", "--repo", f"id:{repo_id}", "--external-worktree-visibility", "show")
    for post, target, repo, path in plan:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            base = task_base(repo, config)
            result = execute(["git", "worktree", "add", "--detach", str(path), base], cwd=repo)
            if result.returncode:
                raise KitError(f"Git não criou o posto {path}: {result.stderr.strip()}")
        verify_post(path, repo)
        orca("worktree", "set", "--worktree", f"path:{path}", "--display-name",
             session_name(post, root, config, target), *parent)
    display({"principal": principal_id, "postos_preparados": len(plan)})


def fixed_memory_context(path, repo, root, config):
    sources = [(repo, "repositorio")]
    if root != repo:
        sources.append((root, "projeto"))
    existing = [(contained(memory_path(owner, config), MEMORY_FILE), label) for owner, label in sources]
    existing = [(source, label) for source, label in existing if source.is_file()]
    if not existing:
        return ""
    prepare_memory(path, config, True, emit=False)
    folder = memory_path(path, config)
    references = []
    for source, label in existing:
        target = contained(folder, f".orquestra-portatil-{label}.md")
        relative = target.relative_to(path).as_posix()
        ignored = execute(["git", "check-ignore", "-q", "--", relative], cwd=path)
        if ignored.returncode or target != folder / f".orquestra-portatil-{label}.md":
            raise KitError(f"O Git precisa ignorar a cópia da memória local: {relative}")
        data = source.read_text(encoding="utf-8-sig")
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=folder, delete=False) as output:
            temporary = Path(output.name)
            output.write(data)
        try:
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
        references.append(relative)
    return (" Memória local disponível dentro deste checkout: " + " | ".join(references)
            + ". Leia só as seções pertinentes. As regras e a especificação vigentes prevalecem.")


def start_at_post(root, config, args, content):
    post = args.post
    expected = "auditor" if post.startswith("auditor") else "dev"
    if args.role != expected:
        raise KitError(f"O posto {post} exige --role {expected}.")
    path = post_checkout(root, config, post, args.target)
    repo = repo_path(root, config, args.target)
    branch = args.branch or "task/" + args.task
    if branch.startswith("-") or execute(["git", "check-ref-format", "--branch", branch], cwd=repo).returncode:
        raise KitError(f"Branch inválida: {branch}")
    key = args.task.casefold()
    scope = config["targets"][args.target] if config["layout"] == "monorepo" else "."
    if not args.apply:
        provider = None if args.prepare_only else active_agent(root, config, args.agent)
        display({"task": args.task, "posto": post, "pasta": str(path), "branch": branch,
                 "fornecedor": provider, "executado": False})
        return
    verify_post(path, repo)
    state = state_dir(root) / "tasks.json"
    with mutation(state) as history:
        if key in history:
            raise KitError("A tarefa já tem um posto registrado. Use status ou resume.")
        active = [info for info in history.values() if info["state"] != "finished"]
        if any(info.get("post") == post for info in active):
            raise KitError(f"O posto {post} está ocupado.")
        dirty = execute(["git", "status", "--porcelain", "--untracked-files=normal"], cwd=path)
        if dirty.returncode or dirty.stdout:
            raise KitError(f"Há alterações locais em {path}. Preserve-as antes de aceitar outra tarefa.")
        ref_check = execute(["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"], cwd=repo)
        if ref_check.returncode != 1:
            raise KitError(f"A branch já existe ou não pôde ser validada: {branch}")
        workspace = orca("worktree", "show", "--worktree", f"path:{path}").get("worktree", {})
        if not workspace.get("id"):
            raise KitError("Posto sem identificador no Orca. Rode postos --apply e confira o cadastro.")
        selector = f"id:{workspace['id']}"
        agent = None
        model = []
        if not args.prepare_only:
            agent = active_agent(root, config, args.agent)
            check_installed(agent, ("--worktree", selector))
            model = model_flags(config, agent, args.role)
        base = task_base(repo, config)
        switched = execute(["git", "switch", "-c", branch, base], cwd=path)
        if switched.returncode:
            raise KitError(f"Git recusou a branch no posto: {switched.stderr.strip()}")
        record = {"role": args.role, "post": post, "branch": branch, "agent": agent, "target": args.target,
                  "state": "active", "selector": selector, "scope": scope}
        history[key] = record
        write_json(state, history)
        result = {}
        if agent:
            memory = fixed_memory_context(path, repo, root, config)
            record.update(state="resuming", candidate=agent, agent=None)
            write_json(state, history)
            name = session_name(post, root, config, args.target)
            result = open_session(root, config, ("--worktree", selector), agent, model, args.role, name,
                                  args.task, launch_prompt(args.task, args.role, scope, content, memory, name))
            record.update(agent=agent, state="active")
            del record["candidate"]
            write_json(state, history)
        display({"task": args.task, **record, "launch": result.get("launch", result)})


def available_at(repo):
    return ("--worktree", f"path:{repo}")


def display(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def role_rules(role):
    """Regras do posto, lidas da skill: o checkout do posto não tem a skill
    instalada, e uma regra que a sessão não recebe não vale."""
    path = RULES_DIR / f"regras-{role}.md"
    return "\n\n" + path.read_text(encoding="utf-8") if path.is_file() else ""


def launch_prompt(task, role, scope, content, memory="", name=""):
    who = f"Seu nome nesta orquestra é `{name}`. " if name else ""
    return (who + f"Trabalho {task}, papel {role}. Use o checkout desta sessão. "
            f"Escopo de edição relativo ao checkout: {scope}. "
            "Leia as instruções deste repositório e as referências ligadas à tarefa. "
            "Entregue resumo, testes, impedimentos e próxima ação. Siga as regras locais de publicação."
            + memory + "\n\n" + content)


def shell_argument(value):
    """Aspas duplas valem no PowerShell, no cmd e no bash. O que esses shells
    expandem dentro delas ($, crase, %, aspas) é recusado, não escapado."""
    if PLAIN_ARGUMENT.fullmatch(value):
        return value
    if any(char in value for char in '"$`%\n'):
        raise KitError(f"Caractere não suportado no comando da sessão: {value}")
    return f'"{value}"'


# O modo de permissão da configuração, traduzido para cada CLI. "auto" é o
# mesmo nível nos três: edita e roda comandos no checkout sem pedir a cada passo.
APPROVAL_FLAGS = {
    "codex": {"auto": ["-s", "workspace-write", "-a", "on-request"],
              "acceptEdits": ["-s", "workspace-write", "-a", "on-request"],
              "default": ["-s", "workspace-write", "-a", "untrusted"],
              "plan": ["-s", "read-only", "-a", "on-request"]},
    "gemini": {"auto": ["--approval-mode", "auto_edit"], "acceptEdits": ["--approval-mode", "auto_edit"],
               "default": ["--approval-mode", "default"], "plan": ["--approval-mode", "plan"]},
}
TERMINAL_AGENTS = ("claude", "codex", "gemini")


def cli_model_flags(agent, flags):
    """model_flags fala a língua do agent launch (--model, --effort); cada CLI tem a sua."""
    options = dict(zip(flags[::2], flags[1::2]))
    model, effort = options.get("--model"), options.get("--effort")
    if agent == "claude":
        return flags
    result = ["-m", model] if model else []
    if effort and agent == "codex":
        result += ["-c", f"model_reasoning_effort={effort}"]
    elif effort:
        raise KitError(f"O {agent} não aceita esforço na linha de comando. Tire o effort de {agent} na configuração.")
    return result


def agent_command(config, agent, name, role, flags, prompt_file):
    """O comando que a aba do Orca roda, o mesmo que se digita à mão numa
    orquestra montada sem o kit.

    Claude: nome (-n), modo de permissão e regras do papel como prompt de
    sistema, que sobrevivem ao /clear. Codex e Gemini não têm nome de sessão
    nem prompt de sistema por arquivo: o nome fica no título da aba e no
    prompt, e as regras vão no arquivo lido na primeira mensagem."""
    mode = config.get("permission_mode", "auto")
    read = f"Leia o arquivo {prompt_file} e siga as instruções dele."
    if agent == "claude":
        parts = ["claude", "-n", name, "--permission-mode", mode, *flags]
        rules = RULES_DIR / f"regras-{role}.md"
        if rules.is_file():
            parts += ["--append-system-prompt-file", str(rules)]
        parts.append(read)
    elif agent == "codex":
        parts = ["codex", *APPROVAL_FLAGS["codex"][mode], *cli_model_flags(agent, flags), read]
    else:
        parts = ["gemini", *APPROVAL_FLAGS["gemini"][mode], *cli_model_flags(agent, flags), "-i", read]
    return " ".join(shell_argument(part) for part in parts)


def claude_command(config, name, role, flags, prompt_file):
    return agent_command(config, "claude", name, role, flags, prompt_file)


def open_session(root, config, selector, agent, flags, role, name, task, prompt):
    """Abre a sessão de um posto ou da principal.

    Claude Code, Codex e Gemini abrem numa aba de terminal com o comando
    completo, porque `orca agent launch` não aceita nome, modo de permissão
    nem prompt de sistema: sem eles a sessão nasce sem nome, no modo padrão
    (as mensagens entre sessões ficam retidas) e com as regras só na primeira
    mensagem. O Antigravity não tem CLI de terminal e segue por `agent launch`."""
    prompt += provider_prompt(agent)
    if agent not in TERMINAL_AGENTS:
        result = orca("agent", "launch", *selector, "--agent", agent, *flags,
                      "--prompt", prompt + role_rules(role))
        remember_session(root, result, agent)
        return result
    folder = state_dir(root) / "sessoes"
    folder.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9_]+", "-", name if task in name else f"{name}-{task}").strip("-")
    prompt_file = folder / f"{slug}.md"
    prompt_file.write_text(prompt if agent == "claude" else prompt + role_rules(role), encoding="utf-8", newline="\n")
    command = agent_command(config, agent, name, role, flags, prompt_file)
    result = orca("terminal", "create", *selector, "--title", name, "--command", command)
    remember_session(root, result, agent)
    return result


# A barra de status padrão da orquestra: modelo e esforço, pasta, branch,
# contexto, custo e limites da janela de 5 h e da semana. Com ela se vê, em
# qualquer agente, quanto falta para trocar de fornecedor.
STATUSLINE_SCRIPT = Path(__file__).resolve().parent.parent / "assets" / "statusline.js"
CODEX_STATUS_ITEMS = ["model-with-reasoning", "project-name", "git-branch", "context-used",
                      "estimated-thread-cost", "five-hour-limit", "weekly-limit", "pull-request-number",
                      "run-state"]
GEMINI_FOOTER_ITEMS = ["model-name", "workspace", "git-branch", "context-used", "quota", "code-changes"]


def agent_home(agent):
    variable = {"claude": "CLAUDE_CONFIG_DIR", "codex": "CODEX_HOME"}.get(agent)
    if variable and os.environ.get(variable):
        return Path(os.environ[variable])
    return Path.home() / f".{agent}"


def read_settings(path):
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig") or "{}")
    except json.JSONDecodeError as error:
        raise KitError(f"JSON inválido em {path}: corrija antes de configurar a barra.") from error
    if not isinstance(data, dict):
        raise KitError(f"{path} não é um objeto JSON.")
    return data


def claude_bar(force):
    home = agent_home("claude")
    script = home / "orquestra-statusline.js"
    settings_path = home / "settings.json"
    settings = read_settings(settings_path)
    wanted = {"type": "command", "command": f'node "{script.as_posix()}"'}
    current = settings.get("statusLine")
    if current and current != wanted and not force:
        return {"agente": "claude", "arquivo": str(settings_path), "estado": "mantida",
                "motivo": "já existe outra statusLine; use --force para trocar", "atual": current}

    def apply():
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text(STATUSLINE_SCRIPT.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
        write_json(settings_path, {**settings, "statusLine": wanted})
    return {"agente": "claude", "arquivo": str(settings_path), "script": str(script),
            "estado": "igual" if current == wanted else "trocar", "statusLine": wanted, "aplicar": apply}


def codex_bar(force):
    """Edita só a chave tui.status_line do config.toml, linha a linha: o kit não
    tem um escritor de TOML, e reescrever o arquivo perderia os comentários."""
    path = agent_home("codex") / "config.toml"
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    wanted = "status_line = [" + ", ".join(f'"{item}"' for item in CODEX_STATUS_ITEMS) + "]"
    section = next((index for index, line in enumerate(lines) if line.strip() == "[tui]"), None)
    end = len(lines)
    if section is not None:
        end = next((index for index in range(section + 1, len(lines)) if lines[index].lstrip().startswith("[")),
                   len(lines))
    existing = None if section is None else next(
        (index for index in range(section + 1, end) if re.match(r"\s*status_line\s*=", lines[index])), None)
    if existing is not None and lines[existing].strip() == wanted:
        return {"agente": "codex", "arquivo": str(path), "estado": "igual", "tui.status_line": CODEX_STATUS_ITEMS}
    if existing is not None and not force:
        return {"agente": "codex", "arquivo": str(path), "estado": "mantida",
                "motivo": "já existe tui.status_line; use --force para trocar", "atual": lines[existing].strip()}
    if existing is not None and not lines[existing].rstrip().endswith("]"):
        raise KitError(f"tui.status_line em {path} ocupa várias linhas. Troque à mão por: {wanted}")
    if existing is not None:
        lines[existing] = wanted
    elif section is not None:
        lines.insert(section + 1, wanted)
    else:
        lines += ([""] if lines else []) + ["[tui]", wanted]

    def apply():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return {"agente": "codex", "arquivo": str(path), "estado": "trocar", "tui.status_line": CODEX_STATUS_ITEMS,
            "aplicar": apply}


def gemini_bar(force):
    path = agent_home("gemini") / "settings.json"
    settings = read_settings(path)
    ui = settings.get("ui", {})
    footer = ui.get("footer", {})
    if footer.get("items") == GEMINI_FOOTER_ITEMS and footer.get("hideContextPercentage") is False:
        return {"agente": "gemini", "arquivo": str(path), "estado": "igual", "ui.footer.items": GEMINI_FOOTER_ITEMS}
    if footer.get("items") and not force:
        return {"agente": "gemini", "arquivo": str(path), "estado": "mantida",
                "motivo": "já existe ui.footer.items; use --force para trocar", "atual": footer["items"]}
    updated = {**settings, "ui": {**ui, "footer": {**footer, "items": GEMINI_FOOTER_ITEMS,
                                                    "hideContextPercentage": False}}}
    return {"agente": "gemini", "arquivo": str(path), "estado": "trocar", "ui.footer.items": GEMINI_FOOTER_ITEMS,
            "aplicar": lambda: write_json(path, updated)}


def status_bars(root, args):
    """Configura a barra de status de cada agente no usuário deste host. Mexe
    só na chave da barra e preserva o resto de cada arquivo."""
    chosen = args.agents.split(",") if args.agents else ["claude", "codex", "gemini"]
    builders = {"claude": claude_bar, "codex": codex_bar, "gemini": gemini_bar}
    unknown = [agent for agent in chosen if agent not in builders]
    if unknown:
        raise KitError("A barra existe para claude, codex e gemini. Desconhecido: " + ", ".join(unknown))
    plans = [builders[agent](args.force) for agent in chosen]
    for plan in plans:
        apply = plan.pop("aplicar", None)
        if apply and args.apply:
            apply()
            plan["estado"] = "aplicada"
    display({"barras": plans, "executado": args.apply,
             "depois": "Reabra as sessões para a barra nova aparecer."})


def read_brief(path):
    data = path.read_text(encoding="utf-8-sig").strip()
    if not data or len(data) > 6000:
        raise KitError("Use um briefing de até 6.000 caracteres e referencie documentos maiores por caminho.")
    return data


def create_task(root, config, args):
    identifier(args.task)
    path = repo_path(root, config, args.target)
    scope = config["targets"][args.target] if config["layout"] == "monorepo" else "."
    state = state_dir(root) / "tasks.json"
    content = read_brief(args.brief)
    if config.get("posts"):
        if not args.post:
            raise KitError("Este projeto usa postos fixos. Escolha um posto com --post.")
        if args.prepare_only and args.agent:
            raise KitError("Escolha --agent ao iniciar a sessão, depois da preparação.")
        start_at_post(root, config, args, content)
        return
    if args.post or args.branch:
        raise KitError("--post e --branch são opções para projetos com postos fixos.")
    if args.prepare_only and args.agent:
        raise KitError("Escolha --agent ao iniciar a sessão, depois da preparação.")
    agent = None if args.prepare_only else active_agent(root, config, args.agent)
    preview = {"task": args.task, "papel": args.role, "repo": str(path), "escopo": scope,
               "agente_preferido": agent, "preparar_sem_agente": args.prepare_only,
               "limite_devs": config["max_workers"], "executado": False}
    if not args.apply:
        display(preview)
        return
    with mutation(state) as history:
        key = args.task.casefold()
        if key in history:
            raise KitError("A tarefa já possui reserva. Consulte status, recupere ou retome o worktree existente.")
        busy = sum(info["role"] == "dev" and info["state"] != "finished" for info in history.values())
        if args.role == "dev" and busy >= config["max_workers"]:
            raise KitError("Limite de devs ativos atingido. Libere uma tarefa concluída antes de abrir outra.")
        if args.role == "auditor" and any(info["role"] == "auditor" and info["state"] != "finished"
                                         for info in history.values()):
            raise KitError("Já há uma auditoria ativa neste projeto.")
        registered = orca("repo", "list").get("repos", [])
        repo = repo_registration(path, "git", registered)
        parent = ["--no-parent"]
        if config["layout"] == "colecao":
            repo_registration(root, "folder", registered)
            parent = ["--parent-worktree", f"path:{root}"]
        if agent:
            agent = active_agent(root, config, args.agent)
            check_installed(agent, available_at(path))
        marker = "orquestra-portatil:" + state_dir(root).name + ":" + key
        flags = ["--base-branch", config["base_ref"]] if config["base_ref"] else []
        setup = "run" if config["setup_hooks"] else "skip"
        memory = memory_instruction(path, root, config, include_global=True)
        name = f"{args.task} - {root.name}"
        prompt = launch_prompt(args.task, args.role, scope, content, memory, name)
        launch = ["--agent", agent, *model_flags(config, agent, args.role),
                  "--prompt", prompt + provider_prompt(agent) + role_rules(args.role)] if agent and agent not in TERMINAL_AGENTS else []
        record = {"role": args.role, "agent": agent, "target": args.target, "state": "reserved",
                  "selector": None, "repo_id": repo, "marker": marker, "scope": scope}
        history[key] = record
        write_json(state, history)
        result = orca("worktree", "create", "--repo", f"id:{repo}", "--name", args.task,
                      *parent, *flags, "--setup", setup, "--comment", marker, *launch)
        worktree = result.get("worktree", result)
        if not worktree.get("id"):
            raise KitError("O Orca não devolveu o worktree. Preserve a reserva e use recuperar.")
        record.update(selector=f"id:{worktree['id']}", state="active")
        write_json(state, history)
        opened = result.get("launch")
        if agent in TERMINAL_AGENTS:
            opened = open_session(root, config, ("--worktree", record["selector"]), agent,
                                  model_flags(config, agent, args.role), args.role, name, args.task, prompt)
        elif agent:
            remember_session(root, result, agent)
        display({**preview, "executado": True, **record, "launch": opened})


def resume_task(root, config, args):
    state = state_dir(root) / "tasks.json"
    content = read_brief(args.brief)
    key = identifier(args.task).casefold()
    if not args.apply:
        record = tasks(state).get(key)
        if not record or record["state"] not in {"active", "resuming"} or not record["selector"]:
            raise KitError("A tarefa ainda não tem worktree ativo conhecido. Consulte status ou use recuperar.")
        display({"task": args.task, "worktree": record["selector"], "anterior": record["agent"],
                 "destino": active_agent(root, config, args.agent), "executado": False})
        return
    with mutation(state) as history:
        record = history.get(key)
        if not record or record["state"] != "active" or not record["selector"]:
            raise KitError("A tarefa ainda não tem worktree ativo conhecido. Consulte status ou use recuperar.")
        if record["agent"] and not args.previous_stopped:
            raise KitError("Encerre a edição na sessão anterior e confirme com --previous-stopped.")
        selector = record["selector"]
        agent = active_agent(root, config, args.agent)
        check_installed(agent, ("--worktree", selector))
        model = model_flags(config, agent, record["role"])
        owner = repo_path(root, config, record["target"])
        if record.get("post"):
            checkout = post_checkout(root, config, record["post"], record["target"])
            verify_post(checkout, owner)
            branch = execute(["git", "branch", "--show-current"], cwd=checkout)
            if branch.returncode or branch.stdout.strip() != record["branch"]:
                raise KitError("A branch do posto mudou. Confira a tarefa antes de retomar.")
            memory = fixed_memory_context(checkout, owner, root, config)
        else:
            memory = memory_instruction(owner, root, config, include_global=True)
        name = (session_name(record["post"], root, config, record["target"]) if record.get("post")
                else f"{args.task} - {root.name}")
        record["state"] = "resuming"
        record["candidate"] = agent
        write_json(state, history)
        result = open_session(root, config, ("--worktree", selector), agent, model, record["role"], name,
                              args.task, launch_prompt(args.task, record["role"], record["scope"], content,
                                                       memory, name))
        record.update(agent=agent, state="active")
        del record["candidate"]
        write_json(state, history)
        display({"task": args.task, "worktree": selector, "agente": agent, "launch": result.get("launch", result)})


def recover_task(root, args):
    state = state_dir(root) / "tasks.json"
    key = identifier(args.task).casefold()
    with mutation(state) as history:
        record = history.get(key)
        if not record or record["state"] not in {"reserved", "resuming"}:
            raise KitError("Não há uma tentativa pendente para recuperar.")
        if record["state"] == "resuming":
            if args.observed_agent not in {record["agent"], record["candidate"]} or args.absent:
                raise KitError("Confira a sessão no Orca e informe --observed-agent.")
            record.update(state="active", agent=args.observed_agent)
            del record["candidate"]
        else:
            result = orca("worktree", "list", "--repo", f"id:{record['repo_id']}", "--limit", "1000")
            found = next((item for item in result.get("worktrees", [])
                          if item.get("comment") == record["marker"]), None)
            if found:
                record.update(selector=f"id:{found['id']}", state="active")
            elif args.absent and result.get("truncated") is False:
                del history[key]
            else:
                raise KitError("Não achei o worktree pelo marcador. Confirme a ausência no host antes de usar --absent.")
        write_json(state, history)
        display(history.get(key, {"task": args.task, "state": "removida da reserva"}))


def initialize(root, args):
    overrides = assignments(args.target)
    if args.layout == "repo" and overrides:
        raise KitError("Use --target apenas com colecao ou monorepo.")
    posts = [] if args.posts in ("", "none") else args.posts.split(",")
    limit = args.max_workers or max(2, sum(post.startswith("dev") for post in posts))
    config = validate(root, {"schema": 1, "layout": args.layout,
                            "targets": {"repo": "."} if args.layout == "repo" else overrides,
                            "providers": args.providers.split(","), "max_workers": limit,
                            "base_ref": args.base_ref, "setup_hooks": args.setup_hooks, "models": {},
                            "permission_mode": args.permission_mode,
                            "memory_dir": args.memory_dir, "posts": posts})
    if args.apply:
        if (root / CONFIG).exists():
            raise KitError(f"Configuração existente. Preserve {CONFIG} e use localkit após revisá-la.")
        prepare_memory(root, config, True)
        write_json(root / CONFIG, config, new=True)
    display(config)


def install_skill(root, args):
    source = Path(__file__).resolve().parents[1]
    subdirs = {".claude/skills" if agent == "claude" else ".agents/skills" for agent in args.providers.split(",")}
    providers(args.providers.split(","))
    for subdir in sorted(subdirs):
        dest = contained(root, f"{subdir}/{source.name}")
        if dest == source:
            continue
        display({"instalar": str(dest), "executado": args.apply})
        if not args.apply:
            continue
        if dest.exists():
            differs = any(not (dest / item.relative_to(source)).is_file() or
                          (dest / item.relative_to(source)).read_bytes() != item.read_bytes()
                          for item in source.rglob("*") if item.is_file() and "__pycache__" not in item.parts)
            if differs:
                raise KitError(f"Já existe outra versão em {dest}. Revise e retire a cópia antiga antes de atualizar.")
            continue
        shutil.copytree(source, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


def doctor(root, args):
    exe = orca_executable()
    result = {"kit": VERSION, "host": host_kind(), "python": platform.python_version(),
              "git": execute(["git", "--version"]).stdout.strip(), "projeto": str(root)}
    if (root / CONFIG).is_file():
        result["configuracao"] = load_config(root)
    if not args.offline:
        result["orca_cli"] = execute([exe, "--version"]).stdout.strip()
        if not result["orca_cli"]:
            raise KitError("CLI do Orca indisponível neste terminal.")
        result["agentes_detectados"] = sorted(installed())
        result["autenticacao_verificada"] = False
    display(result)


def principal_choice(config, args, current):
    agent = args.agent or current or config["providers"][0]
    if agent not in config["providers"]:
        raise KitError(f"Agente não autorizado na configuração: {agent}")
    changing = current is not None and agent != current
    if changing and args.apply and (not args.operator_switch or not args.previous_stopped):
        raise KitError("A troca é manual. O operador precisa parar a rodada anterior e confirmar "
                       "--operator-switch --previous-stopped.")
    if args.operator_switch and not changing:
        raise KitError("--operator-switch exige um agente diferente do fornecedor ativo.")
    return agent, changing


def principal(root, config, args):
    kind = "folder" if config["layout"] == "colecao" else "git"
    if not args.apply:
        current = principal_state(root).get("agent")
        agent, changing = principal_choice(config, args, current)
        display({"abrir_principal_em": str(root), "tipo": kind, "anterior": current,
                 "agente": agent, "troca_manual": changing, "executado": False})
        return
    state = state_dir(root) / "tasks.json"
    with mutation(state):
        current = principal_state(root).get("agent")
        agent, changing = principal_choice(config, args, current)
        if changing and registered_session(root):
            raise KitError("A troca deve ser feita pelo operador, fora de uma sessão de agente da orquestra.")
        repo_registration(root, kind, orca("repo", "list").get("repos", []))
        selector = available_at(root)
        sessions = orca("agent", "list", *selector).get("agents", [])
        name = session_name("principal", root)
        terminals = orca("terminal", "list", *selector).get("terminals", [])
        if any(session.get("state") in {"working", "blocked", "waiting"} for session in sessions) or any(
            terminal.get("title") == name for terminal in terminals
        ):
            raise KitError("Já existe uma sessão Principal nesta pasta. Reutilize-a ou encerre a antiga no Orca.")
        check_installed(agent, selector)
        flags = model_flags(config, agent, "principal")
        prepare_memory(root, config, True, emit=False)
        prompt = (f"Seu nome nesta orquestra é `{name}`. "
                  "Você é a sessão principal. Coordene o projeto neste diretório, preservando as regras "
                  "e o SDD se houver. Use as especificações e tickets que já existem. "
                  "Consulte .orquestra.json e a skill orquestra-portatil quando disponível. "
                  "Aguarde a tarefa ou o pedido de configuração." + memory_instruction(root, root, config))
        if args.brief:
            prompt += "\n\n" + read_brief(args.brief)
        result = open_session(root, config, selector, agent, flags, "principal", name, "principal", prompt)
        write_json(state_dir(root) / "principal.json", {"agent": agent})
    display({"abrir_principal_em": str(root), "agente": agent,
             "troca_manual": changing, "launch": result.get("launch", result)})

def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version", action="version", version=VERSION)
    cli.add_argument("--root", type=Path, default=Path.cwd(), help="raiz do projeto, coleção ou destino da skill")
    modes = cli.add_subparsers(dest="mode", required=True)
    init = modes.add_parser("init", help="monta configuração de projeto; simulação por padrão")
    init.add_argument("--layout", choices=("repo", "colecao", "monorepo"), required=True)
    init.add_argument("--target", action="append", default=[], metavar="NOME=PASTA")
    init.add_argument("--providers", required=True)
    init.add_argument("--max-workers", type=int,
                      help="limite de devs no modo worktree por tarefa (padrão 2); com postos, o limite é o número de postos dev")
    init.add_argument("--base-ref")
    init.add_argument("--setup-hooks", action="store_true")
    init.add_argument("--permission-mode", choices=PERMISSION_MODES, default="auto",
                      help="modo de permissão de todas as sessões, traduzido para Claude, Codex e Gemini (padrão auto)")
    init.add_argument("--posts", default=DEFAULT_POSTS,
                      help="postos fixos (padrão dev2,dev3,auditor); none = um worktree por tarefa")
    posts = modes.add_parser("postos", help="prepara e cadastra as pastas fixas no Orca")
    posts.add_argument("--post", help="prepara apenas um dos postos configurados")
    posts.add_argument("--add", help="acrescenta postos e prepara só eles, ex.: dev4,dev5 ou auditor2")
    posts.add_argument("--apply", action="store_true")
    init.add_argument("--memory-dir", choices=MEMORY_DIRS, default="localkit")
    local_memory = modes.add_parser("localkit", help="prepara a memória local ignorada pelo Git")
    local_memory.add_argument("--target", help="repositório que mantém sua própria memória")
    local_memory.add_argument("--apply", action="store_true")
    install = modes.add_parser("install-skill", help="instala a skill no projeto; simulação por padrão")
    install.add_argument("--providers", required=True)
    check = modes.add_parser("doctor", help="diagnóstico de plataforma, ferramentas e configuração")
    check.add_argument("--offline", action="store_true", help="consulta apenas Git e a configuração, sem Orca")
    main = modes.add_parser("principal", help="abre a principal no projeto global")
    main.add_argument("--agent", choices=AGENTS)
    main.add_argument("--operator-switch", action="store_true", help="confirma uma troca decidida pelo operador")
    main.add_argument("--previous-stopped", action="store_true", help="confirma pausa das sessões anteriores")
    main.add_argument("--brief", type=Path, help="contexto adicional da principal")
    start = modes.add_parser("start", help="cria worktree e inicia dev ou auditor")
    start.add_argument("task")
    start.add_argument("--target", required=True)
    start.add_argument("--post", help="identifica o posto fixo")
    start.add_argument("--branch", help="override da branch para o posto fixo")
    start.add_argument("--role", choices=("dev", "auditor"), default="dev")
    start.add_argument("--prepare-only", action="store_true", help="cria o worktree e deixa a sessão para depois")
    resume = modes.add_parser("resume", help="retoma a tarefa com o agente ativo no mesmo worktree")
    resume.add_argument("task")
    resume.add_argument("--previous-stopped", action="store_true")
    for command in (start, resume):
        command.add_argument("--brief", required=True, type=Path)
        command.add_argument("--agent", choices=AGENTS)
    for command in (init, install, main, start, resume):
        command.add_argument("--apply", action="store_true")
    bars = modes.add_parser("barra", help="configura a barra de status do Claude, do Codex e do Gemini")
    bars.add_argument("--agents", help="lista separada por vírgula; padrão claude,codex,gemini")
    bars.add_argument("--force", action="store_true", help="troca uma barra que já existe")
    bars.add_argument("--apply", action="store_true")
    modes.add_parser("status", help="exibe as reservas e a pasta de estado local")
    complete = modes.add_parser("complete", help="libera uma vaga, preservando o worktree")
    complete.add_argument("task")
    recover = modes.add_parser("recover", help="reconcilia tentativa interrompida com o estado do Orca")
    recover.add_argument("task")
    recover.add_argument("--absent", action="store_true", help="confirma que não houve criação no Orca")
    recover.add_argument("--observed-agent", choices=AGENTS)
    return cli


def run(args):
    root = args.root.resolve()
    if os.name == "nt" and str(root).lower().startswith(("\\\\wsl.localhost\\", "\\\\wsl$\\")):
        raise KitError("Abra um terminal Orca no host WSL e use o caminho Linux do projeto.")
    routes = {"init": initialize, "install-skill": install_skill, "doctor": doctor,
              "recover": recover_task, "localkit": initialize_memory, "barra": status_bars}
    if args.mode in routes:
        routes[args.mode](root, args)
        return
    config = load_config(root)
    if args.mode == "principal":
        principal(root, config, args)
    elif args.mode == "postos":
        fixed_posts(root, config, args)
    elif args.mode == "start":
        create_task(root, config, args)
    elif args.mode == "resume":
        resume_task(root, config, args)
    else:
        state = state_dir(root) / "tasks.json"
        if args.mode == "status":
            display({"arquivo": str(state), "fornecedor_ativo": principal_state(root).get("agent"),
                     "tarefas": tasks(state)})
            return
        with mutation(state) as history:
            record = history.get(identifier(args.task).casefold())
            if not record or record["state"] not in {"active", "finished"}:
                raise KitError("Só é possível concluir uma tarefa com worktree conhecido.")
            record["state"] = "finished"
            write_json(state, history)
            display(record)


if __name__ == "__main__":
    try:
        run(parser().parse_args())
    except (KitError, OSError, ValueError, KeyError, TypeError) as error:
        sys.stderr.reconfigure(errors="backslashreplace")
        print(f"Erro: {error}", file=sys.stderr)
        sys.exit(1)
