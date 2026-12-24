"""v1.16.2: vazamentos e falsos positivos do preflight, diff com nomes, auditoria do --allow e sinal de cota.

Amostras montadas em execução: o repositório não guarda nada com cara de chave.
"""
import contextlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
from base import CopiaSkill, SKILL

sys.path.insert(0, str(SKILL / "references"))
import preflight  # noqa: E402

F = "S3nh4" + "Forte9"          # valor com cara de senha
S = "Tr0ub4dor" + "&3x"         # com símbolo


def acha(s):
    return [n for n, rx in preflight.PADROES if rx.search(s)]


class Formatos(unittest.TestCase):
    """1.7: o que escapava."""
    def test_tokens_por_formato(self):
        for s in ("glpat-" + "aB3dE5fG7hJ9kL1mN3pQ", "npm_" + "a1B2c3" * 6, "GOCSPX-" + "aB3-dE5_fG7hJ9kL1mN3pQ5rS7tU",
                  "ya29." + "a0AfB_byC1d2E3f4G5h6I7j8"):
            for t in (s, "TOKEN=" + s, '"' + s + '"', "+  x: " + s):
                with self.subTest(t[:14]):
                    self.assertTrue(acha(t))

    def test_atribuicoes_que_escapavam(self):
        for s in ("password: " + F, "db_password: " + F, "db_password=" + F, "  password: " + F + "  # produção",
                  "DB_PASS=" + F, "PASS=" + F, "export SMTP_PASS='" + F + "'", "$env:DB_PASSWORD = \"" + F + '"',
                  "$env:API_KEY='" + F + "'", "aws_secret_access_key = " + "wJalrXU7tnFEMIK7MDENGbPxRfiCY9zzKEY1", "senha: " + F,
                  "password: " + S, 'dbPassword: "' + F + '"', "apiKey: '" + F + "',", 'password := "' + F + '"',
                  "'password' => '" + F + "',", 'password: str = "' + F + '"', "      - DB_PASSWORD=" + F,
                  "Server=db;User Id=sa;Password=" + F + ";", "mysql --password=" + F, "**Senha:** " + F, "- senha: `" + F + "`",
                  "redis://:" + F + "@cache.interno:6379", '{\\"password\\": \\"' + F + '\\"}', "DB_PASSWORD: " + F,
                  'password = b"' + F + '"'):
            with self.subTest(s.replace(F, "…").replace(S, "…")):
                self.assertTrue(acha("a: 1\n" + s + "\nb: 2"))

    def test_o_que_ja_era_pego_continua(self):
        for nome, resto in (("DB_PASSWORD", "=correcthorse"), ("API_KEY", "=abcdefgh"), ("password", ': "correcthorse"'), ("SECRET", "='abcdefghij'"),
                            ("SECRET_KEY", "=12345678"), ("JWT_SECRET", ' = "abcdefghijkl"'), ("PASSWORD", "=hunter2hunter2"),
                            ("POSTGRES_PASSWORD", '="umasenhaqualquer"')):
            s = nome + resto
            with self.subTest(s):
                self.assertTrue(acha(s))

    def test_linhas_de_diff(self):
        for p in "+-":
            for s in ("DB_PASSWORD=correcthorse", "export API_KEY=abcdefghij", "  - DB_PASSWORD=" + F, "password: " + F):
                with self.subTest(p + s[:12]):
                    self.assertTrue(acha("@@ -0,0 +1 @@\n" + p + s + "\n"))

    def test_bom_utf8_nao_esconde_a_primeira_linha(self):
        self.assertTrue(preflight.achar("\ufeffDB_PASSWORD=correcthorse\n"))


