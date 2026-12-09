"""Kit de orquestração local para projetos e worktrees do Orca."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile


VERSION = "0.1.0"
CONFIG = ".orquestra.json"
AGENTS = ("claude", "codex", "antigravity", "gemini")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")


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


def select_agent(config, requested, previous=None, selector=()):
    available = installed(*selector)
    ordered = config["providers"]
    if requested:
        ordered = [requested] if requested in ordered else []
    else:
        ordered = [agent for agent in ordered if agent != previous]
    for agent in ordered:
        if agent in available:
            return agent
    raise KitError("Nenhum agente configurado para esta ação foi detectado no host. Confira também seu login.")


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


def available_at(repo):
    return ("--worktree", f"path:{repo}")


def display(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def launch_prompt(task, role, scope, content):
    return (f"Trabalho {task}, papel {role}. Use o checkout desta sessão. "
            f"Escopo de edição relativo ao checkout: {scope}. "
            "Leia as instruções deste repositório e as referências ligadas à tarefa. "
            "Entregue resumo, testes, impedimentos e próxima ação. Siga as regras locais de publicação.\n\n"
            + content)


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
    agent = args.agent or config["providers"][0]
    if args.prepare_only and args.agent:
        raise KitError("Escolha --agent ao iniciar a sessão, depois da preparação.")
    if agent not in config["providers"]:
        raise KitError(f"Agente não autorizado na configuração: {agent}")
    preview = {"task": args.task, "papel": args.role, "repo": str(path), "escopo": scope,
               "agente_preferido": None if args.prepare_only else agent, "preparar_sem_agente": args.prepare_only,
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
        agent = None if args.prepare_only else select_agent(config, args.agent, selector=available_at(path))
        marker = "orquestra-portatil:" + state_dir(root).name + ":" + key
        flags = ["--base-branch", config["base_ref"]] if config["base_ref"] else []
        setup = "run" if config["setup_hooks"] else "skip"
        launch = ["--agent", agent, *model_flags(config, agent, args.role),
                  "--prompt", launch_prompt(args.task, args.role, scope, content)] if agent else []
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
        display({**preview, "executado": True, **record, "launch": result.get("launch")})


def resume_task(root, config, args):
    state = state_dir(root) / "tasks.json"
    content = read_brief(args.brief)
    key = identifier(args.task).casefold()
    if not args.apply:
        record = tasks(state).get(key)
        if not record or record["state"] not in {"active", "resuming"} or not record["selector"]:
            raise KitError("A tarefa ainda não tem worktree ativo conhecido. Consulte status ou use recuperar.")
        display({"task": args.task, "worktree": record["selector"], "anterior": record["agent"],
                 "preferencia": args.agent or "próximo disponível da configuração", "executado": False})
        return
    with mutation(state) as history:
        record = history.get(key)
        if not record or record["state"] != "active" or not record["selector"]:
            raise KitError("A tarefa ainda não tem worktree ativo conhecido. Consulte status ou use recuperar.")
        if record["agent"] and not args.previous_stopped:
            raise KitError("Encerre a edição na sessão anterior e confirme com --previous-stopped.")
        selector = record["selector"]
        agent = select_agent(config, args.agent, record["agent"], ("--worktree", selector))
        model = model_flags(config, agent, record["role"])
        record["state"] = "resuming"
        record["candidate"] = agent
        write_json(state, history)
        result = orca("agent", "launch", "--worktree", selector, "--agent", agent, *model,
                      "--prompt", launch_prompt(args.task, record["role"], record["scope"], content))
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
    config = validate(root, {"schema": 1, "layout": args.layout,
                            "targets": {"repo": "."} if args.layout == "repo" else overrides,
                            "providers": args.providers.split(","), "max_workers": args.max_workers,
                            "base_ref": args.base_ref, "setup_hooks": args.setup_hooks, "models": {}})
    if args.apply:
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


def principal(root, config, args):
    kind = "folder" if config["layout"] == "colecao" else "git"
    if not args.apply:
        display({"abrir_principal_em": str(root), "tipo": kind, "executado": False})
        return
    repo_registration(root, kind, orca("repo", "list").get("repos", []))
    selector = available_at(root)
    sessions = orca("agent", "list", *selector).get("agents", [])
    if any(session.get("state") in {"working", "blocked", "waiting"} for session in sessions):
        raise KitError("Já existe uma sessão ativa nesta pasta. Reuse a principal aberta.")
    agent = select_agent(config, args.agent, selector=selector)
    flags = model_flags(config, agent, "principal")
    prompt = ("Você é a sessão principal. Coordene o projeto neste diretório, preservando as regras "
              "e o SDD se houver. Use as especificações e tickets que já existem. "
              "Consulte .orquestra.json e a skill orquestra-portatil quando disponível. "
              "Aguarde a tarefa ou o pedido de configuração.")
    result = orca("agent", "launch", *selector, "--agent", agent, *flags, "--prompt", prompt)
    display({"abrir_principal_em": str(root), "agente": agent, "launch": result.get("launch", result)})


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version", action="version", version=VERSION)
    cli.add_argument("--root", type=Path, default=Path.cwd(), help="raiz do projeto, coleção ou destino da skill")
    modes = cli.add_subparsers(dest="mode", required=True)
    init = modes.add_parser("init", help="monta configuração de projeto; simulação por padrão")
    init.add_argument("--layout", choices=("repo", "colecao", "monorepo"), required=True)
    init.add_argument("--target", action="append", default=[], metavar="NOME=PASTA")
    init.add_argument("--providers", required=True)
    init.add_argument("--max-workers", type=int, default=2)
    init.add_argument("--base-ref")
    init.add_argument("--setup-hooks", action="store_true")
    install = modes.add_parser("install-skill", help="instala a skill no projeto; simulação por padrão")
    install.add_argument("--providers", required=True)
    check = modes.add_parser("doctor", help="diagnóstico de plataforma, ferramentas e configuração")
    check.add_argument("--offline", action="store_true", help="consulta apenas Git e a configuração, sem Orca")
    main = modes.add_parser("principal", help="abre a principal no projeto global")
    main.add_argument("--agent", choices=AGENTS)
    start = modes.add_parser("start", help="cria worktree e inicia dev ou auditor")
    start.add_argument("task")
    start.add_argument("--target", required=True)
    start.add_argument("--role", choices=("dev", "auditor"), default="dev")
    start.add_argument("--prepare-only", action="store_true", help="cria o worktree e deixa a sessão para depois")
    resume = modes.add_parser("resume", help="troca o agente no mesmo worktree")
    resume.add_argument("task")
    resume.add_argument("--previous-stopped", action="store_true")
    for command in (start, resume):
        command.add_argument("--brief", required=True, type=Path)
        command.add_argument("--agent", choices=AGENTS)
    for command in (init, install, main, start, resume):
        command.add_argument("--apply", action="store_true")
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
    routes = {"init": initialize, "install-skill": install_skill, "doctor": doctor, "recover": recover_task}
    if args.mode in routes:
        routes[args.mode](root, args)
        return
    config = load_config(root)
    if args.mode == "principal":
        principal(root, config, args)
    elif args.mode == "start":
        create_task(root, config, args)
    elif args.mode == "resume":
        resume_task(root, config, args)
    else:
        state = state_dir(root) / "tasks.json"
        if args.mode == "status":
            display({"arquivo": str(state), "tarefas": tasks(state)})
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
