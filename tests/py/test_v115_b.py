"""v1.15 lista unificada, itens 2/3/4 (preflight), 6/24 (autoaprimorar) e 10 (registrar). Amostras montadas em execução."""
import json, os, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from base import CopiaSkill, SKILL, RAIZ

sys.path.insert(0, str(SKILL / "references"))
import preflight  # noqa: E402


def acha(s):
    return [n for n, rx in preflight.PADROES if rx.search(s)]


class PreflightPadroesNovos(unittest.TestCase):
    def test_nomes_novos(self):
        for n in ("credentials.json", "service-account-prod.json", ".npmrc", ".netrc", "_netrc", ".pypirc",
                  ".git-credentials", ".envrc", "cert.p12", "a.PFX", "chave.ppk", "secrets.yaml", "secrets.yml"):
            self.assertTrue(preflight.nome_sensivel(n), n)
        for n in ("credentials.md", "service.json", "npmrc.md", "secrets.py", ".npmrc.example"):
            self.assertFalse(preflight.nome_sensivel(n), n)

    def test_conteudo_positivo(self):
        for s in ["postgres://admin:" + "S3nh4Forte9" + "@db.interno:5432/app",
                  "Authorization: Bearer " + "abcDEF123456ghiJKL7890xyz",
                  '{"client_secret": "' + "q8Zr2LmXv0pTt" + '"}', "api_key: '%s'" % ("k3yV4lor" + "99xx"),
                  '"password": "' + "Tr0ub4dor&3x" + '"']:
            self.assertTrue(acha(s), s[:12])

    def test_falsos_positivos(self):
        for s in ["https://user:<senha>@host/x", "postgres://u:${DB_PASS}@db/app", "redis://u:$SENHA@h",
                  "https://user:***@host", "https://user:password@example.com", "git@github.com:org/repo.git",
                  "Authorization: Bearer <token>", "Authorization: Bearer $TOKEN", '"password": ""',
                  '"api_key": "<sua-chave>"', '"api_key": "your-api-key-here"', '"secret": "${SECRET}"',
                  "password = self.password", 'headers = {"Authorization": f"Bearer {token}"}', "http://localhost:8080/x"]:
            self.assertEqual(acha(s), [], s)


