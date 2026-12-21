"""v1.15 (Q2): preflight.py só com stdlib; amostras montadas em tempo de execução (o repositório não guarda chaves)."""
import os, sys, tempfile, shutil
from pathlib import Path
from base import SKILL

sys.path.insert(0, str(SKILL / "references"))
import preflight  # noqa: E402
import unittest  # noqa: E402

POSITIVOS = ["AKIA" + "Z" * 16, "ghp_" + "a1B2" * 9, "github_pat_" + "x1" * 12, "sk-ant-" + "api03" * 5,
             "sk-" + "Ab1" * 12, "AIza" + "S" * 35, "xoxp-" + "1" * 12, "rk_live_" + "9" * 22,
             "eyJ" + "a" * 10 + ".eyJ" + "b" * 10 + "." + "c" * 10, "-----BEGIN OPENSSH PRIVATE" + " KEY-----",
             "export GITHUB_" + "ACCESS_TOKEN=abcdefgh1234", '"private_key_id": "' + "a" * 40 + '"']
NEGATIVOS = ["nunca mande .env nem tokens", "API_KEY=$VALOR", "SECRET=<seu valor>", "sk-curto", "a chave AKIA é da AWS",
             "this-is-a-very-long-kebab-case-identifier-name", "xAKIA" + "Z" * 16 + "Q", "password: use o gerenciador"]


# r1 agy: "=", "/", "?" e "@" antes da chave não podem esconder o segredo
PREFIXADOS = ["AWS_ACCESS_KEY_ID=" + "AKIA" + "Z" * 16, "GITHUB_TOKEN=" + "ghp_" + "a1B2" * 9,
              "https://maps.googleapis.com/maps/api/js?key=" + "AIza" + "S" * 35,
              "https://" + "ghp_" + "a1B2" * 9 + "@github.com/org/repo.git", "HF_TOKEN=hf_" + "a1" * 16,
              "SLACK_BOT_TOKEN=xoxb-" + "1" * 12, "STRIPE_KEY=sk_live_" + "9" * 22,
              "Cookie: token=eyJ" + "a" * 10 + ".eyJ" + "b" * 10 + "." + "c" * 10, "API_KEY=abc123def456ghi"]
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
        for c in (".ssh", ".aws", ".gnupg", ".gemini"):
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
