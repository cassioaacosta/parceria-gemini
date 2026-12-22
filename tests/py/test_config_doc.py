"""v1.16.2 (1.10): projetos.py, migrar_estado.py e sync.sh usam uma regra só para doc_id (sync.sh: tests/smoke/62-sync.sh)."""
import json, subprocess, sys, unittest
from pathlib import Path

from base import CopiaSkill

ID, OUTRO = "1AbC_dEf-123", "9ZyX_wVu-987"
URL = "https://docs.google.com/document/d/{}/edit\n"
SEM_ID = ['{}', '{"doc_id": ""}', '{"doc_id": null}', '{"doc_id": "SEU_DOC_ID"}', '{"doc_id": 1234567}', '{"doc_id": "curto"}',
          '{"doc_id": ["1AbC_dEf-123"]}', '{"doc_id": "tem espaço aqui"}']
INVALIDOS = [b"{quebrado", b"", b"[]", b'"texto"', b"123", b"null", '{"doc_id": "x"}'.encode("utf-16")]


class RegraDocId(CopiaSkill):
    def doc_id(self):
        code = "import sys;sys.path.insert(0,sys.argv[1]);import projetos;print(projetos.doc_id())"
        r = subprocess.run([sys.executable, "-c", code, str(self.ref)], env=self.env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip(), r.stderr

    def origem(self, skill_md):
        raiz = Path(self._tmp) / "antiga"
        (raiz / "references").mkdir(parents=True, exist_ok=True)
        (raiz / "SKILL.md").write_text(skill_md, encoding="utf-8")
        return raiz / "references"

    def migrar(self, origem, *extra):
        return self.py("migrar_estado.py", "--origem", origem, "--destino", self.st, "--backup", Path(self._tmp) / "bk", *extra)

    def test_config_valido_com_e_sem_bom(self):
        for enc in ("utf-8", "utf-8-sig"):
            with self.subTest(enc=enc):
                (self.st / "config.json").write_text(json.dumps({"doc_id": ID}), encoding=enc)
                self.assertEqual(self.doc_id()[0], ID)
                antes = (self.st / "config.json").read_bytes()
                r = self.migrar(self.origem(URL.format(OUTRO)))
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual((self.st / "config.json").read_bytes(), antes, "doc_id válido nunca é trocado")

    def test_doc_id_ausente_ou_invalido_e_preenchido_pelo_migrador(self):
        for bruto in SEM_ID:
            with self.subTest(bruto=bruto):
                (self.st / "config.json").write_text(bruto, encoding="utf-8")
                self.assertEqual(self.doc_id()[0], "")
                r = self.migrar(self.origem(URL.format(ID)))
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(self.doc_id()[0], ID)
                self.assertNotIn(ID, r.stdout + r.stderr)

    def test_config_invalido_da_erro_que_nomeia_o_arquivo(self):
        for bruto in INVALIDOS:
            for extra in ((), ("--seco",)):
                for skill_md in (URL.format(ID), "# sem Doc\n"):
                    with self.subTest(bruto=bruto, extra=extra, skill_md=skill_md):
                        (self.st / "config.json").write_bytes(bruto)
                        r = self.migrar(self.origem(skill_md), *extra)
                        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                        self.assertIn(str(self.st / "config.json"), r.stderr)
                        self.assertNotIn("nada a migrar", r.stdout)
                        self.assertNotIn("Traceback", r.stderr)
                        self.assertEqual((self.st / "config.json").read_bytes(), bruto)
                        self.assertFalse((Path(self._tmp) / "bk").exists(), "para antes de copiar qualquer coisa")
            valor, err = self.doc_id()
            self.assertEqual(valor, "")
            self.assertIn("config.json", err)

    def test_fila_nao_trata_config_invalido_como_modo_local(self):
        lic = "# Lições\n- 2026-12-01 | x | feita | [aplicada v1.0]\n"
        (self.st / "licoes.md").write_text(lic, encoding="utf-8")
        (self.st / "config.json").write_text("{quebrado", encoding="utf-8")
        for op in ("--fila", "--sincronizado", "--arquivar-local"):
            with self.subTest(op=op):
                r = self.py("autoaprimorar.py", op)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn(str(self.st / "config.json"), r.stderr)
                self.assertEqual((self.st / "licoes.md").read_text(encoding="utf-8"), lic)

    def test_todas_as_urls_do_doc_sao_consideradas(self):
        casos = {"placeholder antes": URL.format("SEU_DOC_ID") + URL.format(ID),
                 "placeholder na mesma linha": f"docs.google.com/document/d/SEU_DOC_ID e docs.google.com/document/d/{ID}",
                 "url com conta /u/0/": f"https://docs.google.com/document/u/0/d/{ID}/edit",
                 "repetida": URL.format(ID) * 2}
        for nome, txt in casos.items():
            with self.subTest(nome=nome):
                (self.st / "config.json").unlink(missing_ok=True)
                r = self.migrar(self.origem(txt))
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(self.doc_id()[0], ID)
                self.assertNotIn("Docs diferentes", r.stderr)

    def test_so_placeholder_nao_cria_config(self):
        r = self.migrar(self.origem(URL.format("SEU_DOC_ID")))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("nada a migrar", r.stdout)
        self.assertFalse((self.st / "config.json").exists())

    def test_dois_docs_diferentes_usa_o_primeiro_e_avisa(self):
        r = self.migrar(self.origem(URL.format(ID) + URL.format(OUTRO)))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.doc_id()[0], ID)
        self.assertIn("2 Docs diferentes", r.stderr)
        self.assertNotIn(ID, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
