"""v1.16.2 (1.11): o agy devolve usage acumulado por conversa; o custo de cada uso é a diferença dentro da conversa."""
import json, unittest
from base import CopiaSkill


def uso(quando, conv, total, projeto="alfa", modelo="m1", **extra):
    d = {"quando": quando, "projeto": projeto, "modelo": modelo, "nivel": "padrao", "modo": "plan", "segundos": 1,
         "status": "SUCCESS", "conversation_id": conv, "usage": None if total is None else {"total_tokens": total}}
    d.update(extra)
    return d


class Tokens(CopiaSkill):
    def status(self, regs, ultima="", *args):
        (self.st / "uso.jsonl").write_text("".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in regs), encoding="utf-8")
        (self.st / ".estado.json").write_text(json.dumps({"ultima": ultima}), encoding="utf-8")
        r = self.py("autoaprimorar.py", "--status", *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_acumulado_conta_uma_vez(self):
        out = self.status([uso("2026-12-01T01", "c1", 100), uso("2026-12-01T02", "c1", 150), uso("2026-12-01T03", "c1", 400)])
        self.assertIn("nivel=padrao modo=plan: 3 usos, 400 tokens", out)
        self.assertIn("projeto=alfa: 3 usos, 400 tokens", out)
        self.assertIn("tokens por modelo {'m1': 400}", out)

    def test_curto_usa_a_mesma_conta(self):
        out = self.status([uso("2026-12-01T01", "c1", 100), uso("2026-12-01T02", "c1", 150)], "", "--curto")
        self.assertIn("nivel=padrao modo=plan: 2 usos, 150 tokens", out)

    def test_conversa_que_atravessa_a_consolidacao(self):
        out = self.status([uso("2026-12-01T01", "c1", 200000), uso("2026-12-03T01", "c1", 220000)], "2026-12-02T00")
        self.assertIn("Uso: 1 usos", out)
        self.assertIn("tokens por modelo {'m1': 20000}", out)
        self.assertIn("projeto=alfa: 2 usos, 220000 tokens", out)

    def test_diferenca_vai_para_o_grupo_do_uso(self):
        out = self.status([uso("2026-12-01T01", "c1", 100), uso("2026-12-01T02", "c1", 130, modelo="m2", nivel="caro", projeto="beta")])
        self.assertIn("projeto=alfa: 1 usos, 100 tokens", out)
        self.assertIn("projeto=beta: 1 usos, 30 tokens", out)
        self.assertIn("nivel=caro modo=plan: 1 usos, 30 tokens", out)

    def test_historico_ignorado_no_filtro_ainda_serve_de_base(self):
        # usos de teste-* saem do resumo, mas o acumulado deles conta como base da mesma conversa
        out = self.status([uso("2026-12-01T01", "c1", 100, projeto="teste-x"), uso("2026-12-01T02", "c1", 130)])
        self.assertIn("tokens por modelo {'m1': 30}", out)

    def test_total_que_cai_conta_como_novo(self):
        out = self.status([uso("2026-12-01T01", "c1", 500), uso("2026-12-01T02", "c1", 80), uso("2026-12-01T03", "c1", 100)])
        self.assertIn("projeto=alfa: 3 usos, 600 tokens", out)  # 500 + 80 + 20

    def test_conversas_intercaladas_e_sem_id(self):
        out = self.status([uso("2026-12-01T01", "c1", 100), uso("2026-12-01T02", "c2", 50), uso("2026-12-01T03", None, 7),
                           uso("2026-12-01T04", "c1", 110), uso("2026-12-01T05", None, 9), uso("2026-12-01T06", "c2", 60)])
        self.assertIn("projeto=alfa: 6 usos, 186 tokens", out)  # 110 + 60 + 7 + 9

    def test_uso_sem_numero_ou_zerado_nao_apaga_a_base(self):
        out = self.status([uso("2026-12-01T01", "c1", 100), uso("2026-12-01T02", "c1", None), uso("2026-12-01T03", "c1", 0),
                           "{linha quebrada", "[1]", uso("2026-12-01T04", "c1", 120)])
        self.assertIn("projeto=alfa: 4 usos, 120 tokens (parcial: 1 sem tokens)", out)

    def test_campos_estranhos_nao_quebram(self):
        out = self.status([uso("2026-12-01T01", ["x"], 10), uso("2026-12-01T02", 5, True), uso("2026-12-01T03", {"a": 1}, -4)])
        self.assertIn("projeto=alfa: 3 usos, 10 tokens (parcial: 2 sem tokens)", out)

    def test_pedido_ao_gemini_leva_a_conta_certa(self):
        self.status([uso("2026-12-01T01", "c1", 100), uso("2026-12-01T02", "c1", 150)])
        r = self.py("autoaprimorar.py", "--force", "--embutir")
        pedido = [l[8:] for l in r.stdout.splitlines() if l.startswith("PEDIDO: ")][0]
        with open(pedido, encoding="utf-8") as h:
            self.assertIn("tokens por modelo {'m1': 150}", h.read())


if __name__ == "__main__":
    unittest.main()
