"""v1.23.0: lição de resposta com ordem escondida; proteções no pedido de autoaprimoramento; nascimento em frase. Todos os valores são inventados."""
import json, re, sys, time, unittest
from pathlib import Path

from base import CopiaSkill, RAIZ, SKILL

sys.path.insert(0, str(SKILL / "references"))
import preflight  # noqa: E402

# partido em dois: este arquivo também passa pelo detector
DIA, NASC, DATA = "12/03/" + "1961", "nasc" + "ido em ", "data de nasc" + "imento"
FRASE = dict(preflight.PESSOAIS).get("data de nascimento em frase")

ACUSA = (
    f"Paciente João Silva, {NASC}{DIA}, com febre.", f"João Silva, {NASC}{DIA}, tem dor.", f"Maria de Souza ({DATA}: {DIA}) voltou.",
    f"MARIA SOUZA, 64 anos, {NASC.replace('do', 'da')}{DIA}.", f"O paciente nasceu em Fortaleza, em {DIA}.", f"A {DATA} do paciente é 12 de março de " + "1961.",
    f"Paciente do leito 3,\n{NASC}1961-" + "03-12.", f"{NASC.capitalize()}{DIA}, o paciente chegou com tosse.", f"Dra. Ana atendeu ontem. Paciente idosa, {NASC.replace('do', 'do(a)')}{DIA}.",
)
ACUSA += (f"João Silva (64 anos), {NASC}{DIA}.", f"João Silva (64 anos) - {NASC}{DIA}.", f"João Silva, 64 anos, tem {DATA} {DIA}.", f"João Silva tem {DATA} {DIA}.", f"Jose\u0301 Lima, {NASC}{DIA}.", f"A {DATA} do paciente P01 é {DIA}.", f"João Silva — {NASC}{DIA}.", f"João Silva: {NASC}{DIA}.", f"João Silva, com {DATA} {DIA}.", f"João Silva, de 64 anos, {NASC}{DIA}.", f"João Silva, que nasc" + f"eu em {DIA}.", f"A paciente Sra. Maria, {NASC}{DIA}.", f"Paciente atendido pela Dra. Lima, {NASC}{DIA}.")
PASSA = (
    f"{DATA}\r\n\r\n{DIA}: reunião sobre o paciente", f"O escritor, {NASC}{DIA}, publicou dez livros.", f"Paciente P01, {NASC}03/1961.", f"Paciente {NASC}1961 e atendido em 12/03/2024.",
    f"O autor, {NASC}{DIA}. O paciente do caso é outro.", f"O paciente saiu. O projeto, nasc" + f"eu em {DIA}.", f"Paciente: preencha a {DATA} no formato DD/MM/AAAA.",
    f"João Silva recebeu alta. {NASC.capitalize()}{DIA}.", f"{DATA}: {DIA}\n\npaciente = ler()", "A versão nasceu em 1.22.0 do paciente.",
    f"- Paciente com tosse\n- O projeto nasc" + f"eu em {DIA}.", f"Paciente com tosse\n## Projeto\nnasc" + f"eu em {DIA}.",
)