class PreflightPastas(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pg-pfb-"))
        self.pedido = self.tmp / "p.md"
        self.pedido.write_text("revise", encoding="utf-8")
        self.casa = self.tmp / "casa"
        self.casa.mkdir()
        self.proj = self.tmp / "proj"
        self.proj.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def rodar(self, *extra):
        return preflight.main([str(self.pedido), "--home", str(self.casa), "--dir", str(self.proj), *extra])

    def test_limite_de_entradas_falha_fechado(self):
        velho = preflight.MAX_ENTRADAS
        preflight.MAX_ENTRADAS = 5
        try:
            for i in range(8):
                (self.proj / f"a{i}.txt").write_text("x", encoding="utf-8")
            self.assertEqual(self.rodar(), 67)
            self.assertEqual(self.rodar("--permitir", "repo grande revisado"), 0)
        finally:
            preflight.MAX_ENTRADAS = velho

    def test_pasta_de_build_nao_conta_no_limite(self):
        velho = preflight.MAX_ENTRADAS
        preflight.MAX_ENTRADAS = 5
        try:
            (self.proj / "dist").mkdir()
            for i in range(20):
                (self.proj / "dist" / f"b{i}.js").write_text("x", encoding="utf-8")
            self.assertEqual(self.rodar(), 0)
            (self.proj / "dist" / ".env").write_text("x", encoding="utf-8")  # nomes seguem checados
            self.assertEqual(self.rodar(), 67)
        finally:
            preflight.MAX_ENTRADAS = velho

    def test_limite_de_bytes_falha_fechado(self):
        velho = preflight.MAX_BYTES_CONTEUDO
        preflight.MAX_BYTES_CONTEUDO = 100
        try:
            (self.proj / "grande.txt").write_text("y" * 200, encoding="utf-8")
            self.assertEqual(self.rodar(), 67)
        finally:
            preflight.MAX_BYTES_CONTEUDO = velho

    def test_conteudo_com_segredo_bloqueia(self):
        (self.proj / "app.py").write_text('DB = "postgres://admin:' + 'S3nh4Forte9' + '@db:5432/x"\n', encoding="utf-8")
        self.assertEqual(self.rodar(), 67)

    def test_binario_e_codigo_normal_passam(self):
        (self.proj / "img.bin").write_bytes(b"\0\1AKIA" + b"Z" * 16)
        (self.proj / "app.py").write_text('import os\napi_key = os.environ.get("API_KEY")\n', encoding="utf-8")
        (self.proj / "LEIA.md").write_text("use `https://user:<senha>@host` e `Authorization: Bearer <token>`\n", encoding="utf-8")
        self.assertEqual(self.rodar(), 0)

    def _link(self, alvo, nome):
        try:
            os.symlink(alvo, self.proj / nome, target_is_directory=alvo.is_dir())
            return True
        except (OSError, NotImplementedError):
            if os.name == "nt" and alvo.is_dir():
                r = subprocess.run(["cmd", "/c", "mklink", "/J", str(self.proj / nome), str(alvo)], capture_output=True)
                return r.returncode == 0
            return False

    def test_link_para_pasta_de_credenciais_bloqueia_sem_escape(self):
        cred = self.tmp / "fora" / ".ssh"
        cred.mkdir(parents=True)
        (cred / "config").write_text("x", encoding="utf-8")
        if not self._link(cred, "atalho"):
            self.skipTest("sem suporte a symlink/junção")
        self.assertEqual(self.rodar(), 67)
        self.assertEqual(self.rodar("--permitir", "quero"), 67)

    def test_link_para_home_bloqueia(self):
        if not self._link(self.casa, "casa"):
            self.skipTest("sem suporte a symlink/junção")
        self.assertEqual(self.rodar("--permitir", "quero"), 67)

    def test_link_em_laco_termina(self):
        if not self._link(self.proj, "laco"):
            self.skipTest("sem suporte a symlink/junção")
        self.assertEqual(self.rodar(), 0)

    def test_skill_e_repo_passam_como_add_dir(self):
        for d in (SKILL, RAIZ / "plugins"):
            self.assertEqual(preflight.main([str(self.pedido), "--home", str(self.casa), "--dir", str(d)]), 0, str(d))


class AutoaprimorarEstado(CopiaSkill):
    def _licoes(self, n=5):
        linhas = [f"- 2026-12-0{i} | claude | lição {i} | [pendente]" for i in range(1, n + 1)]
        (self.st / "licoes.md").write_text("# Lições\n\n" + "\n".join(linhas) + "\n", encoding="utf-8")

    def test_pedido_nao_grava_estado_ate_confirmar(self):
        self._licoes()
        r = self.py("autoaprimorar.py", "--force", "--embutir")
        self.assertEqual(r.returncode, 2, r.stderr)
        pedido = re.search(r"^PEDIDO: (.+)$", r.stdout, re.M).group(1).strip()
        saida = Path(re.search(r"^SAIDA: (.+)$", r.stdout, re.M).group(1).strip())
        self.assertFalse((self.st / ".estado.json").exists())
        self.assertTrue(Path(pedido).with_name(Path(pedido).stem + ".meta.json").exists())
        self.assertEqual(self.py("autoaprimorar.py", "--confirmar", pedido).returncode, 1)  # sem proposta
        saida.write_text("   ", encoding="utf-8")
        self.assertEqual(self.py("autoaprimorar.py", "--confirmar", pedido).returncode, 1)  # proposta vazia
        self.assertFalse((self.st / ".estado.json").exists())
        saida.write_text("[GEMINI→CLAUDE] ok", encoding="utf-8")
        r = self.py("autoaprimorar.py", "--confirmar", pedido)
        self.assertEqual(r.returncode, 0, r.stderr)
        est = json.loads((self.st / ".estado.json").read_text(encoding="utf-8"))
        self.assertEqual(len(est["incluidas"]), 5)
        # lição nova depois do pedido não é marcada
        with open(self.st / "licoes.md", "a", encoding="utf-8") as h:
            h.write("- 2026-12-09 | claude | lição nova | [pendente]\n")
        r = self.py("autoaprimorar.py", "--marcar", "v9.9")
        self.assertIn("5 lições marcadas", r.stdout)
        self.assertIn("lição nova | [pendente]", (self.st / "licoes.md").read_text(encoding="utf-8"))

    def test_arquivar_local(self):
        (self.st / "licoes.md").write_text("# Lições\n- 2026-12-01 | claude | a | [aplicada v1.0]\n"
                                           "- 2026-12-02 | claude | b | [pendente]\n", encoding="utf-8")
        r = self.py("autoaprimorar.py", "--arquivar-local")
        self.assertEqual(r.returncode, 0, r.stderr)
        txt = (self.st / "licoes.md").read_text(encoding="utf-8")
        self.assertNotIn("| a |", txt)
        self.assertIn("| b |", txt)
        self.assertIn("| a |", (self.st / "licoes-arquivo.md").read_text(encoding="utf-8"))
        (self.st / "config.json").write_text('{"doc_id": "ID_DE_TESTE_123"}', encoding="utf-8")
        self.assertEqual(self.py("autoaprimorar.py", "--arquivar-local").returncode, 1)


class RegistrarTimeout(CopiaSkill):
    def test_sucesso_com_exit_124_nao_vira_tempo_esgotado(self):
        j = self.st / "r.json"
        j.write_text(json.dumps({"response": "[GEMINI→CLAUDE] ok", "status": "SUCCESS"}), encoding="utf-8")
        e = self.st / "r.err"
        e.write_text("timed out waiting for telemetry", encoding="utf-8")
        r = self.py("registrar.py", j, e, self.st / "s.md", "m", "90", "", "3", "124", "10", "1", "")
        self.assertEqual(r.returncode, 0, r.stderr)
        lic = self.st / "licoes.md"
        self.assertFalse(lic.exists() and "tempo esgotado" in lic.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
