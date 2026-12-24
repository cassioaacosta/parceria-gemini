"""v1.18.0: aviso de binários no preflight, ferramenta negada com a mensagem do agy e rota do Gemini Notebook."""
import contextlib, io, json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
from base import RAIZ, SKILL

sys.path.insert(0, str(SKILL / "references"))
import preflight, registrar  # noqa: E402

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


if __name__ == "__main__":
    unittest.main()
