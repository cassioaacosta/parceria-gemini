"""v1.15 (Q1/Q6): estado separado do código, config.json e migrador. Só pastas temporárias; nunca o ~/.claude real."""
import json
from pathlib import Path

from base import CopiaSkill


class TestEstado(CopiaSkill):
    def test_estado_vai_para_agy_state_dir(self):
        r = self.py("projetos.py", "feedback", "alfa", "texto")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.st / "projetos" / "alfa.md").exists())
        self.assertIn("texto", (self.st / "licoes.md").read_text(encoding="utf-8"))
        self.assertFalse((self.ref / "projetos").exists())

    def test_config_doc_id(self):
        code = "import sys;sys.path.insert(0,sys.argv[1]);import projetos;print(repr(projetos.doc_id()))"
        import subprocess, sys
        run = lambda: subprocess.run([sys.executable, "-c", code, str(self.ref)], env=self.env, capture_output=True, text=True).stdout.strip()
        self.assertEqual(run(), "''")
        (self.st / "config.json").write_text('{"doc_id": "SEU_DOC_ID"}', encoding="utf-8")
        self.assertEqual(run(), "''")
        (self.st / "config.json").write_text("{quebrado", encoding="utf-8")
        self.assertEqual(run(), "''")
        (self.st / "config.json").write_text('{"doc_id": "1AbC_dEf-123"}', encoding="utf-8")
        self.assertEqual(run(), "'1AbC_dEf-123'")


class TestMigrador(CopiaSkill):
    def montar_antigo(self):
        antigo = Path(self._tmp) / "home" / ".claude" / "skills" / "parceria-gemini"
        (antigo / "references" / "projetos").mkdir(parents=True)
        (antigo / "SKILL.md").write_text("Doc https://docs.google.com/document/d/1AbC_dEf-123/edit\n", encoding="utf-8")
        (antigo / "references" / "uso.jsonl").write_text('{"a":1}\n', encoding="utf-8")
        (antigo / "references" / "licoes.md").write_text("# L\n- 2026-12-01 | x | antiga | [pendente]\n", encoding="utf-8")
        (antigo / "references" / "projetos" / "p.json").write_text("{}", encoding="utf-8")
        return antigo / "references"

    def migrar(self, origem, *extra):
        return self.py("migrar_estado.py", "--origem", origem, "--destino", self.st / "novo",
                       "--backup", Path(self._tmp) / "bk", *extra)

    def foto(self, pasta):
        return {str(p.relative_to(pasta)): p.read_bytes() for p in sorted(pasta.rglob("*")) if p.is_file()}

    def test_copia_faz_backup_e_preserva_origem(self):
        origem = self.montar_antigo()
        antes = self.foto(origem.parent)
        r = self.migrar(origem)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.foto(origem.parent), antes, "a origem não pode mudar")
        novo = self.st / "novo"
        self.assertEqual((novo / "uso.jsonl").read_text(encoding="utf-8"), '{"a":1}\n')
        self.assertTrue((novo / "projetos" / "p.json").exists())
        self.assertEqual(json.loads((novo / "config.json").read_text(encoding="utf-8"))["doc_id"], "1AbC_dEf-123")
        self.assertNotIn("1AbC_dEf-123", r.stdout)
        bks = list((Path(self._tmp) / "bk").iterdir())
        self.assertEqual(len(bks), 1)
        self.assertTrue((bks[0] / "origem" / "uso.jsonl").exists())

    def test_idempotente_e_nao_sobrescreve(self):
        origem = self.montar_antigo()
        self.assertEqual(self.migrar(origem).returncode, 0)
        novo = self.st / "novo"
        with open(novo / "uso.jsonl", "a", encoding="utf-8") as h:
            h.write('{"b":2}\n')
        r = self.migrar(origem)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("nada a migrar", r.stdout)
        self.assertEqual((novo / "uso.jsonl").read_text(encoding="utf-8"), '{"a":1}\n{"b":2}\n')
        self.assertEqual(len(list((Path(self._tmp) / "bk").iterdir())), 1)

    def test_conflito_vira_copia_ao_lado(self):
        origem = self.montar_antigo()
        novo = self.st / "novo"
        novo.mkdir()
        (novo / "uso.jsonl").write_text('{"ja":1}\n', encoding="utf-8")
        r = self.migrar(origem)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((novo / "uso.jsonl").read_text(encoding="utf-8"), '{"ja":1}\n')
        self.assertEqual(len(list(novo.glob("uso.jsonl.migrado-*"))), 1)
        self.assertTrue(any((p / "destino" / "uso.jsonl").exists() for p in (Path(self._tmp) / "bk").iterdir()))
        self.assertIn("RESUMO: 1 arquivo(s) em conflito", r.stdout)
        self.assertIn("uso.jsonl.migrado-", r.stdout)

    def test_resumo_lista_conflito_de_arquivos_raiz_e_subdirs(self):
        origem = self.montar_antigo()
        novo = self.st / "novo"
        (novo / "projetos").mkdir(parents=True)
        (novo / "uso.jsonl").write_text('{"ja":1}\n', encoding="utf-8")
        (novo / "licoes.md").write_text("# L\n- 2026-12-02 | y | nova | [pendente]\n", encoding="utf-8")
        (novo / "projetos" / "p.json").write_text('{"novo":1}', encoding="utf-8")
        r = self.migrar(origem)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("RESUMO: 3 arquivo(s) em conflito", r.stdout)
        self.assertIn("uso.jsonl.migrado-", r.stdout)
        self.assertIn("licoes.md.migrado-", r.stdout)
        self.assertIn("p.json.migrado-", r.stdout)

    def test_seco_nao_grava_e_erros(self):
        origem = self.montar_antigo()
        r = self.migrar(origem, "--seco")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.st / "novo").exists())
        self.assertFalse((Path(self._tmp) / "bk").exists())
        self.assertEqual(self.py("migrar_estado.py", "--origem", Path(self._tmp) / "nada", "--destino", self.st / "x").returncode, 66)
        self.assertEqual(self.py("migrar_estado.py", "--foo").returncode, 64)
        r = self.py("migrar_estado.py", "--origem", origem, "--destino", self.st / "y", "--backup", Path(self._tmp) / "skills" / "bk")
        self.assertEqual(r.returncode, 64)
