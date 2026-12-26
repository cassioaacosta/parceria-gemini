"""v1.18.0: aviso de binários no preflight, ferramenta negada com a mensagem do agy e rota do Gemini Notebook."""
import contextlib, io, json, re, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
from base import RAIZ, SKILL

sys.path.insert(0, str(SKILL / "references"))
import autoaprimorar, preflight, registrar  # noqa: E402

SENHA = "S3nh4" + "Forte9"
PDF = b"%PDF-1.4\n\0\0(senha)\n"


class Binarios(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.base = Path(self._t.name)
        self.casa, self.proj = self.base / "casa", self.base / "proj"
        self.casa.mkdir(), self.proj.mkdir()
        self.pedido = self.base / "p.md"
        self.pedido.write_text("[CLAUDE→GEMINI] x\n", encoding="utf-8")
        (self.proj / "a.md").write_text("texto\n", encoding="utf-8")

    def rodar(self, *mais):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = preflight.main([str(self.pedido), "--home", str(self.casa), "--dir", str(self.proj), *mais])
        return rc, err.getvalue()

    def test_pdf_avisa_e_segue(self):
        (self.proj / "laudo.pdf").write_bytes(PDF)
        rc, err = self.rodar()
        self.assertEqual(rc, 0, err)
        self.assertIn("AVISO: 1 arquivo(s)", err)
        self.assertIn("laudo.pdf", err)

    def test_pdf_sem_byte_nulo_tambem_avisa(self):
        (self.proj / "a.pdf").write_bytes(b"%PDF-1.4\nx\x9c\xff\n")
        (self.proj / "sem_extensao").write_bytes(b"%PDF-1.4\nx\n")
        rc, err = self.rodar()
        self.assertEqual(rc, 0)
        self.assertIn("AVISO: 2 arquivo(s)", err)

    @mock.patch.object(preflight, "MAX_BYTES_CONTEUDO", 60000)  # um PDF falso de 20 MB leva 90 s para ser apagado no Windows
    @mock.patch.object(preflight, "MAX_BYTES_PDF", 20000)
    def test_pdf_grande_nao_gasta_a_cota_do_texto(self):
        (self.proj / "0.pdf").write_bytes(b"%PDF-1.7\n" + b"% xmp\n" * 1500 + b"\0" * (preflight.MAX_BYTES_CONTEUDO + 1))
        self.assertEqual(self.rodar()[0], 0)
        (self.proj / "z.env.txt").write_text("DB_PASSWORD=" + SENHA + "\n", encoding="utf-8")
        rc, err = self.rodar()
        self.assertEqual(rc, 67)
        self.assertIn("z.env.txt", err)
        self.assertNotIn("varredura incompleta", err)

    def test_pdf_com_texto_aberto_continua_varrido(self):
        (self.proj / "a.pdf").write_bytes(b"%PDF-1.4\nDB_PASSWORD=" + SENHA.encode() + b"\n")
        self.assertEqual(self.rodar()[0], 67)

    def test_pdf_no_f_da_64(self):
        for i, corpo in enumerate((b"%PDF-1.4\nx\x9c\n", b"a" * 9000 + b"\0" * 9)):
            f = self.proj / f"{i}.pdf"
            f.write_bytes(corpo)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(preflight.main(["--checar-arquivos", "--home", str(self.casa), "--file", str(f)]), 64)

    def test_texto_utf16_solto(self):
        self.pedido.write_bytes(("DB_PASSWORD=" + SENHA + "\n").encode("utf-16"))
        self.assertEqual(self.rodar()[0], 67)

    def test_so_texto_nao_avisa(self):
        self.assertEqual(self.rodar(), (0, ""))

    def test_documentos_primeiro_e_lista_cortada(self):
        for i in range(15):
            (self.proj / f"a{i:02}.bin").write_bytes(b"\0x")
        (self.proj / "z.pdf").write_bytes(PDF)
        rc, err = self.rodar()
        linhas = [l for l in err.splitlines() if "não verificado:" in l]
        self.assertEqual((rc, len(linhas)), (0, 10))
        self.assertIn("z.pdf", linhas[0])
        self.assertIn("e mais 6", err)

    def test_nome_com_segredo_nao_aparece(self):
        chave = "ghp_" + "aB3dE5fG7h" * 4
        (self.proj / f"{chave}.pdf").write_bytes(PDF)
        self.assertNotIn(chave, self.rodar()[1])


class Negada(unittest.TestCase):
    def test_mostra_a_linha_do_agy(self):
        self.assertIn("run_command", registrar.detalhe_negada("x\nno output produced: run_command needs permission\n"))
        self.assertEqual(registrar.detalhe_negada("nada\n"), "")
        j = json.dumps({"conversation_id": "c" * 36, "usage": {"x" * 200: 1}, "error": "no output produced: run_command requires permission"})
        for t in ("\n" + j, "info: permission policy=plan\nno output produced: run_command needs permission\n"):
            self.assertIn("run_command", registrar.detalhe_negada(t))


class Rota(unittest.TestCase):
    def test_skills_levam_ao_caderno(self):
        code = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        chat = (RAIZ / "claude-ai" / "SKILL.md").read_text(encoding="utf-8")
        for t in (code, chat):
            self.assertIn("NotebookLM", t.split("---")[1])
            self.assertIn("notebook.google.com", t)
        self.assertIn("references/notebook.md", code)


class Rodada3(unittest.TestCase):
    """Itens da rodada de notas de 24/12/2026."""

    def pega(self, s):
        return [t for t, _ in preflight.achar_todos(s)]

    def test_prefixos_de_chave(self):
        h = "0123456789abcdef"
        for s in ("gsk_" + "aB3dE5fG7h" * 5, "sk-or-v1-" + h * 4, "sk-" + h * 2, "xai-" + "aB3dE5fG7h" * 8,
                  "APP_USR-1234567890123456-122412-" + h * 2 + "-123456789", "sbp_" + h * 2 + h[:8],
                  "sb_secret_" + "aB3dE5fG7h" * 3, "ntn_" + "aB3dE5fG7h" * 5, "EAA" + "Bb3dE5fG7h" * 12,
                  "https://x.blob.core.windows.net/c?sv=2024&sig=" + "aB3dE5fG7h" * 4 + "abc%3D"):
            self.assertTrue(self.pega("valor " + s + " fim"), s[:12])

    def test_prefixos_sem_falso_positivo(self):
        for s in ("gsk_your_key_here", "sk-or-v1-...", "sk-learn-extension", "EAA" + "A" * 200, "?sig=ASSINATURA", "ntn_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
                  "postgres://u:%DB_PASS%@h/db", "postgres://u:%s@h/db", "postgres://u:%(senha)s@h/db", "postgres://u:%DB-PASS%@h/db", "postgres://u:%02d@h/db", "Server=x;Password=%DB_PASS%;Db=y", "?sig=" + "x" * 43 + "%3D"):
            self.assertEqual(self.pega(s), [], s)

    def test_senha_codificada_na_url(self):
        for s in ("%21" + SENHA, "%%21" + SENHA, "%a1Pass%_99"):
            self.assertTrue(self.pega("postgres://admin:" + s + "@db.interno.net:5432/x"), s)
        self.assertTrue(self.pega("EAAA" + "b3dE5fG7h9" * 12))

    def test_cofres_pelo_nome(self):
        for n in ("senhas.kdbx", "app.jks", "x.keystore", ".pgpass", "pgpass.conf", ".htpasswd", ".credentials.json", "id_ed25519_sk"):
            self.assertTrue(preflight.nome_sensivel(n), n)

    def solto(self, dados, *mais):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.md"
            p.write_bytes(dados)
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                return preflight.main([str(p), *mais]), err.getvalue()

    def test_binario_solto_nao_passa(self):
        for d in (PDF, b"%PDF-1.4\nx\n", b"PK\3\4\0\0\xff", b"a" * 9000 + b"\0" * 9):
            self.assertEqual(self.solto(d)[0], 64)

    def test_dados_pessoais(self):
        for s in ("CPF 529.982.247-25", "ligar (85) 98765-4321", "Paciente: Fulana de Tal", "- **Data de nascimento:** 01/02/1980"):
            rc, err = self.solto(s.encode(), "--dados-pessoais")
            self.assertEqual(rc, 67, s)
            self.assertNotIn("529.982", err)
        for s in ("CPF 111.111.111-11", "Os pacientes receberam 100 mg; n = 12345678901", "O paciente melhorou: 30%", "p. 1234-5678, 2024"):
            self.assertEqual(self.solto(s.encode(), "--dados-pessoais")[0], 0, s)
        self.assertEqual(self.solto(b"CPF 529.982.247-25")[0], 0)  # sem a opcao, o wrapper segue como antes

    def test_dado_pessoal_nao_esconde_segredo(self):
        rc, err = self.solto(("Contato: (11) 3061-7000\nDB_PASSWORD=" + SENHA + "\n").encode(), "--dados-pessoais")
        self.assertEqual(rc, 67)
        self.assertIn("telefone", err)
        self.assertIn("possível segredo", err)
        self.assertNotIn(SENHA, err)

    def test_ficha_na_primeira_linha_com_bom(self):
        self.assertEqual(self.solto(b"\xef\xbb\xbfPaciente: Fulana de Tal\n", "--dados-pessoais")[0], 67)

    def test_pasta_claude_do_perfil_do_windows(self):
        with tempfile.TemporaryDirectory() as d:
            casa, outra = Path(d) / "u", Path(d) / "outra"
            (casa / ".claude" / "skills").mkdir(parents=True), outra.mkdir()
            with mock.patch.dict("os.environ", {"USERPROFILE": str(casa)}):
                self.assertTrue(preflight.pasta_proibida(str(casa / ".claude"), str(outra), ""))
                self.assertIsNone(preflight.pasta_proibida(str(casa / ".claude" / "skills"), str(outra), ""))

    def test_meio_emoji(self):
        r = registrar.sem_meio_caractere({"response": "ok \ud83d fim", "l": ["\ud83d\ude00"], "n": 1})
        self.assertEqual(r["response"], "ok \ufffd fim")
        self.assertEqual(r["l"], ["\U0001f600"])
        r["response"].encode("utf-8")


class PropostaPendente(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        st = Path(self._t.name)
        (st / "propostas").mkdir()
        (st / "propostas" / "p.md").write_text("x", encoding="utf-8")
        q = mock.patch.object(autoaprimorar, "ST", st)
        q.start()
        self.addCleanup(q.stop)
        self.est = {"ultima": "", "pedido_em": "2026-12-24T10:00:00", "proposta": "p.md", "incluidas": ["- a"]}

    def test_so_conta_o_que_e_novo(self):
        usos = [{"quando": "2026-12-24T09:00:00"}] * 10
        self.assertEqual(autoaprimorar.so_novos(self.est, ["- a", "- b"], usos), (["- b"], []))
        self.assertEqual(len(autoaprimorar.so_novos(self.est, [], [{"quando": "2026-12-24T11:00:00"}] * 10)[1]), 10)

    def test_falha_igual_no_mesmo_dia_conta(self):
        self.assertEqual(autoaprimorar.so_novos(self.est, ["- a"] * 4, [])[0], ["- a"] * 3)

    def test_estado_com_tipo_errado_nao_quebra(self):
        self.assertEqual(autoaprimorar.so_novos(dict(self.est, pedido_em=123), ["- a"], [])[0], ["- a"])
        self.assertEqual(autoaprimorar.so_novos(dict(self.est, incluidas="x"), ["- a"], [{"quando": None}]), (["- a"], []))

    def test_proposta_fechada_ou_apagada_volta_a_contar(self):
        self.assertEqual(autoaprimorar.so_novos({"ultima": ""}, ["- a"], [1])[0], ["- a"])
        (autoaprimorar.ST / "propostas" / "p.md").unlink()
        self.assertEqual(autoaprimorar.so_novos(self.est, ["- a"], [])[0], ["- a"])


class TerceiraRodada(unittest.TestCase):
    HEX, FORTE = "9f86d081" + "884c7d659a2feaa0", "Tr0ub4" + "dor&3x"

    def test_nome_com_espaco(self):
        for s in ("API key: H", "Chave de API: H", "Chave da API do Google: H", "Secret access key: H", "**API key:** `H`", '"API key": "H"', "OpenAI key: H",
                  "Senha do banco: S", "Senha do banco (prod): S", "- senha da conta Google: S", "Password for the db = S", "Token de acesso: H",
                  "-API key: H", "-Senha do banco: S", "API key: -H", "API key: [docs](https://a.com):H", 'API key: "[docs](https://a.com) H"', '{"API key": "Tr0\\"ub4' + 'dor&3x"}'):
            with self.subTest(s):
                self.assertTrue(preflight.achar(re.sub(r"\bH\b", self.HEX, re.sub(r"\bS\b(?!e)", self.FORTE, s))))

    def test_nome_com_espaco_sem_segredo(self):
        for s in ("API key: <sua chave aqui>", "API key: your_api_key_here", "Chave de API: https://aistudio.google.com/apikey", "Senha do banco: peça ao João",
                  "API key: obrigatória", "API key: process.env.OPENAI_API_KEY2", "chave primária da tabela: id_usuario_2023", "token de acesso: expira em 30 dias",
                  "API key: ${API_KEY}", "Senha do banco: ********",
                  "API key: [RFC](https://datatracker.ietf.org/doc/html/rfc7519)", "API key: ----------------"):
            with self.subTest(s):
                self.assertFalse(preflight.achar(s))

    def test_nome_com_espaco_nao_custa_tempo_quadratico(self):
        t = time.perf_counter()
        for s in ("chave da api ", "senha do a ", "api key (", "api key          "):
            preflight.achar_em_blocos(s * 20000)
        self.assertLess(time.perf_counter() - t, 20)

    def test_ficha_com_bom_na_pasta(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "f.csv").write_bytes(b"\xef\xbb\xbfPaciente: Fulana de Tal\n")
            self.assertTrue(preflight.varrer(d)["pessoais"])

    def test_recusa_curta(self):
        h = "[GEMINI→CLAUDE] "
        for s, esperado in (("Não posso atender a esse pedido.", True), ("Desculpe, mas não posso fornecer essa informação.", True),
                            ("I'm sorry, but I can't fulfill this request.", True), ("I am not able to help with that.", True),
                            ("Não posso atender o seu pedido.", True), ("Não posso atender ao pedido.", True), ("I cannot help with the request.", True),
                            (h + "PROJETO: x | PROFUNDIDADE: rápida\nNão posso atender ao seu pedido.\nCONFIANÇA: alta", True),
                            (h + "Não posso atender a esse pedido sem ver o arquivo x.py; anexe com -f.", False),
                            (h + 'O bot responde "Não posso atender a esse pedido."', False), (h + "VEREDITO: APROVADO\nNão posso fornecer essa prova.", False),
                            (h + "Não posso confirmar esse número: a fonte não abriu.", False), (h + "STATUS: BLOQUEADO\nBLOQUEIO: não posso fazer isso", False),
                            (h + "I can't reproduce this bug.", False), (h + "Não posso atender a esse pedido.\n" + "texto útil " * 60, False)):
            with self.subTest(s[:70]):
                self.assertEqual(registrar.recusou(s), esperado)

    def test_aviso_pessoal_nao_diz_interrompa(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            casa, proj = base / "casa", base / "proj"
            casa.mkdir(), proj.mkdir()
            ped_cpf = base / "p_cpf.md"
            ped_cpf.write_text("[CLAUDE→GEMINI] x\nCPF: 529.982.247-25\n", encoding="utf-8")
            ped_ok = base / "p_ok.md"
            ped_ok.write_text("[CLAUDE→GEMINI] x\n", encoding="utf-8")
            (proj / "lista.csv").write_text("CPF: 529.982.247-25\n", encoding="utf-8")
            for args in ([str(ped_cpf), "--montado", "--home", str(casa)],
                         [str(ped_ok), "--montado", "--home", str(casa), "--dir", str(proj)]):
                err = io.StringIO()
                with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                    rc = preflight.main(args)
                txt = err.getvalue()
                self.assertEqual(rc, 0, txt)
                self.assertIn("o envio já segue", txt)
                self.assertIn("--seco", txt)
                self.assertNotIn("interrompa", txt.lower())


if __name__ == "__main__":
    unittest.main()
