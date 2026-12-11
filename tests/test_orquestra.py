import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import json


def json_load(path):
    return json.loads(path.read_text(encoding="utf-8"))


MODULE = Path(__file__).resolve().parents[1] / "skills" / "orquestra-portatil" / "scripts" / "orquestra.py"
SPEC = importlib.util.spec_from_file_location("orquestra", MODULE)
kit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(kit)


class KitTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="orquestra-portatil-teste-")
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name).resolve()
        self.project = self.folder / "SaaS com espaços"
        self.project.mkdir()
        self.state = self.folder / "estado"
        self.agent_calls = []
        self.patches = patch.object(kit, "state_dir", return_value=self.state)
        self.patches.start()
        self.addCleanup(self.patches.stop)

    def git_init(self, path):
        path.mkdir(exist_ok=True, parents=True)
        subprocess.run(["git", "init", "-q", str(path)], capture_output=True, check=True)

    def cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()):
            kit.run(kit.parser().parse_args(["--root", str(self.project), *args]))

    def init(self, layout, *targets, limit=10, apply=True, posts="none", providers="claude"):
        arguments = ["init", "--layout", layout, "--providers", providers,
                     "--max-workers", str(limit), "--posts", posts]
        for target in targets:
            arguments.extend(["--target", target])
        if apply:
            arguments.append("--apply")
        self.cli(*arguments)

    def fake_orca(self, *args):
        self.agent_calls.append(args)
        if args[:2] == ("repo", "list"):
            return {"repos": []}
        if args[:2] == ("repo", "add"):
            return {"repo": {"id": f"repo-{Path(args[3]).name}"}}
        if args[:2] == ("agent", "installed"):
            return {"agents": [{"id": agent} for agent in ("claude", "codex", "antigravity")]}
        if args[:2] == ("worktree", "create"):
            name = args[args.index("--name") + 1]
            return {"worktree": {"id": f"repo::/checkout/{name}"}, "launch": {"ok": True}}
        if args[:2] == ("agent", "launch"):
            return {"outcome": {"kind": "terminal"}}
        if args[:2] == ("terminal", "create"):
            return {"terminal": {"handle": f"term_teste_{len(self.agent_calls)}"}}
        if args[:2] == ("terminal", "list"):
            return {"terminals": []}
        if args[:2] == ("agent", "list"):
            return {"agents": []}
        raise AssertionError(args)

    def session_prompt(self):
        """O Claude recebe o briefing por arquivo, lido na primeira mensagem."""
        return next((self.state / "sessoes").glob("*.md")).read_text(encoding="utf-8")

    def start(self, number, name="repo", *other):
        brief = self.folder / "brief.md"
        brief.write_text("Alterar somente os arquivos envolvidos. Testar.", encoding="utf-8")
        self.cli("start", f"tarefa-{number}", "--target", name, "--brief", str(brief), "--apply", *other)
        return brief

    def test_monorepo_e_previa_sem_escrita(self):
        self.git_init(self.project)
        (self.project / "frontend").mkdir()
        self.init("monorepo", "front=frontend", apply=False)
        self.assertFalse((self.project / kit.CONFIG).exists())
        self.init("monorepo", "front=frontend")
        with patch.object(kit, "orca", side_effect=self.fake_orca):
            self.start(1, "front")
        call = next(args for args in self.agent_calls if args[:2] == ("worktree", "create"))
        self.assertIn("--no-parent", call)
        self.assertIn("Escopo de edição relativo ao checkout: frontend.", self.session_prompt())

    def test_colecao_com_raizes_git_separadas(self):
        self.git_init(self.project / "frontend" / "web")
        self.git_init(self.project / "backend" / "api")
        self.init("colecao", "front=frontend/web", "api=backend/api")
        with patch.object(kit, "orca", side_effect=self.fake_orca):
            self.start(1, "api")
        call = next(args for args in self.agent_calls if args[:2] == ("worktree", "create"))
        self.assertIn("id:repo-api", call)
        self.assertIn(f"path:{self.project}", call)
        self.assertIn("--parent-worktree", call)

    def test_rejeita_alvo_fora_do_projeto(self):
        self.git_init(self.project)
        with self.assertRaises(kit.KitError):
            self.init("colecao", "outro=..")
        self.assertFalse((self.project / kit.CONFIG).exists())

    def test_dez_vagas_e_liberacao_com_worktree_preservado(self):
        self.git_init(self.project)
        self.init("repo")
        with patch.object(kit, "orca", side_effect=self.fake_orca):
            for number in range(10):
                self.start(number)
            with self.assertRaisesRegex(kit.KitError, "Limite de devs"):
                self.start(10)
            self.cli("complete", "tarefa-0")
            self.start(10)
        history = kit.tasks(self.state / "tasks.json")
        self.assertEqual("finished", history["tarefa-0"]["state"])
        self.assertEqual("id:repo::/checkout/tarefa-0", history["tarefa-0"]["selector"])

    def test_troca_manual_mantem_worktree_e_recusa_sessao_do_fornecedor_anterior(self):
        self.git_init(self.project)
        self.init("repo", providers="claude,codex")
        with patch.object(kit, "orca", side_effect=self.fake_orca):
            self.cli("principal", "--agent", "claude", "--apply")
            brief = self.start(1)
            old = kit.state_dir(self.project) / "sessoes"
            old_handle = next(path.stem for path in old.glob("term_*.json"))
            with self.assertRaisesRegex(kit.KitError, "Encerre a edição"):
                self.cli("resume", "tarefa-1", "--brief", str(brief), "--apply")
            with self.assertRaisesRegex(kit.KitError, "troca é manual"):
                self.cli("principal", "--agent", "codex", "--apply")
            with patch.object(kit.os, "environ", {**kit.os.environ, "ORCA_TERMINAL_HANDLE": old_handle}):
                with self.assertRaisesRegex(kit.KitError, "fora de uma sessão de agente"):
                    self.cli("principal", "--agent", "codex", "--operator-switch", "--previous-stopped", "--apply")
            self.cli("principal", "--agent", "codex", "--operator-switch", "--previous-stopped", "--apply")
            with patch.object(kit.os, "environ", {**kit.os.environ, "ORCA_TERMINAL_HANDLE": old_handle}):
                with self.assertRaisesRegex(kit.KitError, "Esta rodada usa codex"):
                    self.cli("resume", "tarefa-1", "--brief", str(brief), "--previous-stopped", "--apply")
            self.cli("resume", "tarefa-1", "--brief", str(brief), "--previous-stopped", "--apply")
        terminals = [call for call in self.agent_calls if call[:2] == ("terminal", "create")]
        self.assertEqual(4, len(terminals))
        self.assertIn("id:repo::/checkout/tarefa-1", terminals[1])
        self.assertIn("id:repo::/checkout/tarefa-1", terminals[3])
        self.assertTrue(terminals[3][terminals[3].index("--command") + 1].startswith("codex "))
        self.assertEqual("codex", kit.principal_state(self.project)["agent"])

    def test_kit_requer_principal_e_recusa_outro_fornecedor_na_atribuicao(self):
        self.git_init(self.project)
        self.init("repo", providers="claude,codex")
        with patch.object(kit, "orca", side_effect=self.fake_orca):
            with self.assertRaisesRegex(kit.KitError, "Abra a Principal"):
                self.start(1)
            self.cli("principal", "--agent", "claude", "--apply")
            with self.assertRaisesRegex(kit.KitError, "Esta rodada usa claude"):
                self.start(1, "repo", "--agent", "codex")
            self.assertFalse(any(call[:2] == ("worktree", "create") for call in self.agent_calls))
        principal = next(call for call in self.agent_calls if call[:2] == ("terminal", "create"))
        self.assertIn(f"path:{self.project}", principal)
        self.assertIn(f"principal - {self.project.name}", principal)
        self.assertIn("Fornecedor ativo desta sessão: claude", self.session_prompt())

    def test_fornecedor_indisponivel_nao_pula_para_outro(self):
        self.git_init(self.project)
        self.init("repo", providers="claude,codex")
        with patch.object(kit, "orca", side_effect=self.fake_orca):
            self.cli("principal", "--agent", "claude", "--apply")
            with patch.object(kit, "installed", return_value={"codex"}):
                with self.assertRaisesRegex(kit.KitError, "não troca de fornecedor automaticamente"):
                    self.start(1)
        self.assertEqual("claude", kit.principal_state(self.project)["agent"])

    def test_instalacao_repetida_preserva_outra_versao(self):
        self.cli("install-skill", "--providers", "claude,codex,antigravity", "--apply")
        self.cli("install-skill", "--providers", "claude,codex,antigravity", "--apply")
        existing = self.project / ".claude/skills/orquestra-portatil/SKILL.md"
        existing.write_text("edição local", encoding="utf-8")
        with self.assertRaisesRegex(kit.KitError, "outra versão"):
            self.cli("install-skill", "--providers", "claude,codex", "--apply")
        self.assertEqual("edição local", existing.read_text(encoding="utf-8"))

    def test_reserva_sobrevive_falha_e_recupera_worktree_real(self):
        self.git_init(self.project)
        self.init("repo", limit=1)

        def create_sem_resposta(*args):
            if args[:2] == ("worktree", "create"):
                raise kit.KitError("runtime_timeout")
            return self.fake_orca(*args)

        with patch.object(kit, "orca", side_effect=create_sem_resposta):
            with self.assertRaisesRegex(kit.KitError, "runtime_timeout"):
                self.start(1)
        record = kit.tasks(self.state / "tasks.json")["tarefa-1"]
        self.assertEqual("reserved", record["state"])
        with patch.object(kit, "orca", return_value={
            "truncated": False, "worktrees": [{"id": "repo::/checkout/existente", "comment": record["marker"]}]
        }):
            self.cli("recover", "tarefa-1")
        self.assertEqual("id:repo::/checkout/existente", kit.tasks(self.state / "tasks.json")["tarefa-1"]["selector"])

    def test_localkit_dentro_do_git_e_ignorado_e_nota_preservada(self):
        self.git_init(self.project)
        self.init("repo")
        note = self.project / "localkit" / "MEMORIA.md"
        self.assertTrue(note.is_file())
        self.assertTrue((note.parent / "MODELO-PASSAGEM.md").is_file())
        policy = note.parent / kit.PROVIDER_POLICY_FILE
        self.assertIn("Troca manual pelo operador", policy.read_text(encoding="utf-8"))
        subprocess.run(["git", "check-ignore", "-q", "--", policy.relative_to(self.project).as_posix()],
                       cwd=self.project, capture_output=True, check=True)
        note.write_text("memória da equipe", encoding="utf-8")
        self.cli("localkit", "--apply")
        self.assertEqual("memória da equipe", note.read_text(encoding="utf-8"))
        result = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"],
                                cwd=self.project, capture_output=True, text=True, check=True)
        self.assertNotIn("localkit", result.stdout)
        self.assertIn(".orquestra.json", result.stdout)

    def test_colecao_com_memoria_global_e_por_repo_sem_embutir_as_notas(self):
        backend = self.project / "backend"
        self.git_init(backend)
        self.init("colecao", "api=backend")
        global_note = self.project / "localkit" / "MEMORIA.md"
        global_note.write_text("texto privado de exemplo", encoding="utf-8")
        self.cli("localkit", "--target", "api", "--apply")
        backend_note = backend / "localkit" / "MEMORIA.md"
        self.assertTrue(backend_note.is_file())
        with patch.object(kit, "orca", side_effect=self.fake_orca):
            self.start(1, "api")
        prompt = self.session_prompt()
        self.assertIn(str(global_note), prompt)
        self.assertIn(str(backend_note), prompt)
        self.assertNotIn("texto privado de exemplo", prompt)

    def test_alias_local_preserva_arquivo_existente(self):
        self.git_init(self.project)
        (self.project / "local").mkdir()
        note = self.project / "local" / "MEMORIA.md"
        note.write_text("usar sem reescrever", encoding="utf-8")
        self.cli("init", "--layout", "repo", "--providers", "codex", "--memory-dir", "local", "--apply")
        self.assertEqual("usar sem reescrever", note.read_text(encoding="utf-8"))
        self.assertFalse((self.project / "localkit").exists())
        self.assertEqual("local", kit.load_config(self.project)["memory_dir"])

    def test_recusa_pasta_com_arquivo_ja_versionado(self):
        self.git_init(self.project)
        folder = self.project / "localkit"
        folder.mkdir()
        note = folder / "MEMORIA.md"
        note.write_text("já indexado", encoding="utf-8")
        subprocess.run(["git", "add", str(note)], cwd=self.project, capture_output=True, check=True)
        with self.assertRaisesRegex(kit.KitError, "contém arquivos versionados"):
            self.init("repo")
        self.assertFalse((self.project / kit.CONFIG).exists())
        self.assertFalse((folder / ".gitignore").exists())

    def test_posto_fixo_reutiliza_pasta_e_preserva_alteracoes(self):
        self.git_init(self.project)
        subprocess.run(["git", "-C", str(self.project), "-c", "user.name=Teste",
                        "-c", "user.email=teste@example.invalid", "commit", "--allow-empty", "-m", "Base"],
                       capture_output=True, check=True)
        base = subprocess.check_output(["git", "-C", str(self.project), "branch", "--show-current"],
                                       text=True).strip()
        self.cli("init", "--layout", "repo", "--providers", "codex", "--base-ref", base, "--apply")
        path = self.folder / f"{self.project.name}-dev2"
        subprocess.run(["git", "-C", str(self.project), "worktree", "add", "--detach", str(path)],
                       capture_output=True, check=True)
        brief = self.folder / "brief.md"
        brief.write_text("Verificar o posto fixo.", encoding="utf-8")
        (self.project / "localkit" / "MEMORIA.md").write_text("Regra de ensaio.", encoding="utf-8")
        config = kit.load_config(self.project)
        prompt = kit.fixed_memory_context(path, self.project, self.project, config)
        cache = "localkit/.orquestra-portatil-repositorio.md"
        self.assertIn(cache, prompt)
        self.assertNotIn("Regra de ensaio.", prompt)
        self.assertEqual("Regra de ensaio.", (path / cache).read_text(encoding="utf-8"))
        subprocess.run(["git", "-C", str(path), "check-ignore", "-q", "--", cache],
                       capture_output=True, check=True)

        def assign(task):
            self.cli("start", task, "--target", "repo", "--post", "dev2", "--brief", str(brief),
                     "--prepare-only", "--apply")

        with patch.object(kit, "orca", return_value={"worktree": {"id": "repo::/posto/dev2"}}):
            assign("primeira")
            with self.assertRaisesRegex(kit.KitError, "ocupado"):
                assign("segunda")
            self.cli("complete", "primeira")
            dirty = path / "trabalho.md"
            dirty.write_text("dado local", encoding="utf-8")
            with self.assertRaisesRegex(kit.KitError, "alterações locais"):
                assign("segunda")
            self.assertEqual("dado local", dirty.read_text(encoding="utf-8"))
            subprocess.run(["git", "-C", str(path), "add", "--", "trabalho.md"], capture_output=True, check=True)
            subprocess.run(["git", "-C", str(path), "-c", "user.name=Teste",
                            "-c", "user.email=teste@example.invalid", "commit", "-m", "Preserva resultado"],
                           capture_output=True, check=True)
            assign("segunda")

        branch = subprocess.check_output(["git", "-C", str(path), "branch", "--show-current"], text=True).strip()
        history = kit.tasks(self.state / "tasks.json")
        self.assertEqual("task/segunda", branch)
        self.assertEqual(history["primeira"]["selector"], history["segunda"]["selector"])
        first = subprocess.check_output(["git", "-C", str(path), "show", "task/primeira:trabalho.md"], text=True)
        self.assertEqual("dado local", first)


    def commit(self, path, message):
        subprocess.run(["git", "-C", str(path), "-c", "user.name=Teste", "-c", "user.email=teste@example.invalid",
                        "commit", "--allow-empty", "-q", "-m", message], capture_output=True, check=True)

    def test_init_usa_postos_fixos_por_padrao(self):
        self.git_init(self.project)
        self.cli("init", "--layout", "repo", "--providers", "claude", "--base-ref", "main", "--apply")
        self.assertEqual(["dev2", "dev3", "auditor"], kit.load_config(self.project)["posts"])

    def test_base_da_tarefa_e_a_remota_nunca_o_head_da_principal(self):
        remote = self.folder / "remoto.git"
        subprocess.run(["git", "init", "-q", "--bare", str(remote)], capture_output=True, check=True)
        self.git_init(self.project)
        subprocess.run(["git", "-C", str(self.project), "switch", "-q", "-c", "main"], capture_output=True)
        self.commit(self.project, "Base")
        subprocess.run(["git", "-C", str(self.project), "remote", "add", "origin", str(remote)], check=True)
        subprocess.run(["git", "-C", str(self.project), "push", "-q", "origin", "main"], capture_output=True, check=True)
        subprocess.run(["git", "-C", str(self.project), "switch", "-q", "-c", "feat/trabalho-da-principal"],
                       capture_output=True, check=True)
        self.commit(self.project, "Commit que nao e da tarefa")
        self.assertEqual("origin/main", kit.task_base(self.project, {"base_ref": "main"}))
        with self.assertRaisesRegex(kit.KitError, "base-ref"):
            kit.task_base(self.project, {"base_ref": None})

    def test_sem_base_e_sem_remoto_recusa_em_vez_de_usar_o_head(self):
        self.git_init(self.project)
        self.commit(self.project, "Base")
        with self.assertRaisesRegex(kit.KitError, "HEAD da principal"):
            kit.task_base(self.project, {"base_ref": None})

    def test_prompt_do_posto_traz_nome_e_regras_do_papel(self):
        config = {"layout": "repo"}
        name = kit.session_name("dev2", self.project, config, "repo")
        self.assertEqual(f"dev2 - {self.project.name}", name)
        prompt = kit.launch_prompt("tarefa-1", "dev", ".", "Briefing.", name=name)
        self.assertIn(f"`dev2 - {self.project.name}`", prompt)
        self.assertIn("você é um dev da orquestra", kit.role_rules("dev"))
        self.assertIn("você é o auditor", kit.role_rules("auditor"))
        self.assertIn("principal da orquestra", kit.role_rules("principal"))
        colecao = kit.session_name("dev3", self.project, {"layout": "colecao"}, "api")
        self.assertEqual(f"dev3 - {self.project.name} · api", colecao)


    def test_colecao_com_quantos_devs_quiser_e_postos_acrescentados(self):
        for repo in ("frontend", "backend"):
            self.git_init(self.project / repo)
        self.cli("init", "--layout", "colecao", "--target", "web=frontend", "--target", "api=backend",
                 "--providers", "claude", "--base-ref", "main", "--posts", "dev2,dev3,dev4,dev5,auditor", "--apply")
        config = kit.load_config(self.project)
        self.assertEqual(4, config["max_workers"])
        self.assertEqual(self.folder / f"{self.project.name}-dev5" / "backend",
                         kit.post_checkout(self.project, config, "dev5", "api"))
        self.assertEqual(f"dev5 - {self.project.name} · api", kit.session_name("dev5", self.project, config, "api"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            kit.run(kit.parser().parse_args(["--root", str(self.project), "postos", "--add", "dev6,auditor2"]))
        self.assertIn("dev6", out.getvalue())
        self.assertNotIn("dev6", kit.load_config(self.project)["posts"])
        updated = kit.add_posts(self.project, config, "dev6,auditor2", True)
        self.assertEqual(["dev2", "dev3", "dev4", "dev5", "auditor", "dev6", "auditor2"],
                         kit.load_config(self.project)["posts"])
        self.assertEqual(5, updated["max_workers"])
        with self.assertRaisesRegex(kit.KitError, "Posto inválido"):
            kit.add_posts(self.project, updated, "devX", False)

    def test_claude_abre_em_terminal_com_nome_modo_e_regras(self):
        self.git_init(self.project)
        self.init("repo")
        with patch.object(kit, "orca", side_effect=self.fake_orca):
            self.start(1)
        self.assertFalse(any(call[:2] == ("agent", "launch") for call in self.agent_calls))
        created = next(call for call in self.agent_calls if call[:2] == ("worktree", "create"))
        self.assertNotIn("--agent", created)
        terminal = next(call for call in self.agent_calls if call[:2] == ("terminal", "create"))
        name = f"tarefa-1 - {self.project.name}"
        self.assertEqual(name, terminal[terminal.index("--title") + 1])
        self.assertIn("id:repo::/checkout/tarefa-1", terminal)
        command = terminal[terminal.index("--command") + 1]
        self.assertTrue(command.startswith(f'claude -n "{name}" --permission-mode auto '))
        self.assertIn("regras-dev.md", command)
        prompt_file = next((self.state / "sessoes").glob("*.md"))
        self.assertIn(str(prompt_file), command)
        self.assertIn("Alterar somente os arquivos envolvidos.", prompt_file.read_text(encoding="utf-8"))

    def test_antigravity_segue_por_agent_launch_com_as_regras_no_prompt(self):
        with patch.object(kit, "orca", side_effect=self.fake_orca):
            kit.open_session(self.project, {}, ("--worktree", "id:x"), "antigravity", [], "auditor",
                             "auditor - proj", "t1", "Briefing.")
        launch = self.agent_calls[-1]
        self.assertEqual(("agent", "launch"), launch[:2])
        self.assertIn("você é o auditor", launch[-1])

    def test_codex_e_gemini_abrem_em_terminal_no_mesmo_modo_com_as_regras_no_arquivo(self):
        with patch.object(kit, "orca", side_effect=self.fake_orca):
            kit.open_session(self.project, {}, ("--worktree", "id:x"), "codex", ["--model", "gpt-5", "--effort", "high"],
                             "dev", "dev2 - proj", "t1", "Briefing codex.")
            kit.open_session(self.project, {"permission_mode": "plan"}, ("--worktree", "id:y"), "gemini", [],
                             "auditor", "auditor - proj", "t2", "Briefing gemini.")
        codex, gemini = self.agent_calls[-2:]
        self.assertEqual(("terminal", "create"), codex[:2])
        self.assertEqual("dev2 - proj", codex[codex.index("--title") + 1])
        command = codex[codex.index("--command") + 1]
        self.assertTrue(command.startswith("codex -s workspace-write -a on-request -m gpt-5 "
                                           "-c model_reasoning_effort=high "))
        command = gemini[gemini.index("--command") + 1]
        self.assertTrue(command.startswith('gemini --approval-mode plan -i "Leia o arquivo '))
        files = {path.name: path.read_text(encoding="utf-8") for path in (self.state / "sessoes").glob("*.md")}
        self.assertIn("você é um dev da orquestra", files["dev2-proj-t1.md"])
        self.assertIn("você é o auditor", files["auditor-proj-t2.md"])
        with self.assertRaisesRegex(kit.KitError, "não aceita esforço"):
            kit.cli_model_flags("gemini", ["--model", "x", "--effort", "high"])

    def test_comando_recusa_o_que_o_shell_expandiria(self):
        with self.assertRaisesRegex(kit.KitError, "não suportado"):
            kit.claude_command({}, "dev2 - $proj", "dev", [], self.folder / "p.md")
        command = kit.claude_command({"permission_mode": "plan"}, "dev2 - proj", "dev",
                                     ["--model", "opus"], self.folder / "p.md")
        self.assertIn("--permission-mode plan --model opus", command)


    def homes(self):
        homes = {agent: self.folder / f"home-{agent}" for agent in ("claude", "codex", "gemini")}
        return patch.object(kit, "agent_home", side_effect=lambda agent: homes[agent]), homes

    def test_barra_configura_os_tres_agentes_e_preserva_o_resto(self):
        patcher, homes = self.homes()
        homes["claude"].mkdir()
        (homes["claude"] / "settings.json").write_text('{"model": "opus"}', encoding="utf-8")
        homes["codex"].mkdir()
        (homes["codex"] / "config.toml").write_text('# meu comentário\nmodel = "gpt"\n\n[tui]\ntheme = "dark"\n\n'
                                                     '[projects.x]\ntrust_level = "trusted"\n', encoding="utf-8")
        with patcher:
            self.cli("barra")
            self.assertFalse((homes["claude"] / "orquestra-statusline.js").exists())
            self.cli("barra", "--apply")
        claude = json_load(homes["claude"] / "settings.json")
        self.assertEqual("opus", claude["model"])
        self.assertIn("orquestra-statusline.js", claude["statusLine"]["command"])
        self.assertIn("rate_limits", (homes["claude"] / "orquestra-statusline.js").read_text(encoding="utf-8"))
        codex = (homes["codex"] / "config.toml").read_text(encoding="utf-8")
        self.assertIn("# meu comentário", codex)
        self.assertIn('[tui]\nstatus_line = ["model-with-reasoning"', codex)
        self.assertIn('"five-hour-limit", "weekly-limit"', codex)
        self.assertIn('theme = "dark"', codex)
        self.assertLess(codex.index("status_line"), codex.index("[projects.x]"))
        gemini = json_load(homes["gemini"] / "settings.json")
        self.assertEqual(kit.GEMINI_FOOTER_ITEMS, gemini["ui"]["footer"]["items"])
        self.assertFalse(gemini["ui"]["footer"]["hideContextPercentage"])

    def test_barra_nao_troca_a_existente_sem_force(self):
        patcher, homes = self.homes()
        homes["claude"].mkdir()
        mine = {"statusLine": {"type": "command", "command": "node minha.js"}}
        (homes["claude"] / "settings.json").write_text(kit.json.dumps(mine), encoding="utf-8")
        homes["codex"].mkdir()
        (homes["codex"] / "config.toml").write_text('[tui]\nstatus_line = ["model"]\n', encoding="utf-8")
        with patcher:
            self.cli("barra", "--apply")
            self.assertEqual(mine, json_load(homes["claude"] / "settings.json"))
            self.assertIn('status_line = ["model"]', (homes["codex"] / "config.toml").read_text(encoding="utf-8"))
            self.cli("barra", "--apply", "--force", "--agents", "claude,codex")
        self.assertIn("orquestra-statusline.js", json_load(homes["claude"] / "settings.json")["statusLine"]["command"])
        codex = (homes["codex"] / "config.toml").read_text(encoding="utf-8")
        self.assertEqual(1, codex.count("status_line"))
        self.assertIn("model-with-reasoning", codex)


if __name__ == "__main__":
    unittest.main()