PYTHON = '''
from pydantic import SecretStr
db_pass = default_pass
DB_PASSWORD = default_password
def login(user: str, password: SensitiveString, api_key: Optional[str] = None): ...
password = getpass.getpass("Password: ")
password = hash_sha256(raw)
password = user1_password
password: bytes32
conn = connect(user=user, password=password, secret=sha256_hash)
access_token = resp.json()["access_token"]
CONF_PASSWORD = "password"
CONF_CLIENT_SECRET = "client_secret"
ACCESS_TOKEN_KEY = 'access_token'
ERR_PASSWORD = "Password must have eight characters"
password = f"{prefix}{suffix}"
api_key = "test-api-key"
BYPASS=verdadeiro
COMPASS_HEADING = noroeste_verdadeiro
PASSTHROUGH=habilitado
if password == confirm_password: pass
client_secret = settings.oauth2.client_secret
API_KEY = cfg.api_key_v2
PASSWORD_REGEX = "^(?=.*[A-Z])(?=.*[0-9]).{8,}$"
SECRET_KEY_TTL=3600000000
env = {"ANTHROPIC_API_KEY": "not-needed-for-a-check"} if check else os.environ
run(env, ANTHROPIC_AUTH_TOKEN="gateway-bearer")
CHALLENGE_PASSWORD: "challengePassword",
'''
TYPESCRIPT = '''
interface Login { password: string; secret: Uint8Array; apiKey?: ApiKeyV2 }
type Props = { accessToken: string | null; password: SensitiveString };
const password = this.passwordInput!.value;
const { password: userPassword } = form;
const apiKey = import.meta.env.VITE_API_KEY;
const API_KEY = import.meta.env.VITE_API_KEY;
const schema = z.object({ password: z.string().min(8), secret: base64url });
const labels = { password: 'Password', newPassword: 'New password', passwordConfirmation: 'passwordConfirmation' };
const f = { password: 'auth.fields.password', apiKey: 'apiKeyField' };
const sel = { password: '#password-input', secret: "[name=secret]" };
fetch(url, { headers: { Authorization: `Bearer ${accessToken}` } });
const secret = `${prefix}-abc`;
export const RESET_PASSWORD_URL = "https://app.empresa.com.br/reset-password";
export const RESET_PASSWORD_ROUTE = "/auth/reset-password";
password = await bcrypt.hash(password, 10);
<input name="password" type="password" autoComplete="new-password" />
'''
YAML = '''
password: obrigatorio
password: ${DB_PASSWORD}
password: "{{ vault_db_password }}"
password: !vault |
password: *senha_padrao
secret: db-credentials
secret: "db-credentials"
secretName: app-secrets-2024
api_key: <sua-chave>
password: minimo-8-caracteres
password: /run/secrets/db_password
password: vault:secret/data/db#password
client_secret: "arn:aws:secretsmanager:sa-east-1:123456789012:secret:prod"
password: string
RESET_PASSWORD_URL: https://app.empresa.com.br/reset
DB_PASS: ${DB_PASS}
'''
MARKDOWN = '''
Yesterday: {"password":"Password"} e {"password": "Contraseña", "secret": "Passwort"} são traduções.
{"password":"Wachtwoord"} {"password": "パスワードを入力"} {"password":"Kennwort"}
- password: obrigatória, com 8 caracteres ou mais
- `password`: use o gerenciador de senhas
| password | obrigatório |
**Senha:** peça ao administrador
API_KEY=your-api-key-here
SECRET=changeme123
export API_KEY="<sua chave>"
password: ********
RESET_PASSWORD_URL=https://app.empresa.com.br/conta/redefinir
O glpat-xxxxxxxxxxxxxxxxxxxx e o npm_config_registry_url_padrao_da_empresa são só texto; GOCSPX- e ya29. também.
DATABASE_URL=postgres://postgres:postgres@localhost:5432/app
DATABASE_URL=mysql://root:root@127.0.0.1/app
Rode `pass=1` e veja `PASS: 12 testes`.
'''