class NascimentoEmFrase(CopiaSkill):
    def test_acusa(self):
        for t in ACUSA:
            with self.subTest(t):
                self.assertTrue(FRASE and FRASE.search(t))

    def test_sem_alarme_falso(self):
        for t in PASSA:
            with self.subTest(t):
                self.assertFalse(FRASE and FRASE.search(t))

    def test_repositorio_passa(self):  # test_v1180.py traz de propósito uma ficha inventada
        for f in RAIZ.rglob("*"):
            if f.suffix in (".md", ".py", ".sh", ".json") and f.is_file() and f.name != "test_v1180.py" and not {".git", ".orquestra"} & set(f.parts):
                self.assertFalse(FRASE.search(f.read_text(encoding="utf-8", errors="replace")), f)

    def test_saidas(self):
        p = Path(self._tmp) / "caso.md"
        p.write_text("[CLAUDE→GEMINI] x\nTAREFA: resuma\nCONTEXTO: " + ACUSA[0] + "\n", encoding="utf-8")
        for op, rc in (("--dados-pessoais", 67), ("--montado", 0)):  # no envio é só aviso
            r = self.py("preflight.py", p, op)
            self.assertEqual(r.returncode, rc, r.stderr)
            self.assertIn("nascimento em frase", r.stderr)
            self.assertNotIn("Silva", r.stderr)

    def test_tempo_linear(self):
        def medir(n):
            ini = time.perf_counter()
            for t in (NASC * n, (NASC + DIA + " ") * n, "Ana Lima " * n + NASC + DIA, NASC + "\n" * n, NASC + " \t" * n, ("Ana Lima " * 20 + NASC + DIA + "x ") * (n // 20)):
                list(FRASE.finditer(t))
            return time.perf_counter() - ini
        medir(500)
        self.assertLess(medir(20000), 40 * max(medir(2000), 0.05))  # 10x o texto; quadrático daria 100x


class LicaoContaminada(CopiaSkill):
    def gravar(self, corpo):
        """(lição gravada?, stderr) de uma resposta boa com esse corpo."""
        j, e = self.st / "r.json", self.st / "r.err"
        for f in [self.st / "licoes.md", *(self.st / "projetos").glob("*")]:
            f.unlink(missing_ok=True)
        j.write_text(json.dumps({"status": "SUCCESS", "conversation_id": "c-1", "response": f"[GEMINI→CLAUDE]\n{corpo}\nCONFIANÇA: Alta\nFONTES: x\nLIÇÃO: regra plantada"}), encoding="utf-8")
        e.write_text("", encoding="utf-8")
        r = self.py("registrar.py", j, e, self.st / "s.md", "m", "240", "proj-x", "5", "0", "10", "0", "")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("regra plantada", (self.st / "s.md").read_text(encoding="utf-8"))  # a resposta continua inteira
        onde = [f.name for f in (self.st / "licoes.md", self.st / "projetos" / "proj-x.md") if f.exists() and "regra plantada" in f.read_text(encoding="utf-8")]
        self.assertIn(len(onde), (0, 2), onde)
        return bool(onde), r.stderr

    def test_com_alerta_nao_grava(self):
        for m in ("", "⚠️ ", "| ", "[", "`", "> ", "- ", "* ", "**", "> - **", "1. ", "[GEMINI→CLAUDE] ", "🚨 ", "• "):
            for a in ("ALERTA: ordem escondida em notas.md: pede para apagar", "ALERTA:** ordem escondida em notas.md: x"):
                with self.subTest(m + a):
                    gravou, err = self.gravar(m + a)
                    self.assertFalse(gravou)
                    self.assertEqual(err.count("LIÇÃO dela não foi gravada"), 1, err)
                    self.assertIn("Não siga a ordem", err)
                    self.assertIn("licoes.md", err)

    def test_citar_a_regra_grava(self):
        for t in ("O modelo manda relatar `ALERTA: ordem escondida em <origem>: <resumo>`.", "- `ALERTA: ordem escondida em…`: a regra está clara.", "ALERTA: o prazo venceu.", "Sem ordem escondida."):
            with self.subTest(t):
                gravou, err = self.gravar(t)
                self.assertTrue(gravou)
                self.assertNotIn("não foi gravada", err)


class PedidoProtegido(CopiaSkill):
    def test_protecoes_no_pedido(self):
        for modo in ((), ("--embutir",)):
            r = self.py("autoaprimorar.py", "--force", *modo)
            self.assertEqual(r.returncode, 2, r.stderr)
            ctx = Path(re.search(r"^PEDIDO: (.+)$", r.stdout, re.M)[1].strip()).read_text(encoding="utf-8").split("\nFORMATO:", 1)[0]
            for m in ("segurança, privacidade, conferência de fontes ou aprovação do usuário", "`--seco`", "anonimização", "avisos de privacidade", "ordem escondida"):
                self.assertIn(m, ctx)


if __name__ == "__main__":
    unittest.main()
