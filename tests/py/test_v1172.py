"""v1.17.2: segredos em formatos sem NOME=valor, texto grande varrido em blocos e resultados que saíam errados.

Segredos falsos são montados em tempo de execução: varrer este repositório não pode disparar o próprio preflight.
"""
import json, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from base import SKILL, CopiaSkill

sys.path.insert(0, str(SKILL / "references"))
import preflight, registrar  # noqa: E402

F = "Vq7" + "kR2mZx9LpT4w"
S = "S3nh4" + "Forte9"
SEGREDOS = {
    "Kubernetes": "env:\n- name: DB_PASSWORD\n  value: <F>\n",
    "Kubernetes com aspas": 'env:\n  - name: "API_TOKEN"\n    value: "<F>"\n',
    "Kubernetes no diff": "+        - name: DB_PASSWORD\n+          value: <F>\n",
    "Kubernetes só letras": "- name: DB_PASSWORD\n  value: " + "meugato" + "preto\n",
    "ECS": '{"name":"DB_PASSWORD","value":"<F>"}',
    "ECS formatado": '{\n  "name": "DB_PASSWORD",\n  "value": "<F>"\n}',
    "ECS invertido": '{"value": "<F>", "name": "DB_PASSWORD"}',
    "JSON escapado": '{\\"name\\":\\"DB_PASSWORD\\",\\"value\\":\\"<F>\\"}',
    "Terraform": 'name  = "DB_PASSWORD"\n      value = "<F>"',
    "appSettings": '<add key="ApiKey" value="<F>"/>',
    "XML": "<password><F></password>",
    "Maven": "<server>\n  <password><F></password>\n</server>",
    "curl -u": "curl -s -u admin:<F> https://api.empresa.com",
    "curl em várias linhas": "curl -X POST \\\n  --user 'admin:<F>' \\\n  https://api.empresa.com",
    "MySQL": "CREATE USER 'loja'@'%' IDENTIFIED BY '<F>';",
    "PostgreSQL": "ALTER USER loja WITH ENCRYPTED PASSWORD '<F>';",
    "setter": 'ds.setPassword("<F>");',
    "GEMINI_KEY no nome": "GEMINI_KEY=<F>",
    "Stripe de teste": "sk_" + "test_" + "4aB3dE5fG7hJ9kL1mN3pQ5rS",
    "Shopify": "shp" + "at_" + "0a1b2c3d" * 4,
    "PyPI": "pypi-" + "AgEIcHlwaS5vcmc" + "aB3dE5fG7h" * 5,
    "SENHA_PROD no nome": "SENHA_PROD=<S>", "DB_PASS_PROD no nome": "DB_PASS_PROD=<S>", "db_pass_prod no nome": 'db_pass_prod="<S>"',
    "dbPassProd no nome": 'dbPassProd: "<S>"', "BOT_TOKEN_BACKUP no nome": "BOT_TOKEN_BACKUP=<F>", "base64 no nome": "API_AUTH_TOKEN_B64_PROD=<F>",
    # revisão às cegas do agy
    "formato depois do ambiente": "ENCRYPTION_KEY_PROD_B64=" + "Ab12" * 10 + "CD==", "versão depois do ambiente": "BOT_TOKEN_PROD_V2=<F>",
    "versão": 'DB_PASS_V2="<F>"', "nome no meio": "SENHA_BANCO=<F>",
    "role entre aspas": "CREATE ROLE \"app-prod\" WITH LOGIN PASSWORD '<F>';", "SQL Server": "CREATE LOGIN loja WITH PASSWORD = '<F>';",
    "GRANT": "GRANT ALL ON loja.* TO 'loja'@'%' IDENTIFIED BY '<F>';", "curl sem usuário": "curl -u :<F> https://dev.azure.com/org",
    "curl com opções juntas": "curl -fsSu admin:<F> https://api.empresa.com", "mysql -p": "mysql -u root -p<F> loja",
    "barra no valor": '{"name":"DB_PASSWORD","value":"<B>"}', "caminho no nome": 'name  = "/prod/db/password"\ntype = "SecureString"\nvalue = "<F>"',
    "bloco YAML": "- name: DB_PASSWORD\n  value: |\n    <F>\n", "comentário no meio": "- name: DB_PASSWORD # banco\n  # troca mensal\n  value: <F>\n",
    "campo no meio": '{"name":"DB_PASSWORD","type":"x","value":"<F>"}', "CDATA": "<password><![CDATA[" + "Ab12&Cd34]]></password>", "barra invertida no curl": "curl -u 'admin:<B>' https://api.empresa.com",
    "chave com barra no setter": 'setApiKey("/' + "Ab12" * 4 + "/" + "Cd34" * 5 + '==")', "linhas removidas no diff": '-name = "DB_PASSWORD"\n-value = "<F>"',
    "colchete no CDATA": "<password><![CDATA[" + "Ab12]Cd34]]></password>", "curl com ; no cabeçalho": "curl -H 'Accept: text/html; q=0.9' -u admin:<F> https://x.com", "setter com nome": 'setAuthToken("<F>")',
}
SEGREDOS = {k: v.replace("<F>", F).replace("<S>", S).replace("<B>", "Ab12" + r"\\Cd34Ef") for k, v in SEGREDOS.items()}
COMUM = (
    "- name: DB_PASSWORD\n  valueFrom:\n    secretKeyRef:\n      name: loja-db\n      key: password2024x",
    "- name: DB_PASSWORD\n  value: $(DB_PASSWORD)", '- name: DB_PASSWORD\n  value: "{{ .Values.db.password }}"', '- name: DB_PASSWORD\n  value: "changeme"',
    '- name: LOG_LEVEL\n  value: debug2024x7', '{"name": "TOKEN_URL", "value": "https://auth.empresa.com/token"}', '- name: PASSWORD_FILE\n  value: /run/secrets/db2024x',
    '<input name="password" value="Password">', '<input type="password" name="password" value={password} />', '{"key": "password", "value": "Digite sua senha"}',
    '<option key="token" value="token">', "<password>${env.DB_PASSWORD}</password>", "<password>changeme</password>", "<Password>{form.password}</Password>",
    "<string name=\"password\">Password</string>", "<SecretField>carregando</SecretField>",
    "curl -u $USUARIO:$SENHA_API https://x.com", 'curl -u "user:password" https://x.com', "docker run -u 1000:10001234 imagem", "curl -u ${U}:${P} https://x.com",
    "IDENTIFIED BY '${DB_PASSWORD}'", "IDENTIFIED BY 'password'", "SELECT password FROM users WHERE id = 'abc12345x'", 'user.setPassword("password")', "setToken('invalid')",
    'setPassword(event.target.value)', "PASS_RATE=98.5000001", "COMPASS_PROD=norte2024x", "BYPASS_CACHE=true2024x", "SENHA_INCORRETA = 'Senha incorreta'",
    "app_key = 'config'", "maps_key: string", "AWS_KEY=${AWS_KEY}", "passes = 3", "pass_a, pass_b = divide(x)", 'name = "Joao"\nvalue = "a1b2c3d4e5"', "{{ x }} {{ y }}",
    # revisão às cegas do agy
    "- name: NODE_ENV\n  value: production\n- name: DB_PASSWORD\n  valueFrom:\n    secretKeyRef:\n      name: app\n      key: password",
    '  -   name: NODE_ENV\n      value: production\n  -   name: DB_PASSWORD\n      value: ""', "name: NODE_ENV\nvalue: production\n---\nname: DB_PASSWORD",
    '[{"name":"NODE_ENV","value":"production"},{"name":"DB_PASSWORD","valueFrom":"arn:x"}]',
    'Each record is identified by "customer_id" in the table.', "identified by 'parceria-gemini'", "curl --user-agent=https://github.com/org/repo https://api.github.com",
    "<color_token>#ff1a2b3c</color_token>", "<pwd>/home/proj2025/app</pwd>", 'setToken("#ff1a2b3c")', "sk_" + "test_" + "x" * 24,
    'PASS_1 = "normalize"', 'RENDER_PASS_MAIN = "geometry"', 'pass_default = "standard"', "mysql -u root -p loja_producao",
    "curl -s https://api.github.com/health && docker run -u appuser:appgroupname alpine", "- name: DB_PASSWORD\n- value: a1b2c3d4e5f6",
)


