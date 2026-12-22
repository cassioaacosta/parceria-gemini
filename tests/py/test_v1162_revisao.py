"""v1.16.2, revisão do agy: isenções do preflight mais estreitas que a regra, relato completo e correções menores.

Os nomes ficam separados dos valores para que varrer este repositório não dispare o próprio preflight.
"""
import json, subprocess, sys, unittest
from pathlib import Path
from base import CopiaSkill, SKILL
from test_v1162_seguranca import ComPastas, F, acha, git

sys.path.insert(0, str(SKILL / "references"))
import preflight  # noqa: E402

AWS = "AKIA" + "Z" * 16

# Comparação com a v1.16.1 em lista fixa. Tudo aqui era bloqueado por ela e tem de continuar bloqueado.
BLOQUEIA_COMO_ANTES = [(n, r) for n, r in (
    ("DB_PASSWORD", '="Admin@123!"'), ("password", ' = "Password123!"'), ("password", ' = "Password123"'), ("DB_PASSWORD", '="ProduçãoSecreta"'),
    ("SENHA_SECRET", '="CoraçãoForte"'), ("secret", ' = "App$Secret@42"'), ("DB_PASSWORD", "=correcthorse"), ("password", ': "correcthorse"'),
    ("SECRET", '="correcthorse battery staple"'), ("DB_PASSWORD", '="Admin-123"'), ("PASSWORD", '="min12345678"'), ("DB_PASSWORD", '="AdminAdmin"'),
    ("DB_PASSWORD", '="yourmothers"'), ("DB_PASSWORD", '="YourS3cret99!"'), ("DB_PASSWORD", '="Exemplo@2024"'), ("DB_PASSWORD", '="database"'),
    ("DB_PASSWORD", '="/SenhaForte"'), ("API_KEY", '="opcaosecreta"'), ("SECRET_VERSION", '="' + F + '"'), ("API_KEY_TYPE", "=" + F),
    ("DB_PASSWORD", " = correcthorse"), ("DB_PASSWORD", " = MinhaSenhaForte"), ("DB_PASSWORD", "=password"), ("DB_PASSWORD", '="abcdefgh${X}ijkl"'),
    ("DB_PASSWORD", '="correct-horse-battery"'), ("DB_PASSWORD", '="minha_senha_forte"'), ("DB_PASSWORD", '="aaaaaaaa"'), ("SECRET", '="11111111"'),
    ("DB_PASSWORD", "=Abcdefgh$1"), ("DB_PASSWORD", '="...correcthorse"'), ("DB_PASSWORD", "=[Forte]Senha"), ("password", ': "P@ssword"'), ("DB_PASSWORD", '="senhaforte" # produção'), ("DB_PASSWORD", '="semfechar'),
    ("DB_PASSWORD", '="My^S3nh4Forte9$"'), ("password", ' = "Tr0ub4^dor$"'), ("DB_PASSWORD", '="^Ab3cD4eF5$"'), ("DB_PASSWORD", '="P4ss%s99"'), ("password", ' = "S3nh4$(Forte"'),
    ("password", ' = "Ab3$WORD!"'), ("password", ' = "P4ss<word>!"'), ("DB_PASSWORD", '=".S3nh4Forte9."'), ("password", ' = "+S3nh4Forte9+"'), ("API_KEY", "=M[Drws09nqwe"),
)]
# Passava nas duas versões e devia bloquear.
BLOQUEIA_AGORA = [(n, r) for n, r in (
    ("secret_key", ' = "' + F + '"'), ("secretKey", ': "' + F + '"'), ('"jwt_secret_key', '": "' + F + '"'), ("db_password_prod", ' = "' + F + '"'),
    ("apiKeyProd", ": '" + F + "'"), ("db_password_2", ' = "umasenhaqualquer"'), ("api_key_prod", "=" + F),
    ('"DB_PASSWORD', '": "umasenhaqualquer"'), ('  "JWT_SECRET', '": "segredodeproducao",'), ('{"OPENAI_API_KEY', '": "minhachavedeprod"}'),
    ("db_password", ' = "Db_Admin@99"'), ("senha", ' = "Senha#123!"'), ("DB_PASSWORD", "=P4ss$" + "w0rd99"), ("password", ": Tr0ub&" + "4dor3x"),
    ("secretOrigem", ': "' + F + '"'), ("password", ': "correcthorse battery staple"'), ("DB_PASSWORD", "=${DB_PASSWORD:-" + F + "}"), ("password", ' = "ab\\"cdefghij"'),
)]
# A v1.16.1 bloqueava e agora passa, com o motivo. Um caso novo aqui precisa de justificativa.
LIBERA_COM_MOTIVO = [(n, r, m) for n, r, m in (
    ("password", ': "Password"', "tradução"), ("password", ': "Contraseña"', "tradução"), ("password", ': "パスワードを入力"', "tradução"),
    ("password", ' = "new-password"', "rótulo"), ("password", ": 'auth.fields.password'", "chave de tradução"), ("secret", ': "db-credentials"', "nome de recurso"),
    ("password", ': "required|min:8"', "regra de validação"), ("CONF_PASSWORD", ' = "password"', "constante com o nome do campo"),
    ("ACCESS_TOKEN_KEY", " = 'access_token'", "constante com o nome do campo"), ("api_key", ' = "test-api-key"', "rótulo de teste"),
    ("api_key", ' = "GEMINI_API_KEY"', "nome de variável"), ("password", ' = "POSTGRES_PASSWORD"', "nome de variável"),
    ("ERR_PASSWORD", ' = "Password must have eight characters"', "mensagem"), ("PASSWORD_ERROR", ' = "Obrigatório informar a senha"', "mensagem"),
    ("API_KEY", "=your-api-key-here", "exemplo"), ("SECRET", "=changeme123", "exemplo"), ("API_KEY", '="not-needed-for-a-check"', "exemplo"),
    ("PASSWORD_REGEX", ' = "^(?=.*[A-Z])(?=.*[0-9]).{8,}$"', "expressão regular"), ("SECRET_KEY_TTL", "=3600000000", "duração"),
    ("RESET_PASSWORD_URL", "=https://app.empresa.com.br/reset", "URL sem token"), ("password", ': "/run/secrets/db_password"', "caminho"),
    ("client_secret", ': "arn:aws:secretsmanager:sa-east-1:123456789012:secret:prod"', "referência a cofre"),
    ("DB_PASSWORD", " = password", "outra variável"), ("API_KEY", " = credentials", "outra variável"), ("DB_PASSWORD", " = default_password", "outra variável"),
    ("SECRET_KEY", ' = cfg["secret"]', "expressão"), ("DB_PASSWORD", " = os_config.db_password", "outra variável"),
)]


