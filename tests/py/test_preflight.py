"""v1.15 (Q2): preflight.py só com stdlib; amostras montadas em tempo de execução (o repositório não guarda chaves)."""
import json, os, sys, tempfile, shutil
from pathlib import Path
from unittest import mock
from base import SKILL

sys.path.insert(0, str(SKILL / "references"))
import preflight  # noqa: E402
import unittest  # noqa: E402

POSITIVOS = ["AKIA" + "Z" * 16, "ghp_" + "a1B2" * 9, "github_pat_" + "x1" * 12, "sk-ant-" + "api03" * 5,
             "sk-" + "Ab1" * 12, "AIza" + "S" * 35, "xoxp-" + "1" * 12, "rk_live_" + "9" * 22,
             "eyJ" + "a" * 10 + ".eyJ" + "b" * 10 + "." + "c" * 10, "-----BEGIN OPENSSH PRIVATE" + " KEY-----",
             "export GITHUB_ACCESS_" + "TOKEN=abcdefgh1234", '"private_key_id": "' + "a" * 40 + '"']
NEGATIVOS = ["nunca mande .env nem tokens", "API_KEY=$VALOR", "SECRET=<seu valor>", "sk-curto", "a chave AKIA é da AWS",
             "this-is-a-very-long-kebab-case-identifier-name", "xAKIA" + "Z" * 16 + "Q", "password: use o gerenciador"]


# r1 agy: "=", "/", "?" e "@" antes da chave não podem esconder o segredo
PREFIXADOS = ["AWS_ACCESS_KEY_ID=" + "AKIA" + "Z" * 16, "GITHUB_TOKEN=" + "ghp_" + "a1B2" * 9,
              "https://maps.googleapis.com/maps/api/js?key=" + "AIza" + "S" * 35,
              "https://" + "ghp_" + "a1B2" * 9 + "@github.com/org/repo.git", "HF_TOKEN=hf_" + "a1" * 16,
              "SLACK_BOT_TOKEN=xoxb-" + "1" * 12, "STRIPE_KEY=sk_live_" + "9" * 22,
              "Cookie: token=eyJ" + "a" * 10 + ".eyJ" + "b" * 10 + "." + "c" * 10, "API_" + "KEY=abc123def456ghi"]
# código normal (Python/JS/TS) não é atribuição de segredo estilo .env
CODIGO = ['api_key = os.environ.get("API_KEY")', "password = self.password", "secret = secrets.token_hex(32)",
          'access_token = resp.json()["access_token"]', "API_KEY = process.env.API_KEY", "const API_KEY = process.env.API_KEY;",
          "API_KEY = secrets.token_hex(32)", 'API_KEY = os.getenv("API_KEY")', "SECRET_KEY = config.SECRET_KEY",
          "DB_PASSWORD = settings.DB_PASSWORD", "self.API_KEY = self.api_key", "PASSWORD_FILE=/run/secrets/db_password",
          "SECRET_NAME=producao-principal", "PASSWORD_HASH=pbkdf2sha256abcdef", "AUTH_TOKEN_HEADER=Authorization"]


class TestPreflight(unittest.TestCase):
    def acha(self, s):
        return [n for n, rx in preflight.PADROES if rx.search(s)]

    def test_positivos(self):
        for s in POSITIVOS:
            self.assertTrue(self.acha("texto\n" + s + " fim"), s[:10])

    def test_negativos(self):
        for s in NEGATIVOS:
            self.assertEqual(self.acha(s), [], s)

    def test_nomes(self):
        for n in (".env", ".env.local", "srv.pem", "a.KEY", "id_ed25519"):
            self.assertTrue(preflight.nome_sensivel(n), n)
        for n in (".env.example", ".env.sample", "x.pem.template", "env.md", "chave.txt", "keys.py"):
            self.assertFalse(preflight.nome_sensivel(n), n)

    def test_tamanho_igual_ao_antigo(self):
        self.assertEqual(preflight.tamanho('a"b\\', ["x y", ""]), 4 + 1 + 1 + 3 + 6 + 3 + 256)

    def test_prefixados_r1(self):
        for s in PREFIXADOS:
            self.assertTrue(self.acha("texto\n" + s + "\nfim"), s[:14])

    def test_codigo_normal_nao_dispara(self):
        for s in CODIGO:
            self.assertEqual(self.acha("def f():\n" + s + "\n"), [], s)


