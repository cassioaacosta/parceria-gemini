import json, re, unittest
from base import RAIZ, SKILL

VER = r"v?(\d+\.\d+(?:\.\d+)?)"


def norm(v):
    return re.sub(r"^(\d+\.\d+)\.0$", r"\1", v)


class Versao(unittest.TestCase):
    def test_regex_aceita_patch(self):
        self.assertEqual(re.search(r"^# .*?" + VER, "# Parceria Claude ⇄ Gemini — v1.14.1", re.M).group(1), "1.14.1")
        self.assertEqual(re.search(r"^# .*?" + VER, "# X — v1.14", re.M).group(1), "1.14")

    def test_versoes_alinhadas(self):
        pj = json.loads((RAIZ / "plugins/parceria-gemini/.claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
        titulo = lambda p: re.search(r"^# .*?" + VER, p.read_text(encoding="utf-8"), re.M).group(1)
        vs = {norm(pj), norm(titulo(SKILL / "SKILL.md")), norm(titulo(RAIZ / "claude-ai" / "SKILL.md"))}
        self.assertEqual(len(vs), 1, vs)


if __name__ == "__main__":
    unittest.main()