class ListaFixa(unittest.TestCase):
    def test_senhas_aleatorias(self):
        """As isenções (modelo, regex, caminho, sobra de aspas) não podem abrir passagem para senha comum: letras, dígitos e símbolos."""
        import random, string
        sorte, passou = random.Random(1162), []
        for _ in range(3000):
            meio = "".join(sorte.choice(string.ascii_letters + string.digits + "!@#$%^&*()-_=+[]{};:,.<>?/|~") for _ in range(sorte.randint(8, 18)))
            v = sorte.choice(string.ascii_letters) + meio + sorte.choice(string.digits) + sorte.choice(string.ascii_lowercase) + str(sorte.randint(10, 99))
            passou += [n + s + '"' + v + '"' for n, s in (("DB_PASSWORD", "="), ("password", " = "), ('"db_password"', ": ")) if not acha(n + s + '"' + v + '"')]
        self.assertEqual(passou, [])

    def test_bloqueia(self):
        for nome, resto in BLOQUEIA_COMO_ANTES + BLOQUEIA_AGORA:
            for p in ("", "+", "    "):
                with self.subTest(p + nome + resto):
                    self.assertTrue(acha("x\n" + p + nome + resto + "\ny"))

    def test_libera_com_motivo(self):
        for nome, resto, motivo in LIBERA_COM_MOTIVO:
            with self.subTest(nome + resto, motivo=motivo):
                self.assertEqual(acha("x\n" + nome + resto + "\ny"), [])

    def test_mais_codigo_comum(self):
        for s in ("url = base + \"&secret=\" + value + \"&b=1\"", "q = '?password=' + senha_atual + '&x'", "passwordInput: '#pwd-input',",
                  "secretary = \"Maria Aparecida\"", 'password_hash = "pbkdf2_sha256$x"', "apiKeyId: 'chave-principal'", "?pass=1&page=2&size=30",
                  "tokenSecretName: 'segredos-do-app'", 'password_label = "Digite aqui"', "API_KEY = \"$GEMINI_API_KEY\"", "SECRET='${SECRET}'",
                  "sql = \"password='\" + senha_atual + \"'\"", "PASSWORD_VARS = (DB_PASSWORD, DB_USUARIO)", '"SecretHeaderNotFound": "unauthorized_client",',
                  '"secret_date": "****/**/**"', "'secrets': 'secrets#module-secrets',", 'password="$DB_PASSWORD"', "password = '%(senha)s'", 'secret: "[REDACTED]"', '"password": "string",', '"api_key": "sk-..."'):
            with self.subTest(s):
                self.assertEqual(acha("x\n" + s + "\ny"), [])


