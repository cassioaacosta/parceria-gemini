"""v1.17.1: famílias de token e chave, --cego que isola de verdade e commit do agy que não passa calado.

Segredos falsos são montados em tempo de execução: varrer este repositório não pode disparar o próprio preflight.
"""
import base64, json, os, random, string, subprocess, sys, tempfile, unittest
from unittest import mock
from base import SKILL, CopiaSkill

sys.path.insert(0, str(SKILL / "references"))
import preflight, wrapper_util  # noqa: E402

F = "a1B2c3D4" + "e5F6g7H8i9J0"
HEX = "9f86d081884c7d65" * 2


def acha(s):
    return bool(preflight.achar(s))


NOMES = ("TOKEN", "BOT_TOKEN", "TELEGRAM_BOT_TOKEN", "REFRESH_TOKEN", "AWS_SESSION_TOKEN", "CLIENT_TOKEN", "WEBHOOK_TOKEN", "ENCRYPTION_KEY", "SIGNING_KEY",
         "PRIVATE_KEY", "MASTER_KEY", "SERVICE_ROLE_KEY", "ACCOUNT_KEY", "DB_PWD", "PWD", "SSH_PASSPHRASE", "refresh_token", "refreshToken", "sessionToken",
         "token", "encryptionKey", "signing_key", "private_key", "passphrase", "db_pwd", "REFRESH_TOKEN_PROD")
FORMATOS = {
    "SendGrid": "SG." + "aB3dE5fG7hJ9kL1mN3pQ5r" + "." + "sT7uV9wX1yZ3aB5cD7eF9gH1iJ3kL5mN7oP9qR1sT3u",
    "DigitalOcean": "dop_v1_" + HEX * 2,
    "Stripe webhook": "whsec_" + "aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY",
    "Azure": "DefaultEndpointsProtocol=https;AccountName=loja;AccountKey=" + "aB3dE5fG7h" * 8 + "abcdef==",
    "Slack webhook": "https://hooks.slack.com/services/" + "T01ABCDEF/B02GHIJKL/" + "aB3dE5fG7hJ9kL1mN3pQ5rS7",
    "Discord webhook": "https://discord.com/api/webhooks/" + "123456789012345678/" + "aB3dE5fG7h" * 6,
    "Telegram": "123456789:" + "AAE3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY3z",
    "Basic": "Authorization: Basic " + "YWRtaW46UzNuaDRGb3J0ZTk=",
    "Basic curto": "Authorization: Basic " + base64.b64encode(b"u:" + b"s3cr3t").decode(),
    "Telegram na URL": "https://api.telegram.org/bot" + "1" * 9 + ":AA" + "aB3" * 11 + "/sendMessage",
    "Slack trigger": "https://hooks.slack.com/triggers/T" + "01ABCDE" + "/1234567890123/" + "a1b2" * 8,
    "Azure em JSON": "AccountKey=" + "aB3d" * 5 + "\\/" + "eF6g" * 16 + "==",
    "símbolo no fim": "Server=db;User Id=sa;Pwd=" + "Strong" + "Pass9!;",
    "símbolo no fim, aspas": 'DB_PWD="' + "Strong" + 'Pass9!"',
    "cerquilha": 'DB_PWD="' + "MySecret" + '#Pass1!"',
    "barra no início": 'DB_PWD="/' + "Tr0ub4" + 'dor3x"',
    "sufixo B64": "PRIVATE_KEY_B64=" + "a1B2" * 8,
    "sufixo BASE64": "PRIVATE_KEY_BASE64=" + "a1B2" * 8,
    "sufixo V1": "SIGNING_KEY_V1=" + "a1B2" * 8,
    "sufixo HEX": "ENCRYPTION_KEY_HEX=" + "a1b2" * 8,
    "sufixo VALUE": "REFRESH_TOKEN_VALUE=" + "a1B2" * 8,
    "SQL Server": "Server=db.interno;Database=loja;User Id=app;Pwd=" + "Tr0ub4dor3x" + ";",
}
COMUM = ('secret = AWS_KMS_KEY_ID_FOR_APP_v1_DEFAULT', 'password: AuthUserPassHashKeyDataTypeDto', 'PWD=/Users/Bob/Dev01/MyApp/Web/Api/Src/New', '# Uses Authorization: Basic authentication', 'Authorization: Basic base64encoded', 'password: OAuth2PasswordCredentialsProvider',
         'encryption_key = "DefaultAes256GcmEncryptionKeyAlias"', 'PWD=/home/user/ProjetoPrincipal2026/src', "PWD=.\\proj2024x", "PRIVATE_KEY=..\\certs\\app2024.pem",
         "PWD=\\\\server01\\share\\proj2024", '"pad_token": "<unused01>"', 'color_token = "#1a2b3c80"',
         "https://hooks.slack.com/services/T" + "0" * 8 + "/B" + "0" * 8 + "/" + "X" * 24, "SG." + "x" * 22 + "." + "x" * 43,
         'token = get_token(user)', 'const token = req.headers.authorization', 'token: str', 'token = tokens[i]', '"token": "Token"', 'max_token = 4096', 'next_token = lexer.next()',
         'PWD=/home/user1/proj2024x', 'cd "$PWD"', 'PWD=$(pwd)', 'PRIVATE_KEY=/etc/ssl/Empresa/chaves2024/servidor_principal_app1', 'SIGNING_KEY=/home/user1/Projetos/loja2024x/chaves/assinatura', 'OLDPWD=/var/www/site2024v1', 'csrf_token = csrf.generate()', 'token = "abc"', 'token_type: "bearer"', 'token = secrets.token_hex(32)',
         'primary_key = "id_cliente"', 'foreign_key = "cliente_id2024x"', 'cache_key = "user:1234:profile"', 'sort_key = "created_at_2024x"', 'public_key = load("chave.pub")', 'PRIVATE_KEY_PATH=/etc/ssl/app1.pem',
         'private_key = rsa.generate_private_key(65537, 2048)', 'ENCRYPTION_KEY=${ENCRYPTION_KEY}', 'REFRESH_TOKEN=your-refresh-token-here', 'token = os.environ["BOT_TOKEN"]',
         'TOKEN_URL=https://auth.empresa.com/oauth2/token', 'refresh_token_expires_in: 86400000', 'token: ${{ secrets.GITHUB_TOKEN }}', 'Authorization: Basic <base64>', 'Authorization: Basic $CREDENCIAIS', 'self.token = token1 or token2',
         'https://hooks.slack.com/services/T000/B000/XXXX', 'token = "<seu token aqui>"', 'pwd = os.getcwd()', 'the token expires after 30 days', 'PAD_TOKEN = "[PAD]"', 'eos_token: "<|endoftext|>"')