class TestPreflightPastas(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pg-pf-"))
        self.pedido = self.tmp / "p.md"
        self.pedido.write_text("revise", encoding="utf-8")
        self.casa = self.tmp / "casa"
        self.casa.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def rodar(self, *extra):
        return preflight.main([str(self.pedido), "--home", str(self.casa), *extra])

    def test_subpasta_de_credenciais_bloqueia_sem_escape(self):
        for c in (".ssh", ".aws", ".gnupg", ".kube"):  # .gemini/.docker de projeto: liberáveis desde a v1.16.2 (test_v1162_seguranca)
            d = self.tmp / ("proj" + c)
            (d / "bk" / c).mkdir(parents=True)
            (d / "bk" / c / "config").write_text("x", encoding="utf-8")
            self.assertEqual(self.rodar("--dir", str(d)), 67, c)
            self.assertEqual(self.rodar("--dir", str(d), "--permitir", "teste"), 67, c)
        ok = self.tmp / "limpo"
        (ok / "src").mkdir(parents=True)
        self.assertEqual(self.rodar("--dir", str(ok)), 0)

    def test_traco_duplo_como_motivo_e_home_vazio(self):
        (self.tmp / "d").mkdir()
        (self.tmp / "d" / ".env").write_text("x", encoding="utf-8")
        self.assertEqual(self.rodar("--dir", str(self.tmp / "d"), "--permitir", "--", "--", "agy", "-p"), 0)
        self.assertEqual(preflight.main([str(self.pedido), "--", "agy"]), 0)
        velho = os.environ.get("HOME")
        os.environ["HOME"] = ""
        try:  # HOME vazio: cai no Path.home(); passar a própria casa continua bloqueado
            self.assertEqual(preflight.main([str(self.pedido), "--dir", str(Path.home())]), 67)
        finally:
            if velho is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = velho

    def _symlink_ou_pular(self, alvo, link, target_is_directory=False):
        try:
            os.symlink(str(alvo), str(link), target_is_directory=target_is_directory)
        except (OSError, NotImplementedError) as e:
            self.skipTest(f"symlink indisponível neste ambiente: {e}")

    def test_file_pasta_proibida_bloqueio_duro(self):
        agy = self.tmp / "agy"
        (agy / "sub").mkdir(parents=True)
        (agy / "sub" / "sessao.txt").write_text("sem-padrao", encoding="utf-8")
        (self.casa / ".ssh").mkdir()
        (self.casa / ".ssh" / "config").write_text("Host x\n", encoding="utf-8")
        (self.casa / ".docker").mkdir()
        (self.casa / ".docker" / "config.json").write_text('{"auths":{}}', encoding="utf-8")
        (self.casa / ".pgpass").write_text("localhost:5432:db:u:p\n", encoding="utf-8")
        for alvo in (agy / "sub" / "sessao.txt", self.casa / ".ssh" / "config",
                     self.casa / ".docker" / "config.json", self.casa / ".pgpass"):
            self.assertEqual(self.rodar("--agy-dir", str(agy), "--file", str(alvo)), 67, alvo)
            self.assertEqual(self.rodar("--agy-dir", str(agy), "--file", str(alvo), "--permitir", "teste"), 67, alvo)
            self.assertEqual(preflight.main(["--checar-arquivos", "--home", str(self.casa),
                                             "--agy-dir", str(agy), "--file", str(alvo), "--permitir", "teste"]), 67, alvo)

    def test_file_nome_sensivel_liberavel_com_log(self):
        proj = self.casa / "proj"
        proj.mkdir()
        envf = proj / ".env"
        envf.write_text("DB_PASS=abc\n", encoding="utf-8")
        logf = self.tmp / "seg.jsonl"
        self.assertEqual(self.rodar("--file", str(envf)), 67)
        self.assertEqual(preflight.main(["--checar-arquivos", "--home", str(self.casa), "--file", str(envf)]), 67)
        self.assertEqual(self.rodar("--file", str(envf), "--permitir", "revisao", "--log", str(logf)), 0)
        reg = json.loads(logf.read_text(encoding="utf-8").strip())
        self.assertIn("arquivo sensível por nome", reg["tipos"])
        self.assertNotIn("segredo em conteúdo de arquivo", reg["tipos"])

    def test_file_tamanho_e_binario_antes_de_ler(self):
        proj = self.casa / "proj"
        proj.mkdir()
        binf = proj / "img.bin"
        binf.write_bytes(b"\x89PNG\r\n\x00\x01dados")
        self.assertEqual(preflight.main(["--checar-arquivos", "--home", str(self.casa), "--file", str(binf)]), 64)
        self.assertEqual(self.rodar("--file", str(binf)), 64)
        # arquivo sensível binário: sem --permitir bloqueia com 67; com --permitir barra binário com 64
        p12 = proj / "cert.p12"
        p12.write_bytes(b"\x00\x01\x02cert")
        self.assertEqual(self.rodar("--file", str(p12)), 67)
        self.assertEqual(self.rodar("--file", str(p12), "--permitir", "teste"), 64)
        # tamanho acima de MAX_ARQ_F (individual e soma)
        g1 = proj / "g1.txt"
        g1.write_text("a" * (preflight.MAX_ARQ_F + 10), encoding="utf-8")
        self.assertEqual(preflight.main(["--checar-arquivos", "--home", str(self.casa), "--file", str(g1)]), 65)
        m1, m2 = proj / "m1.txt", proj / "m2.txt"
        metade = preflight.MAX_ARQ_F // 2 + 100
        m1.write_text("a" * metade, encoding="utf-8")
        m2.write_text("b" * metade, encoding="utf-8")
        self.assertEqual(preflight.main(["--checar-arquivos", "--home", str(self.casa), "--file", str(m1), "--file", str(m2)]), 65)

    def test_file_symlink_alvo_proibido_ou_sensivel(self):
        proj = self.casa / "proj"
        proj.mkdir()
        agy = self.tmp / "agy"
        agy.mkdir()
        (agy / "cookies.db").write_bytes(b"\x00sqlite")
        (proj / ".env").write_text("A=1\n", encoding="utf-8")
        lnk_agy = proj / "ok1.txt"
        lnk_env = proj / "ok2.txt"
        self._symlink_ou_pular(agy / "cookies.db", lnk_agy)
        self._symlink_ou_pular(proj / ".env", lnk_env)
        self.assertEqual(self.rodar("--agy-dir", str(agy), "--file", str(lnk_agy), "--permitir", "teste"), 67)
        self.assertEqual(self.rodar("--agy-dir", str(agy), "--file", str(lnk_env)), 67)
        self.assertEqual(self.rodar("--agy-dir", str(agy), "--file", str(lnk_env), "--permitir", "teste"), 0)

    def test_symlink_arquivo_em_add_dir_para_agy_ou_home_bloqueia_duro(self):
        proj = self.casa / "proj"
        proj.mkdir()
        outro = self.casa / "outro"
        outro.mkdir()
        agy = self.tmp / "agy"
        agy.mkdir()
        (agy / "sessao.bin").write_bytes(b"\x00binario")
        (self.casa / ".pgpass").write_text("pg\n", encoding="utf-8")
        (outro / "ok.txt").write_text("oi\n", encoding="utf-8")
        # link para arquivo em subpasta de projeto sob HOME continua liberado
        self._symlink_ou_pular(outro / "ok.txt", proj / "bom.txt")
        self.assertEqual(self.rodar("--agy-dir", str(agy), "--dir", str(proj)), 0)
        # link para arquivo em AGY_DIR bloqueia duro (mesmo binário e com --permitir)
        self._symlink_ou_pular(agy / "sessao.bin", proj / "vaza_agy.bin")
        self.assertEqual(self.rodar("--agy-dir", str(agy), "--dir", str(proj)), 67)
        self.assertEqual(self.rodar("--agy-dir", str(agy), "--dir", str(proj), "--permitir", "teste"), 67)
        (proj / "vaza_agy.bin").unlink()
        # link para arquivo diretamente em HOME bloqueia duro
        self._symlink_ou_pular(self.casa / ".pgpass", proj / "vaza_home.txt")
        self.assertEqual(self.rodar("--agy-dir", str(agy), "--dir", str(proj), "--permitir", "teste"), 67)

    def test_symlink_arquivo_pasta_proibida_mock(self):
        """Valida a regra mesmo em sistemas onde os.symlink não está disponível."""
        proj = self.casa / "proj"
        proj.mkdir()
        f = proj / "vaza.bin"
        f.write_bytes(b"\x00abc")
        agy = self.tmp / "agy"
        agy.mkdir()
        orig_realpath = os.path.realpath
        f_real = os.path.normcase(orig_realpath(str(f)))
        alvo_agy = os.path.join(orig_realpath(str(agy)), "sessao.bin")

        def fake_realpath(p):
            rp = orig_realpath(p)
            if os.path.normcase(rp) == f_real:
                return alvo_agy
            return rp

        with mock.patch("os.path.realpath", side_effect=fake_realpath):
            r = preflight.varrer(str(proj), home=str(self.casa), agy_dir=str(agy))
        self.assertIsNotNone(r["duro"])
        self.assertIn("pasta do agy", r["duro"])

    def test_eh_link_com_symlink_acima_do_dir_sem_falso_positivo(self):
        real_proj = self.casa / "proj_real"
        real_proj.mkdir()
        (real_proj / "ok.txt").write_text("oi\n", encoding="utf-8")
        self.assertFalse(preflight._eh_link(str(real_proj / "ok.txt")))
        atalho = self.tmp / "atalho_proj"
        self._symlink_ou_pular(real_proj, atalho, target_is_directory=True)
        self.assertEqual(self.rodar("--dir", str(atalho)), 0)
        self.assertFalse(preflight._eh_link(str(atalho / "ok.txt")))

    def test_max_bytes_nao_aborta_bloqueio_duro_e_ignora_binarios(self):
        proj = self.casa / "proj_lim"
        (proj / "sub" / ".ssh").mkdir(parents=True)
        (proj / "sub" / ".ssh" / "config").write_text("Host x\n", encoding="utf-8")
        (proj / "grande.txt").write_text("a" * 300, encoding="utf-8")
        with mock.patch.object(preflight, "MAX_BYTES_CONTEUDO", 200):
            r = preflight.varrer(str(proj), home=str(self.casa))
            self.assertIsNotNone(r["duro"])
            self.assertEqual(self.rodar("--dir", str(proj), "--permitir", "teste"), 67)
        # binários não queimam a cota de MAX_BYTES_CONTEUDO
        proj2 = self.casa / "proj_bin"
        proj2.mkdir()
        for i in range(5):
            (proj2 / f"b{i}.bin").write_bytes(b"\x00" + b"x" * 100)
        (proj2 / "app.py").write_text("k = '" + "AKIA" + "Z" * 16 + "'\n", encoding="utf-8")
        with mock.patch.object(preflight, "MAX_BYTES_CONTEUDO", 200):
            r2 = preflight.varrer(str(proj2), home=str(self.casa))
        self.assertIsNone(r2["limite"])
        self.assertTrue(any(arq == "app.py" for arq, _ in r2["conteudo"]))
        # log separa "segredo em conteúdo de arquivo" de "arquivo sensível por nome"
        logf = self.tmp / "seg_cont.jsonl"
        self.assertEqual(self.rodar("--dir", str(proj2), "--permitir", "teste", "--log", str(logf)), 0)
        reg = json.loads(logf.read_text(encoding="utf-8").strip())
        self.assertIn("segredo em conteúdo de arquivo", reg["tipos"])
        self.assertNotIn("arquivo sensível por nome", reg["tipos"])

    def test_glob_allow_e_conferir_allow(self):
        self.assertTrue(preflight.glob_match("ok.md", "*.md"))
        self.assertTrue(preflight.glob_match("lições.md", "*.md"))
        self.assertFalse(preflight.glob_match("sub/ok.md", "*.md"))
        self.assertTrue(preflight.glob_match("src/a.py", "src/*.py"))
        self.assertFalse(preflight.glob_match("src/sub/a.py", "src/*.py"))
        self.assertTrue(preflight.glob_match("src/a.py", "src/**/*.py"))
        self.assertTrue(preflight.glob_match("src/sub/a.py", "src/**/*.py"))
        self.assertTrue(preflight.glob_match("docs/sub/a.md", "docs/**"))
        self.assertFalse(preflight.glob_match("docs2/a.md", "docs/**"))
        self.assertEqual(preflight.conferir_allow(["src/*.py", "*.md"], ["src/a.py", "lições.md", "src/sub/b.py"]), ["src/sub/b.py"])

    def test_eh_cota_contexto_e_so_stderr_ou_error(self):
        fe, fj = self.tmp / "e.err", self.tmp / "o.json"
        # positivos
        for msg in ("Error: RESOURCE_EXHAUSTED", "quota exceeded", "rate_limit hit", "HTTP 429",
                    "HTTP/1.1 429 Too Many Requests", "status: 429", "code=429", "429 Too Many Requests"):
            fe.write_text(msg, encoding="utf-8")
            fj.write_text("", encoding="utf-8")
            self.assertTrue(preflight.eh_cota(str(fe), str(fj)), msg)
        fe.write_text("", encoding="utf-8")
        fj.write_text(json.dumps({"status": "ERROR", "error": {"code": 429, "message": "limit"}}), encoding="utf-8")
        self.assertTrue(preflight.eh_cota(str(fe), str(fj)))
        # negativos: SUCCESS, resposta parcial citando quota/429, 429 sem contexto HTTP
        fe.write_text("HTTP 429", encoding="utf-8")
        fj.write_text(json.dumps({"status": "SUCCESS", "response": "ok"}), encoding="utf-8")
        self.assertFalse(preflight.eh_cota(str(fe), str(fj)))
        fe.write_text("", encoding="utf-8")
        fj.write_text(json.dumps({"status": "TIMEOUT", "response": "quota rate limit HTTP 429 Too Many",
                                  "duration_seconds": 429, "usage": {"total_tokens": 429}}), encoding="utf-8")
        self.assertFalse(preflight.eh_cota(str(fe), str(fj)))
        fe.write_text("error: failed on line 429", encoding="utf-8")
        fj.write_text(json.dumps({"status": "ERROR", "conversation_id": "abc-429-def"}), encoding="utf-8")
        self.assertFalse(preflight.eh_cota(str(fe), str(fj)))