class RelatoCompleto(ComPastas):
    """Achado 1: quem libera precisa ver todos os arquivos que serão enviados."""
    def test_todos_os_arquivos_do_diff(self):
        ped = self.tmp / "p2.md"
        blocos = [f"diff --git a/{n} b/{n}\n--- a/{n}\n+++ b/{n}\n@@ -0,0 +1 @@\n+{t}\n" for n, t in (
            ("a_teste.py", "password = '" + F + "'"), ("m.py", "k = '" + AWS + "'"), ("z_prod.py", "password = '" + F + "'\n+k = '" + AWS + "'"))]
        ped.write_text("chave " + AWS + "\n--- git diff --cached ---\n" + "".join(blocos), encoding="utf-8")
        self.assertEqual(self.rodar(pedido=ped), 67)
        for n in ("a_teste.py", "m.py", "z_prod.py"):
            self.assertIn(n, self.err)
        self.assertEqual(self.rodar("--permitir", "ok", "--log", self.log, pedido=ped), 0)
        reg = json.loads(self.log.read_text(encoding="utf-8"))["arquivos"]
        for lista in (reg, self.err.splitlines()):
            self.assertEqual([sum(n in x for x in lista) for n in ("texto", "a_teste.py", "m.py", "z_prod.py")], [1, 1, 1, 2], lista)

    def test_lista_longa_nao_e_cortada_na_liberacao(self):
        for i in range(30):
            (self.proj / f"c{i:02}.pem").write_text("x", encoding="utf-8")
        self.assertEqual(self.rodar("--dir", self.proj, "--permitir", "ok"), 0)
        self.assertEqual(sum(f"c{i:02}.pem" in self.err for i in range(30)), 30)

    def test_f_utf16_com_bom(self):
        """Achado 7."""
        f = self.proj / "s.ps1"
        for texto, rc in (("Write-Host 'olá'\r\n", 0), ("$env:DB_PASSWORD = '" + F + "'\r\n", 67)):
            f.write_bytes(texto.encode("utf-16"))
            self.assertEqual(self.rodar("--file", f), rc)


class Wrapper(CopiaSkill):
    def test_f_utf16_vai_legivel_no_pedido(self):
        """Achado 7."""
        tmp = Path(self._tmp)
        (tmp / "p.md").write_text("[CLAUDE→GEMINI] t\n", encoding="utf-8")
        (tmp / "s.ps1").write_bytes("Write-Host 'olá'\r\n".encode("utf-16"))
        r = self.py("wrapper_util.py", "montar", tmp / "p.md", tmp / "out", "--pwd", tmp, "-f", "s.ps1", tmp / "s.ps1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Write-Host 'olá'\n", (tmp / "out").read_text(encoding="utf-8"))

    def test_git_aninhado_existente(self):
        """Achado 9: hooks, config e commits de um repositório dentro do worktree; o índice, que um git status reescreve, não conta."""
        wt = Path(self._tmp) / "wt"
        sub = wt / "sub"
        git(Path(self._tmp), "init", "-q", "-b", "auto/x", str(wt))
        git(Path(self._tmp), "init", "-q", "-b", "main", str(sub))
        for d in (sub, wt):
            (d / "a.txt").write_text("a\n", encoding="utf-8")
            git(d, "add", "a.txt"); git(d, "commit", "-q", "-m", "a")
        foto = self.st / "1-1.foto"
        self.assertEqual(self.py("wrapper_util.py", "foto", wt, foto).returncode, 0)

        def conf():
            r = self.py("wrapper_util.py", "conferir", wt, foto, "--", "*.md")
            return r.returncode, r.stderr
        indice = sub / ".git" / "index"
        indice.write_bytes(indice.read_bytes() + b" ")
        self.assertEqual(conf()[0], 0)
        (sub / ".git" / "hooks").mkdir(exist_ok=True)
        gancho = sub / ".git" / "hooks" / "post-checkout"
        gancho.write_text("#!/bin/sh\n", encoding="utf-8")
        rc, err = conf()
        self.assertEqual(rc, 68); self.assertIn("sub/.git/hooks/post-checkout", err)
        gancho.unlink()
        cfg = sub / ".git" / "config"
        antes = cfg.read_bytes()
        cfg.write_bytes(antes + b"[core]\n\teditor = x\n")
        self.assertIn("sub/.git/config", conf()[1])
        cfg.write_bytes(antes)
        self.assertEqual(conf()[0], 0)


if __name__ == "__main__":
    unittest.main()
