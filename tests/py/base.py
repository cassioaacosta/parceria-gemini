"""Base dos testes Python (só stdlib): cada teste roda numa cópia temporária da skill."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SKILL = RAIZ / "plugins" / "parceria-gemini" / "skills" / "parceria-gemini"


class CopiaSkill(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="pg-py-")
        self.skill = Path(self._tmp) / "skill"
        shutil.copytree(SKILL, self.skill, ignore=shutil.ignore_patterns(".tmp", "projetos", "uso.jsonl", "__pycache__", "propostas", ".estado*.json"))
        self.ref = self.skill / "references"
        self.st = Path(self._tmp) / "estado"  # AGY_STATE_DIR: estado separado do código (v1.15)
        self.st.mkdir()
        self.env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", AGY_STATE_DIR=str(self.st))
        self.env.pop("AGY_REF_ORIG", None)

    def tearDown(self):
        shutil.rmtree(self._tmp, ignore_errors=True)

    def py(self, script, *args, stdin=None, env=None):
        return subprocess.run([sys.executable, str(self.ref / script), *map(str, args)], input=stdin, capture_output=True,
                              text=True, encoding="utf-8", env=env or self.env, cwd=self._tmp)

    def popen(self, script, *args):
        return subprocess.Popen([sys.executable, str(self.ref / script), *map(str, args)], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, env=self.env, cwd=self._tmp)
