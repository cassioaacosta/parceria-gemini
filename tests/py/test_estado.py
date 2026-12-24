"""v1.15 (Q1/Q6): estado separado do código, config.json. Só pastas temporárias; nunca o ~/.claude real."""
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