class CodigoComum(unittest.TestCase):
    """1.8: linhas de Python, TypeScript, YAML e Markdown que não podem disparar (também como linhas de diff)."""
    def test_linha_a_linha(self):
        for bloco in (PYTHON, TYPESCRIPT, YAML, MARKDOWN):
            for linha in bloco.strip().splitlines():
                for t in (linha, "+" + linha, "-" + linha, "    " + linha):
                    with self.subTest(t):
                        self.assertEqual(acha("x\n" + t + "\ny"), [])

    def test_blocos_inteiros(self):
        for bloco in (PYTHON, TYPESCRIPT, YAML, MARKDOWN):
            self.assertEqual(acha(bloco), [])

    def test_localhost_so_pares_padrao_em_host_exato(self):
        P = "postgres://postgres:" + "postgres@"
        for ok in ("postgres://postgres:postgres@localhost:5432/x", "mysql://root:root@127.0.0.1:3306/x", "amqp://guest:guest@localhost"):
            with self.subTest(ok):
                self.assertEqual(acha(ok), [])
        for ruim in (P + "localhost.empresa.com/x", P + "db.interno/x",
                     "postgres://prod:" + F + "@localhost:15432/x", P + "127.0.0.10/x",
                     "postgres://postgres:" + F + "@localhost/x", P + "localhost-prod/x"):
            with self.subTest(ruim.replace(F, "…")):
                self.assertTrue(acha(ruim))
        # um par isento não esconde uma credencial real no mesmo texto
        self.assertTrue(acha("a postgres://postgres:postgres@localhost/x\nb postgres://app:" + F + "@db/x"))

    def test_testes_do_repositorio_nao_disparam(self):
        """Quem revisa este repositório com --add-dir não pode precisar de --permitir-segredo."""
        raiz = Path(__file__).resolve().parents[2]
        for f in sorted([*(raiz / "tests").rglob("*.*"), *(raiz / "tools").rglob("*.*")]):
            if f.suffix in (".py", ".sh"):
                with self.subTest(f.name):
                    self.assertEqual(acha(f.read_text(encoding="utf-8")), [])

    def test_url_de_reset_com_token_dispara(self):
        self.assertTrue(acha("RESET_PASSWORD_URL=https://app.x.com/reset?token=" + "a1B2c3D4e5F6"))


class ComPastas(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pg-1162-"))
        self.pedido = self.tmp / "p.md"
        self.pedido.write_text("revise", encoding="utf-8")
        self.casa = self.tmp / "casa"
        self.proj = self.casa / "proj"
        self.proj.mkdir(parents=True)
        self.log = self.tmp / "seg.jsonl"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def rodar(self, *extra, pedido=None):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = preflight.main([str(pedido or self.pedido), "--home", str(self.casa), *map(str, extra)])
        self.err = err.getvalue()
        return rc

    def link_dir(self, alvo, link):
        try:
            os.symlink(alvo, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            if os.name != "nt" or subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(alvo)], capture_output=True).returncode:
                self.skipTest("sem suporte a symlink/junção")

    def tirar_link(self, link):
        (os.rmdir if os.name == "nt" else os.unlink)(link)