class Scanner(unittest.TestCase):
    def test_nomes(self):
        for n in NOMES:
            for v in (F, HEX):
                for linha in (f'{n}={v}', f'{n} = "{v}"', f'"{n}": "{v}"', f"+{n}='{v}'"):
                    if n[0].islower() and linha.startswith(f"{n}="):
                        continue
                    with self.subTest(linha[:40]):
                        self.assertTrue(acha("x\n" + linha + "\ny"))

    def test_formatos(self):
        for nome, v in FORMATOS.items():
            with self.subTest(nome):
                self.assertTrue(acha("url: " + v if v.startswith("http") else v))

    def test_codigo_comum_passa(self):
        for linha in COMUM:
            for p in ("", "+", "    "):
                with self.subTest(p + linha):
                    self.assertFalse(acha("x\n" + p + linha + "\ny"))

    def test_tokens_aleatorios(self):
        sorte, passou = random.Random(1171), []
        for _ in range(1500):
            v = "".join(sorte.choice(string.ascii_letters + string.digits) for _ in range(sorte.randint(20, 48))) + "7x91"
            passou += [s for s in (f"REFRESH_TOKEN={v}", f'"sessionToken": "{v}"', f'ENCRYPTION_KEY="{v}"') if not acha(s)]
        self.assertEqual(passou, [])

    def test_chaves_base64(self):
        """Sem dígitos forçados no fim, e também começando com "/", que parece caminho."""
        sorte, passou = random.Random(32), []
        for inicio in ("", "/"):
            for _ in range(400):
                v = inicio + base64.b64encode(bytes(sorte.randrange(256) for _ in range(32))).decode()[len(inicio):]
                passou += [s for s in (f"ENCRYPTION_KEY={v}", f'"sessionToken": "{v}"', f"signing_key: {v}") if not acha("x\n" + s + "\ny")]
        self.assertEqual(passou, [])


class Commit(unittest.TestCase):
    """O aviso de commit não pode depender de conseguir ler todos os arquivos do worktree."""
    def git(self, *a):
        subprocess.run(["git", "-C", self.d, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)

    def roda(self, falha_na_foto):
        with tempfile.TemporaryDirectory() as t:
            self.d, arq = os.path.join(t, "r"), os.path.join(t, "est", "f.json")
            os.mkdir(self.d); os.mkdir(os.path.dirname(arq))
            self.git("init", "-q"); self.git("commit", "-q", "--allow-empty", "-m", "a")
            ruim, bom, avisos = mock.Mock(side_effect=PermissionError("x")), wrapper_util._varrer_wt, []
            with mock.patch.object(wrapper_util, "err", avisos.append):
                with mock.patch.object(wrapper_util, "_varrer_wt", ruim if falha_na_foto else bom):
                    self.assertEqual(wrapper_util.foto(self.d, arq, True), 0)
                self.git("commit", "-q", "--allow-empty", "-m", "b")
                with mock.patch.object(wrapper_util, "_varrer_wt", ruim):
                    self.assertEqual(wrapper_util.conferir(self.d, arq, []), 0)
            return "\n".join(avisos)

    def test_varredura_falha(self):
        for na_foto in (True, False):
            with self.subTest(na_foto=na_foto):
                self.assertIn("HEAD mudou", self.roda(na_foto))


class ProjetoCego(CopiaSkill):
    def test_segunda_rodada_nao_vira_a_conversa(self):
        cod = ("import projetos as p\nr=lambda c,cego=False,s=None:p.registrar_uso('p1',False,s,{'conversation_id':c,'quando':'x'},cego)\n"
               "r('conv-antiga'); r('conv-cega',True,'s1'); r('conv-cega',False,'s1'); r('conv-antiga')\n")
        r = subprocess.run([sys.executable, "-c", cod], cwd=self.ref, env=self.env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads((self.st / "projetos" / "p1.json").read_text(encoding="utf-8"))
        self.assertEqual((d["conversation_id"], d["threads"], d["trocas"], d["usos"], d["sessoes_claude"]), ("conv-antiga", 1, 2, 4, []))


if __name__ == "__main__":
    unittest.main()
