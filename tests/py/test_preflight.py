"""v1.15 (Q2): preflight.py só com stdlib; amostras montadas em tempo de execução (o repositório não guarda chaves)."""
import sys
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