class LimiteDeEntradas(ComPastas):
    """1.3: passar do limite não pode esconder pasta proibida."""
    def encher(self):
        for i in range(4):
            (self.proj / f"d{i}").mkdir()
            for j in range(3):
                (self.proj / f"d{i}" / f"a{j}.txt").write_text("x", encoding="utf-8")

    def test_pasta_proibida_depois_do_limite(self):
        self.encher()
        with mock.patch.object(preflight, "MAX_ENTRADAS", 2):
            self.assertEqual(self.rodar("--dir", self.proj, "--permitir", "grande"), 0)
            for onde in ("d0", "d1", "d2", "d3"):  # qualquer ordem de varredura
                (self.proj / onde / ".ssh").mkdir()
                self.assertEqual(self.rodar("--dir", self.proj, "--permitir", "grande"), 67, onde)
                self.assertIn(".ssh", self.err)
                (self.proj / onde / ".ssh").rmdir()

    def test_link_para_pasta_proibida_depois_do_limite(self):
        self.encher()
        (self.casa / ".ssh").mkdir()
        for onde in ("d0", "d3"):
            self.link_dir(self.casa / ".ssh", self.proj / onde / "atalho")
            with mock.patch.object(preflight, "MAX_ENTRADAS", 2):
                self.assertEqual(self.rodar("--dir", self.proj, "--permitir", "grande"), 67, onde)
            self.tirar_link(self.proj / onde / "atalho")

    def test_link_de_arquivo_depois_do_limite(self):
        self.encher()
        (self.casa / ".pgpass").write_text("x", encoding="utf-8")
        for onde in ("d0", "d3"):
            link = self.proj / onde / "zz.txt"
            try:
                os.symlink(self.casa / ".pgpass", link)
            except (OSError, NotImplementedError):
                self.skipTest("sem symlink de arquivo")
            with mock.patch.object(preflight, "MAX_ENTRADAS", 2):
                self.assertEqual(self.rodar("--dir", self.proj, "--permitir", "grande"), 67, onde)
            link.unlink()

    def test_link_de_arquivo_depois_do_limite_mock(self):
        """A mesma regra onde os.symlink exige privilégio: o alvo real vem de um realpath simulado."""
        self.encher()
        alvo = os.path.join(os.path.realpath(self.casa), ".pgpass")
        real, barato = os.path.realpath, preflight._pode_ser_link
        for i in range(4):  # um "link" por pasta: qualquer que seja a ordem, 3 ficam depois do limite
            (self.proj / f"d{i}" / "zz.txt").write_text("x", encoding="utf-8")
        with mock.patch.object(preflight, "MAX_ENTRADAS", 0), \
                mock.patch.object(preflight, "_pode_ser_link", lambda e: e.name == "zz.txt" or barato(e)), \
                mock.patch("os.path.realpath", lambda p, **k: alvo if str(p).endswith("zz.txt") else real(p, **k)):
            self.assertEqual(self.rodar("--dir", self.proj, "--permitir", "grande"), 67)
        self.assertIn("link", self.err)

    def test_nome_sensivel_depois_do_limite_entra_no_registro(self):
        self.encher()
        for i in range(4):
            (self.proj / f"d{i}" / "z.pem").write_text("x", encoding="utf-8")
        with mock.patch.object(preflight, "MAX_ENTRADAS", 2):
            self.assertEqual(self.rodar("--dir", self.proj, "--permitir", "grande", "--log", self.log), 0)
        self.assertEqual(sum("z.pem" in a for a in json.loads(self.log.read_text(encoding="utf-8"))["arquivos"]), 4)


class PastasDeFerramenta(ComPastas):
    """1.8: .gemini/.docker só são bloqueio duro como filhos diretos de HOME."""
    def test_de_projeto_e_liberavel_e_continua_varrida(self):
        for c in (".gemini", ".docker"):
            d = self.proj / c
            d.mkdir()
            (d / "settings.json").write_text("{}", encoding="utf-8")
            for alvo in (("--dir", self.proj), ("--dir", d), ("--file", d / "settings.json")):
                self.assertEqual(self.rodar(*alvo), 67, alvo)
                self.assertEqual(self.rodar(*alvo, "--permitir", "config do projeto"), 0, alvo)
            (d / "chave.txt").write_text("k " + "AKIA" + "Z" * 16, encoding="utf-8")
            self.assertEqual(self.rodar("--dir", self.proj, "--permitir", "x", "--log", self.log), 0)
            self.assertIn("segredo em conteúdo de arquivo", json.loads(self.log.read_text(encoding="utf-8").splitlines()[-1])["tipos"])
            shutil.rmtree(d)

    def test_de_home_segue_duro_inclusive_por_link(self):
        for c in (".gemini", ".docker"):
            d = self.casa / c
            (d / "sub").mkdir(parents=True)
            (d / "sub" / "x.json").write_text("{}", encoding="utf-8")
            for alvo in (("--dir", d), ("--dir", d / "sub"), ("--file", d / "sub" / "x.json")):
                self.assertEqual(self.rodar(*alvo, "--permitir", "x"), 67, alvo)
            self.link_dir(d, self.proj / ("atalho" + c))
            self.assertEqual(self.rodar("--dir", self.proj, "--permitir", "x"), 67, c)
            self.tirar_link(self.proj / ("atalho" + c))

    def test_alvo_real_de_home_gemini_que_e_link(self):
        real = self.proj / "conf-gemini"
        real.mkdir()
        self.link_dir(real, self.casa / ".gemini")
        self.assertEqual(self.rodar("--dir", self.proj, "--permitir", "x"), 67)


