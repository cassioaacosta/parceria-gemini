"""D5: travas do SO + escrita atômica. Processos paralelos não perdem linhas nem contagens."""
import json, unittest
from base import CopiaSkill

N = 12


class Concorrencia(CopiaSkill):
    def _jsons(self, i, status="ERRO"):
        j = self.ref / f"r{i}.json"
        j.write_text(json.dumps({"status": status, "response": "", "conversation_id": f"c{i}"}), encoding="utf-8")
        (self.ref / f"r{i}.err").write_text("x", encoding="utf-8")
        return j

    def test_registrar_paralelo_nao_perde_nada(self):
        procs = [self.popen("registrar.py", self._jsons(i), self.ref / f"r{i}.err", self.ref / f"s{i}.md",
                            "m", "90", "alfa", "1", "1", "10", "0", "") for i in range(N)]
        for p in procs:
            p.communicate(timeout=180)
        uso = (self.ref / "uso.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(uso), N)
        for l in uso:
            json.loads(l)
        lic = [l for l in (self.ref / "licoes.md").read_text(encoding="utf-8").splitlines() if "[auto:alfa]" in l]
        self.assertEqual(len(lic), N)
        d = json.loads((self.ref / "projetos" / "alfa.json").read_text(encoding="utf-8"))
        self.assertEqual((d["usos"], d["problemas"]), (N, N))
        md = (self.ref / "projetos" / "alfa.md").read_text(encoding="utf-8")
        self.assertEqual(md.count("problema [auto]"), N)
        self.assertEqual(md.count("# Projeto"), 1)

    def test_feedback_e_marcar_concorrentes(self):
        (self.ref / "licoes.md").write_text("# Lições\n\n- 2026-12-01 | x | antiga | [pendente]\n", encoding="utf-8")
        procs = [self.popen("projetos.py", "feedback", "beta", f"fb {i}") for i in range(N)]
        procs += [self.popen("autoaprimorar.py", "--marcar", f"v9.{i}") for i in range(4)]
        for p in procs:
            p.communicate(timeout=180)
            self.assertEqual(p.returncode, 0)
        txt = (self.ref / "licoes.md").read_text(encoding="utf-8")
        for i in range(N):
            self.assertIn(f"| fb {i} |", txt)
        self.assertNotIn("antiga | [pendente]", txt)
        self.assertEqual(len([l for l in txt.splitlines() if l.startswith("- ")]), N + 1)
        md = (self.ref / "projetos" / "beta.md").read_text(encoding="utf-8")
        self.assertEqual(md.count("| feedback |"), N)

    def test_resumir_atomico_e_registrar_removido(self):
        r = self.py("projetos.py", "resumir", "gama", "-", stdin="resumo x")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.ref / "projetos" / "gama.resumo.md").read_text(encoding="utf-8"), "resumo x")
        self.assertEqual(list((self.ref / "projetos").glob("*.tmp")), [])
        self.assertEqual(self.py("projetos.py", "registrar", "gama", "0").returncode, 64)

    def test_trava_liberada_quando_processo_morre(self):
        code = ("import sys,os;sys.path.insert(0,sys.argv[1]);import projetos\n"
                "with projetos.trava('licoes'):\n  os._exit(9)\n")
        import subprocess, sys
        r = subprocess.run([sys.executable, "-c", code, str(self.ref)], env=self.env)
        self.assertEqual(r.returncode, 9)
        r = self.py("projetos.py", "feedback", "delta", "depois da queda")
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
