"""v1.24.1: DN, "nasc." e "nascimento" no meio da frase; lição colada do Doc sem o "- ". Todos os valores são inventados."""
import sys, time, unittest
from pathlib import Path

from base import CopiaSkill, SKILL

sys.path.insert(0, str(SKILL / "references"))
import autoaprimorar, preflight  # noqa: E402

# partido em dois: este arquivo também passa pelo detector
DIA, DN, NC = "12/03/" + "1970", "D" + "N", "nasc" + "imento"
FRASE = dict(preflight.PESSOAIS).get("data de nascimento em frase")

ACUSA = (
    f"Maria Souza, {DN}: {DIA}, com dor.", f"Maria Souza, {DN} {DIA}", f"Maria Souza (D.N. {DIA})", f"Maria Souza, D.N.: {DIA}", f"Maria Souza, 56 anos, {DN}: {DIA}",
    f"Maria Souza, {NC} {DIA}", f"Maria Souza, {NC}: {DIA}", f"Maria Souza ({NC} {DIA})", f"Maria Souza - {NC} em {DIA}", f"Maria Souza {NC}: {DIA}",
    f"Maria Souza, nasc. {DIA}", f"Maria Souza, nasc.: {DIA}", f"Maria Souza, nasc {DIA}", f"Maria Souza, data nasc: {DIA}", f"Maria Souza, Data de nasc.: {DIA}", f"Maria Souza, dt. nasc. {DIA}", f"Maria Souza, data {NC}: {DIA}",
    f"A paciente do leito 3, {DN}: {DIA}, tem dor.", f"Maria Souza, **{DN}:** {DIA}", f"Maria Souza, {DN}: 1970-" + "03-12",
    f"Maria Souza, dt.nasc. {DIA}", f"Maria Souza, dt.{NC}: {DIA}", f"Maria Souza, {DN}: **{DIA}**", f"A paciente, nasc.: **{DIA}**",
)
FICHA = tuple(f"- Paciente: P01\n- {r}: {DIA}" for r in (DN, "D.N.", "Nasc.", "Dt. Nasc.", "Data de nasc.", "**Nasc.**")) + (f"Nasc.: **{DIA}**",)
FICHA_PASSA = ("nasc: 03/1970", "Nasc.: 1970", "D.N.: 03/1970", "dn: cn=admin,dc=x")
PASSA = (
    f"Tubo {DN} 100, entregue em {DIA}.", f"O projeto, {NC}: {DIA}.", f"Paciente P01, {DN}: 03/1970.", f"Ana Paula Nascimento {DIA}", f"Ana Paula Nascimento, {DIA}",
    f"A paciente Ana Nascimento, {DIA}, voltou.", f"A paciente Ana Nascimento em {DIA} teve alta.", f"O paciente informa {DN} no formulário. Reunião em {DIA}.", f"Paciente: preencha {DN} (DD/MM/AAAA).",
)


class NascimentoAbreviado(CopiaSkill):
    def test_acusa(self):
        for t in ACUSA:
            with self.subTest(t):
                self.assertTrue(FRASE.search(t))

    def test_passa(self):
        for t in PASSA:
            with self.subTest(t):
                self.assertFalse(FRASE.search(t))

    def test_ficha(self):
        ficha = next(r for t, r in preflight.PESSOAIS if t.startswith("ficha"))
        for grupo, espera in ((FICHA, True), (FICHA_PASSA, False)):
            for t in grupo:
                with self.subTest(t):
                    self.assertEqual(bool(ficha.search(t)), espera)

    def test_so_avisa(self):
        p = Path(self._tmp) / "caso.md"
        p.write_text("TAREFA: resuma\n" + ACUSA[0] + "\n", encoding="utf-8")
        r = self.py("preflight.py", p, "--montado")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("data de nascimento em frase", r.stderr)

    def test_tempo_linear(self):
        for t in (f"Maria Souza, {DN}: ", f"{NC}: ", "data de nasc. ", f", {NC} em ", "nasc.", "paciente dt. ", f"O projeto, {DN}: {DIA}. "):
            with self.subTest(t):
                ini = time.perf_counter()
                FRASE.search(t * (400_000 // len(t)))
                self.assertLess(time.perf_counter() - ini, 5)


class LicaoDoDoc(unittest.TestCase):
    def test_sem_o_traco(self):
        for l in ("- 2026-12-28 | agy | x | [pendente]", "2026-12-28 | agy | x | [pendente]", "28/12/2026 | agy | x", "* 2026-12-28 | agy | x", "  - 2026-12-28 | agy | x", "• 28/12/2026| agy | x"):
            with self.subTest(l):
                self.assertTrue(autoaprimorar.eh_pendente(l))
                self.assertTrue(autoaprimorar.consolidada(l + " [aplicada v1.24.1]"))
                self.assertEqual(autoaprimorar.canal_licao(l), "agy")

    def test_o_que_nao_e_licao(self):
        for l in ("# Lições", "", "- texto solto", "<!-- sincronizado com o Doc em 2026-12-28 -->", "2026-12-28", "Em 2026-12-28 | agy | x", "2026-12-28 | agy | x [descartada v1.24.1]"):
            with self.subTest(l):
                self.assertFalse(autoaprimorar.eh_pendente(l))


if __name__ == "__main__":
    unittest.main()