class Conteudo(ComPastas):
    def test_utf16_com_bom(self):
        for enc, bom in (("utf-16-le", b"\xff\xfe"), ("utf-16-be", b"\xfe\xff")):
            (self.proj / "s.ps1").write_bytes(bom + ("$env:DB_PASSWORD = '" + F + "'\r\n").encode(enc))
            self.assertEqual(self.rodar("--dir", self.proj), 67, enc)
            self.assertNotIn(F, self.err)

    def test_git_config(self):
        (self.proj / ".git").mkdir()
        cfg = self.proj / ".git" / "config"
        cfg.write_text('[remote "origin"]\n\turl = https://github.com/org/repo.git\n', encoding="utf-8")
        self.assertEqual(self.rodar("--dir", self.proj), 0)
        cfg.write_text('[remote "origin"]\n\turl = https://joao:' + F + "@git.empresa.com/org/repo.git\n", encoding="utf-8")
        self.assertEqual(self.rodar("--dir", self.proj), 67)
        self.assertIn("config", self.err)

    def test_texto_grande_e_varrido(self):  # até a v1.17.1 só avisava
        (self.proj / "a.log").write_text("x" * (preflight.BLOCO + 1), encoding="utf-8")
        (self.proj / "img.bin").write_bytes(b"\0" * (preflight.BLOCO + 1))
        self.assertEqual(self.rodar("--dir", self.proj), 0)
        self.assertNotIn("a.log", self.err)  # img.bin sai no aviso de binários (v1.18.0)
        with (self.proj / "a.log").open("a", encoding="utf-8") as h:
            h.write("\nDB_PASSWORD=" + F + "\n")
        self.assertEqual(self.rodar("--dir", self.proj), 67)
        self.assertIn("a.log", self.err)

    def test_liberacao_lista_arquivos_sem_valores(self):
        (self.proj / ".env").write_text("X=1\n", encoding="utf-8")
        (self.proj / "app.py").write_text('password = "' + F + '"\n', encoding="utf-8")
        ped = self.tmp / "p2.md"
        ped.write_text("x\n--- git diff --cached ---\ndiff --git a/src/z.py b/src/z.py\n+k = '" + "AKIA" + "Z" * 16 + "'\n", encoding="utf-8")
        self.assertEqual(self.rodar("--dir", self.proj, "--permitir", "ok", "--log", self.log, pedido=ped), 0)
        reg = json.loads(self.log.read_text(encoding="utf-8"))
        for saida in (self.err, " ".join(reg.get("arquivos", []))):
            for nome in (".env", "app.py", "src/z.py"):
                self.assertIn(nome, saida)
            self.assertNotIn(F, saida)
            self.assertNotIn("AKIA" + "Z" * 16, saida)

    def test_nomes_do_diff(self):
        def nomes(*ns):
            p = self.tmp / "nomes"
            p.write_bytes(b"\0".join(x.encode() for x in (str(self.proj), *ns)) + b"\0")
            return p
        self.assertEqual(self.rodar("--nomes-diff", nomes("src/a.py", "apagado/b.py", ".env.example")), 0)
        for n in (".env", "conf/.env.local", "certs/x.pem", ".docker/config.json"):  # nenhum existe no disco
            self.assertEqual(self.rodar("--nomes-diff", nomes("a.py", n)), 67, n)
            self.assertEqual(self.rodar("--nomes-diff", nomes("a.py", n), "--permitir", "ok", "--log", self.log), 0, n)
            self.assertTrue(any(n in a for a in json.loads(self.log.read_text(encoding="utf-8").splitlines()[-1])["arquivos"]))
        self.assertEqual(self.rodar("--nomes-diff", nomes("bk/.ssh/config"), "--permitir", "ok"), 67)
        self.assertEqual(self.rodar("--nomes-diff", self.tmp / "nao-existe"), 64)


