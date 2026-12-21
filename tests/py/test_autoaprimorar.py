"""D6 (.estado.json corrompido, nome único de pedido) e D7 (timeout fora do gatilho)."""
import re, unittest
from base import CopiaSkill


class Estado(CopiaSkill):
    def test_estado_corrompido_renomeado_e_segue(self):
        (self.ref / ".estado.json").write_text("{quebrado", encoding="utf-8")
        r = self.py("autoaprimorar.py", "--check")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("corrompido", r.stderr)
        self.assertEqual(len(list(self.ref.glob(".estado.corrompido-*.json"))), 1)
        self.assertFalse((self.ref / ".estado.json").exists())

    def test_dois_pedidos_no_mesmo_segundo(self):
        r1 = self.py("autoaprimorar.py", "--force", "--embutir")
        r2 = self.py("autoaprimorar.py", "--force", "--embutir")
        self.assertEqual((r1.returncode, r2.returncode), (2, 2), r1.stderr + r2.stderr)
        p1 = re.search(r"^PEDIDO: (.+)$", r1.stdout, re.M).group(1)
        p2 = re.search(r"^PEDIDO: (.+)$", r2.stdout, re.M).group(1)
        self.assertNotEqual(p1, p2)
        self.assertRegex(p1, r"pedido-\d{8}-\d{6}(-\d+)?\.md$")
        self.assertEqual(len(list((self.ref / "propostas").glob("pedido-*.md"))), 2)


if __name__ == "__main__":
    unittest.main()