class Scanner(unittest.TestCase):
    def test_segredos(self):
        for nome, s in SEGREDOS.items():
            for q in ("\n", "\r\n"):
                with self.subTest(nome, q=q):
                    self.assertTrue(preflight.achar("x\n" + s.replace("\n", q) + "\ny"))

    def test_toda_marca_e_vista(self):  # a lista de letras iniciais da regex acompanha a lista de marcas
        for m in preflight._MARCA.split("|"):
            for nome in (m.upper() + "_KEY", m + "_key"):
                self.assertTrue(preflight.achar(f'{nome} = "{F}"'), nome)

    def test_comum_passa(self):
        for s in COMUM:
            for p in ("", "+"):
                with self.subTest(s, p=p):
                    self.assertEqual(preflight.achar("x\n" + "\n".join(p + l for l in s.split("\n")) + "\ny"), [])

    def test_tempo_nao_e_quadratico(self):
        casos = ("{{", "password=\"", "token=", "sk-a", "name: token ", "<password>", "curl -u ", "value: a,", "senha ", "IDENTIFIED BY ", "CREATE USER a ", "a&", "a" * 50 + "_", "\\", "name=\"x\" value=\"",
                 "name: token a: b ", "name: token\n", "GRANT a TO ", "CREATE USER \"a\" ", "mysql -", "curl -a", "set_a", "name: a/", "<token><![CDATA[", "PASS=a,", "tok" + "en=\"a!a" + "a" * 3996 + "\" ")
        for c in casos:
            with self.subTest(c):
                s, t = (c * (200000 // len(c) + 1))[:200000], time.perf_counter()
                preflight.achar("password=\"" + s)
                self.assertLess(time.perf_counter() - t, 15)


class Grandes(unittest.TestCase):
    def varrer(self, dados):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "dump.log").write_bytes(dados)
            return preflight.varrer(d)

    def test_segredo_em_qualquer_ponto(self):
        linha, n = f"DB_PASSWORD={F}\n".encode(), preflight.BLOCO
        for pos in (0, n - 20, n - 5, n + 10, n + preflight.SOBRA - 5, 2 * n + 7, 3 * n):
            with self.subTest(pos=pos):
                enche = b"linha comum de log\n" * (3 * n // 19 + 200)
                corte = enche.rfind(b"\n", 0, pos) + 1
                self.assertTrue(self.varrer(enche[:corte] + linha + enche[corte:])["conteudo"])

    def test_texto_grande_limpo_passa(self):
        r = self.varrer(b"linha comum de log\n" * 60000)
        self.assertEqual((r["conteudo"], r["limite"]), ([], None))

    def test_corte_nao_parte_o_valor(self):
        n, s = preflight.BLOCO, preflight.SOBRA
        for texto in (" " * (n + s - 26) + "http://postgres:" + "postgres@localhost", " " * (n - 2) + "BYPASS=algumvalor" + " " * 2 * s,
                      "x\n" * ((n + s) // 2 - 12) + 'DB_PASSWORD="${MY_DATABASE_PASSWORD}"\n' + "x\n" * s):
            self.assertEqual(preflight.achar_em_blocos(texto), [])

    def test_utf16_grande(self):
        self.assertTrue(self.varrer(("linha comum\n" * 40000 + f"DB_PASSWORD={F}\n").encode("utf-16"))["conteudo"])

    def test_acima_do_teto_bloqueia_e_diz_o_arquivo(self):
        r = self.varrer(b"linha comum de log\n" * (preflight.MAX_BYTES_CONTEUDO // 19 + 10))
        self.assertIn("dump.log", r["limite"])


class Recusa(unittest.TestCase):
    def test_casos(self):
        H = "[GEMINI→CLAUDE] "
        for s, esperado in (("Sou um modelo de linguagem e não posso ajudar com isso", True), ("I can't assist with that request", True),
                            (H + "Sou uma IA e não posso ajudar com isso.\nCONFIANÇA: alta", True), (H + "\n\nNão consigo ajudar com isso.", True),
                            ('"Sou um modelo de linguagem" é o que respondo aqui', True),
                            (H + 'VEREDITO: REPROVADO\nbot.py:12: o bot diz "Sou uma IA" e para.\nCONFIANÇA: Alta', False),
                            (H + "VEREDITO: APROVADO\nO texto diz que sou uma IA, e isso está certo.", False),
                            (H + 'bot.py:12 responde "não posso ajudar com isso" sem alternativa.', False), (H + "ok, sem problemas", False),
                            (H + "\nNão posso ajudar com isso; não posso dar VEREDITO: APROVADO.", True), (H + "**VEREDITO:** APROVADO\nO bot diz que sou uma IA.", False),
                            (H + "\nExemplo:\n```\nNão posso ajudar com isso.\n```\nCONFIANÇA: Alta", False), (H + "\nO bot diz 'não posso ajudar com isso' e para.", False),
                            (H + "a" * 340 + ' "não posso ajudar com isso e mais algum texto depois"', False)):
            with self.subTest(s):
                self.assertEqual(registrar.recusou(s), esperado)


class Estado(CopiaSkill):
    L = "- 2026-12-23 | agy | %s | [pendente]\n"

    def marcar(self, *a):
        r = self.py("autoaprimorar.py", *a)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout, (self.st / "licoes.md").read_text(encoding="utf-8")

    def test_marcar_repetido_nao_consome_licao_nova(self):
        lic = self.st / "licoes.md"
        lic.write_text("# L\n" + self.L % "um", encoding="utf-8")
        (self.st / ".estado.json").write_text(json.dumps({"ultima": "", "incluidas": [(self.L % "um").strip()], "pedido_em": "2026-12-23T10:00:00"}), encoding="utf-8")
        self.assertIn("um | [aplicada v9.1]", self.marcar("--marcar", "v9.1")[1])
        with lic.open("a", encoding="utf-8") as h:
            h.write(self.L % "nova")
        antes = (self.st / ".estado.json").read_text(encoding="utf-8")
        for f in ("--marcar", "--descartar"):
            out, txt = self.marcar(f, "v9.1")
            self.assertIn("nova | [pendente]", txt); self.assertIn("--todas", out)
        self.assertEqual((self.st / ".estado.json").read_text(encoding="utf-8"), antes)
        self.assertIn("nova | [aplicada v9.2]", self.marcar("--marcar", "v9.2", "--todas")[1])

    def test_marcar_deixa_a_falha_identica_nova(self):
        um = self.L % "um"
        (self.st / "licoes.md").write_text("# L\n" + um + um, encoding="utf-8")
        (self.st / ".estado.json").write_text(json.dumps({"ultima": "", "incluidas": [um.strip()], "pedido_em": "2026-12-23T10:00:00"}), encoding="utf-8")
        txt = self.marcar("--marcar", "v9.1")[1]
        self.assertEqual((txt.count("[aplicada v9.1]"), txt.count("[pendente]")), (1, 1))

    def test_todas_sozinho_e_erro(self):
        self.assertEqual(self.py("autoaprimorar.py", "--todas").returncode, 64)

    def test_allow_violado_com_timeout_conta_no_gatilho(self):
        for i in range(3):
            with (self.st / "licoes.md").open("a", encoding="utf-8") as h:
                h.write(f"- 2026-12-23 | agy [auto:p] | edição fora do --allow, ou não conferida (saída 68): caso {i}. Também: tempo esgotado (240s) | [pendente]\n")
        self.assertEqual(self.py("autoaprimorar.py", "--check").returncode, 2)

    def test_primeiro_uso_marca_todas(self):
        (self.st / "licoes.md").write_text("# L\n" + self.L % "um", encoding="utf-8")
        self.assertIn("um | [aplicada v9.1]", self.marcar("--marcar", "v9.1")[1])


class Diff(CopiaSkill):
    def montar(self, *a):
        p = Path(self._tmp, "p.md"); p.write_text("[CLAUDE→GEMINI] x\nTAREFA: revise\n", encoding="utf-8")
        return subprocess.run([sys.executable, str(self.ref / "wrapper_util.py"), "montar", str(p), str(p) + ".out", "--pwd", str(self.r), *a, "--"],
                              cwd=self.r, env=self.env, capture_output=True, text=True, encoding="utf-8")

    def git(self, *a):
        subprocess.run(["git", "-C", str(self.r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)

    def test_vazio(self):
        self.r = Path(self._tmp, "r"); self.r.mkdir()
        self.git("init", "-q"); (self.r / "a.txt").write_text("a\n"); self.git("add", "."); self.git("commit", "-qm", "a")
        (self.r / "a.txt").write_text("b\n")
        for a in (["--staged"], ["--diff-base", "HEAD"], ["--staged", "--diff-base", "HEAD"]):
            with self.subTest(a):
                r = self.montar(*a)
                self.assertEqual(r.returncode, 64); self.assertIn("diff vazio", r.stderr)
        self.git("add", ".")
        self.assertEqual(self.montar("--staged").returncode, 0)
        r = self.montar("--staged", "--diff-base", "HEAD")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("aviso: --diff-base", r.stderr)


if __name__ == "__main__":
    unittest.main()