class Cota(unittest.TestCase):
    """1.9: só com sinal claro de esgotamento e nunca depois de tempo esgotado."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pg-cota-"))
        self.e, self.j = self.tmp / "e", self.tmp / "j"
        self.j.write_text("", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def cota(self, msg, cod="1"):
        self.e.write_text(msg, encoding="utf-8")
        rc = preflight.main(["--eh-cota", str(self.e), str(self.j), cod])
        self.assertIn(rc, (0, 1))
        return rc == 0

    def test_mencoes_nao_contam(self):
        for m in ("using quota project my-proj", "rate limit info: 58 of 60 remaining", "quota: 80% remaining", "loaded quota config",
                  "quota exceeded: false", "rate_limit=100", "quota_project_id is not set", "not rate limited"):
            with self.subTest(m):
                self.assertFalse(self.cota(m))

    def test_esgotamento_conta(self):
        for m in ("RESOURCE_EXHAUSTED", "You exceeded your current quota, please check", "You have exhausted your daily quota on this model",
                  "Quota exceeded for quota metric 'x'", "insufficient_quota", "rateLimitExceeded", "rate limit reached", "quota has been exhausted",
                  "HTTP 429", "429 Too Many Requests"):
            with self.subTest(m):
                self.assertTrue(self.cota(m))

    def test_nunca_depois_de_timeout(self):
        for cod in ("124", "137"):
            self.assertFalse(self.cota("RESOURCE_EXHAUSTED: quota exceeded", cod), cod)
        self.j.write_text('{"status":"TIMEOUT","response":""}', encoding="utf-8")
        self.assertFalse(self.cota("quota exceeded"))


def git(d, *a):
    r = subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise AssertionError(f"git {a}: {r.stderr}")


class DiffComNomes(CopiaSkill):
    """1.1: montar grava os nomes do diff a partir da raiz do repositório."""
    def montar(self, repo, *extra):
        ped, out = Path(self._tmp) / "ped.md", Path(self._tmp) / "out.prompt"
        ped.write_text("[CLAUDE→GEMINI] t\n", encoding="utf-8")
        r = subprocess.run([sys.executable, str(self.ref / "wrapper_util.py"), "montar", str(ped), str(out), "--pwd", str(repo), *extra],
                           capture_output=True, text=True, encoding="utf-8", env=self.env, cwd=repo)
        self.assertEqual(r.returncode, 0, r.stderr)
        return out.read_text(encoding="utf-8"), Path(str(out) + ".nomes").read_bytes().decode().split("\0")

    def test_rename_subpasta_apagado_e_config_do_usuario(self):
        repo = Path(self._tmp) / "repo"
        (repo / "sub").mkdir(parents=True)
        git(Path(self._tmp), "init", "-q", "-b", "main", str(repo))
        (repo / "sub" / "b.txt").write_text("b\n", encoding="utf-8")
        (repo / ".env").write_text("A=1\nB=2\n", encoding="utf-8")
        (repo / "velho.pem").write_text("x\n", encoding="utf-8")
        git(repo, "add", "-A"); git(repo, "commit", "-q", "-m", "a")
        git(repo, "mv", ".env", "config.txt"); git(repo, "rm", "-q", "velho.pem")
        (repo / "ação.txt").write_text("oi\n", encoding="utf-8"); git(repo, "add", "-A")
        # configurações que mudariam o formato do diff e esconderiam linhas ou nomes
        git(repo, "config", "diff.relative", "true"); git(repo, "config", "color.ui", "always"); git(repo, "config", "diff.renames", "copies")
        texto, nomes = self.montar(repo / "sub", "--staged")
        self.assertTrue({".env", "config.txt", "velho.pem", "ação.txt"} <= set(nomes), nomes)
        self.assertIn("+oi", texto)
        self.assertNotIn("\x1b[", texto)
        git(repo, "commit", "-q", "-m", "b")
        _, nomes = self.montar(repo / "sub", "--diff-base", "HEAD~1")
        self.assertTrue({".env", "config.txt", "velho.pem", "ação.txt"} <= set(nomes), nomes)


class FotoDoWorktree(CopiaSkill):
    """1.5: foto antes/depois do worktree."""
    def setUp(self):
        super().setUp()
        self.wt = Path(self._tmp) / "wt"
        git(Path(self._tmp), "init", "-q", "-b", "auto/x", str(self.wt))
        (self.wt / ".gitignore").write_text("*.log\ncache/\n", encoding="utf-8")
        (self.wt / "a.py").write_text("aaaa\n", encoding="utf-8")
        (self.wt / "x.log").write_text("um\n", encoding="utf-8")
        git(self.wt, "add", "-A"); git(self.wt, "commit", "-q", "-m", "a")
        self.foto = self.st / "1-1.foto"
        r = self.py("wrapper_util.py", "foto", self.wt, self.foto)
        self.assertEqual(r.returncode, 0, r.stderr)

    def conf(self, *globs):
        r = self.py("wrapper_util.py", "conferir", self.wt, self.foto, "--", *(globs or ("*.md",)))
        return r.returncode, r.stderr

    def test_sem_mudanca_e_permitido(self):
        self.assertEqual(self.conf()[0], 0)
        (self.wt / "ok.md").write_text("x", encoding="utf-8")
        self.assertEqual(self.conf()[0], 0)

    def test_detecta(self):
        a = self.wt / "a.py"
        st = a.stat()
        a.write_text("bbbb\n", encoding="utf-8"); os.utime(a, ns=(st.st_atime_ns, st.st_mtime_ns))  # mesmo tamanho e data
        rc, err = self.conf()
        self.assertEqual(rc, 68); self.assertIn("a.py", err)
        a.write_text("aaaa\n", encoding="utf-8")  # mesmo conteúdo com outra data não é alteração
        self.assertEqual(self.conf()[0], 0)
        (self.wt / "x.log").write_text("dois\n", encoding="utf-8")
        self.assertIn("x.log", self.conf()[1])
        self.assertEqual(self.conf("*.log")[0], 0)
        a.unlink()
        self.assertIn("a.py", self.conf("*.log")[1])

    def test_head_branch_e_git_quebrado(self):
        git(self.wt, "commit", "-q", "--allow-empty", "-m", "b")
        rc, err = self.conf("**")
        self.assertEqual(rc, 68); self.assertIn("HEAD", err)
        git(self.wt, "reset", "-q", "--soft", "HEAD~1")
        self.assertEqual(self.conf("**")[0], 0)
        git(self.wt, "checkout", "-q", "-b", "auto/y")
        rc, err = self.conf("**")
        self.assertEqual(rc, 68); self.assertIn("branch", err)
        git(self.wt, "checkout", "-q", "auto/x")
        (self.wt / ".git" / "HEAD").write_text("lixo", encoding="utf-8")
        self.assertEqual(self.conf("**")[0], 68)

    def test_foto_ausente_ou_corrompida_falha_fechado(self):
        self.foto.write_text("{", encoding="utf-8")
        self.assertEqual(self.conf("**")[0], 68)
        self.foto.unlink()
        self.assertEqual(self.conf("**")[0], 68)

    def test_repo_aninhado_novo_aparece(self):
        (self.wt / "sub" / ".git").mkdir(parents=True)
        (self.wt / "sub" / ".git" / "hook").write_text("x", encoding="utf-8")
        self.assertIn("sub/.git", self.conf()[1])


if __name__ == "__main__":
    unittest.main()
