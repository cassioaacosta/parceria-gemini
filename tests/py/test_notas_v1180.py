"""Rodada de notas de 25/12/2026: segredos, binários e dados pessoais que passavam. Todos os valores são inventados."""
import sys, unittest
from base import CopiaSkill


class Notas(CopiaSkill):
    def setUp(self):
        super().setUp()
        sys.path.insert(0, str(self.ref))
        self.addCleanup(sys.path.remove, str(self.ref))
        sys.modules.pop("preflight", None)
        import preflight
        self.pf = preflight

    def test_segredos_que_passavam(self):
        forte, simples, aleat = "Xk93!mzQp77a", "Xk93mzQp77a", "Jk2LmQ9xT4vWz7Yc1Bd3Fg5Hn8Rs6Pt0Ua2Ve4Wi"
        for t in ("password: |\n  " + forte, "stringData:\n  DB_PASSWORD: |-\n    " + forte, "+  password: >\n+    " + forte, "senha: |  # nota\r\n\r\n  " + forte,
                  "deploy --password %s --host x" % simples, '["--password", "%s"]' % simples, "x --db-password '%s'" % forte, 'sshpass -p "%s" ssh a@b' % forte, "sshpass -p%s ssh a@b" % simples,
                  "AQ.Ab8RN6" + aleat, "hvs." + aleat, "glrt-" + aleat, "gldt-" + aleat, "ATATT3x" + aleat * 2, "dapi" + "0a1b2c3d" * 4,
                  "lin_api_" + aleat, "figd_" + aleat, "pplx-" + aleat * 2, "r8_" + aleat, "NRAK-" + "A1B2C3D4E" * 3):
            self.assertTrue(self.pf.achar(t), t)

    def test_textos_comuns_continuam_passando(self):
        for t in ("password: |\n  Digite a senha", "description: |\n  Xk93!mzQp77a", "password: |\n  ${DB_PASSWORD}", "| password: | string |\n",
                  "deploy --password $DB_PASSWORD", "deploy --password <sua-senha>", "cli --token TOKEN --api-key YOUR_API_KEY", "use --password ou --token para entrar",
                  "--secret /run/secrets/db1234567", "sshpass -p $SENHA ssh a@b", 'sshpass -p "${SSH_PASS}" ssh a@b', "AQ.prototype.render", "dapi-client", "hvs.arquivo"):
            self.assertFalse(self.pf.achar(t), t)

    def test_pedido_binario(self):
        for b in (b"SQLite format 3\0abc", b"RIFF\x10\0\0\0WEBPVP8 ", b"II*\0abc", b"\x1f\x8b\x08", b"\0\0\0\x18ftypheic\0\0", b"%PDF-1.4\nx\x9c", "olá mundo".encode("utf-16-le")):
            self.assertTrue(self.pf.pedido_binario(b), b)
        for b in (b"TAREFA: x\0y", "TAREFA: olá".encode("utf-16"), "ação".encode("latin-1"), b"%PDF-1.4: explique", b""):
            self.assertFalse(self.pf.pedido_binario(b), b)

    def sinais(self, t):
        return [n for n, rx in self.pf.PESSOAIS if rx.search(t)]

    def test_dados_pessoais(self):
        for t in ("Contato maria.silva@gmail.com", "whatsapp 11987654321", "tel 11 987654321", "+55 (11) 98765-4321", "(11)987654321", "Prontuário nº 123456", "prontuario 98765",
                  "RG 12.345.678-9", "Cartão SUS 700 0012 3456 7890", "CNS 700001234567890", "Nome: Maria", "nome: maria silva", "| Nome | Maria da Silva |", "| Nome | Maria |\n| Idade | 40 |",
                  "DN: 01/02/" + "1980", "Paciente: Fulana", "**Nome:** João"):
            self.assertTrue(self.sinais(t), t)
        for t in ("| Nome | Dose |\n|---|---|\n| Estudo A | 10 mg |", "nome: parceria-gemini", "dn: cn=admin", "git@github.com", "a@example.com", "logo@2x.png", "jquery@3.6.min.js",
                  "ts 1735084800000", "0.11987654321", "59.999999999", "id 5511987654321098", "doi 10.1016/11987654321", "Prontuário eletrônico 2024", "CNS 2020-2024", "x 123-45-6789"):
            self.assertEqual(self.sinais(t), [], t)

    def test_revisao_as_cegas(self):
        """Achados da revisão das próprias correções acima."""
        f = "Xk93" + "!mzQp77a"
        for t in ('cli --pass' 'word "Ab12,Cd34,Ef5!"', '["--pass' 'word", "P@ss,w0rd!2026"]', "cli --pass" "word Ab12,Cd34,Ef5!", 'cli --token "-%s"' % f,
                  " db_password: |\n-  changeme\n+  " + f, " db_password: |\n-  " + f + "\n+  changeme", " db_password: |\r\n-  a\r\n-  b\r\n+  " + f):
            self.assertTrue(self.pf.achar(t), t)
        for t in ("pg_dump --password --encoding=UTF8 mydb", 'parser.add_argument("--password", action=StoreV2Action, help="x")',
                  " db_password: |\n-  changeme\n+  ${DB_PASSWORD}"):
            self.assertFalse(self.pf.achar(t), t)
        for t in ("atendido (prontuário: 458912)", "(RG: 12.345.678-9)", "(CNS: 700 0123 4567 8901)", "Prontuário nº: 12345", "RG nº: 12.345.678-9", "Cartão SUS nº: 700 0123 4567 8901",
                  "RG 12.345.678", "RG 1.234.567", "RG 1234567", "RG 1098765432", "RG 12.345.678-90", "RG MG-12.345.678"):
            self.assertTrue(self.sinais(t), t)
        for t in ("| Nome | Tipo de Dado |\n| --- | --- |\n| id | int |", "| Nome | Valor Padrão |\n| --- | --- |", "> | Nome | Valor |\n> | --- | --- |", "| Nome | Valor |\n| -- | -- |", "rg 123456", "rg -n 12345678"):
            self.assertEqual(self.sinais(t), [], t)


if __name__ == "__main__":
    unittest.main()
