"""v1.17 (2.7): registrar.py separa tempo esgotado (124) de ferramenta negada (69) e diz o próximo passo."""
import json
import sys
import unittest
from pathlib import Path

from base import CopiaSkill, SKILL

sys.path.insert(0, str(SKILL / "references"))
import preflight  # noqa: E402

PT = ("[agy] print timeout after 4m0s with turn in progress; returning partial output\n"
      "error: print timeout after 4m0s with the turn still in progress; the response is incomplete\n")
NEGOU = "no output produced: a tool required the command permission\n"


class Registrar(CopiaSkill):
    def reg(self, d, err="", cod="1", **amb):
        j, e, self.saida = self.st / "r.json", self.st / "r.err", self.st / "s.md"
        j.write_text(d if isinstance(d, str) else json.dumps(d), encoding="utf-8")
        e.write_text(err, encoding="utf-8")
        r = self.py("registrar.py", j, e, self.saida, "m", "240", "", "245", cod, "10", "0", "", env=dict(self.env, **amb))
        self.uso = json.loads((self.st / "uso.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        return r

    def test_print_timeout_com_parcial(self):
        r = self.reg({"status": "ERROR", "response": "metade", "conversation_id": "abc-1"}, PT, "3")
        self.assertEqual(r.returncode, 124, r.stderr)
        self.assertIn("--resume abc-1 --timeout 480", r.stderr)
        self.assertIn("tempo esgotado", self.uso["problema"])
        self.assertEqual((self.uso["exit"], self.uso["status"], self.uso["chars_resposta"]), (3, "ERROR", 6))
        self.assertTrue(self.saida.read_text(encoding="utf-8").startswith("[RESPOSTA PARCIAL"))

    def test_tempo_antes_de_permissao(self):
        for d, err, cod in (({"status": "ERROR", "response": ""}, NEGOU + PT, "3"), ("", NEGOU, "124"), ("", NEGOU, "137"),
                            ({"status": "TIMEOUT", "response": ""}, NEGOU, "1")):
            with self.subTest(err=err, cod=cod):
                r = self.reg(d, err, cod)
                self.assertEqual(r.returncode, 124, r.stderr)
                self.assertNotIn("headless negou", r.stdout + r.stderr)

    def test_print_timeout_no_campo_error(self):
        self.assertEqual(self.reg({"status": "ERROR", "response": "", "error": "print timeout after 4m0s"}, "", "3").returncode, 124)

    def test_id_so_quando_conhecido_e_valido(self):
        self.assertNotIn("--resume", self.reg("", "", "124").stderr)
        self.assertNotIn("--resume", self.reg({"status": "TIMEOUT", "response": "", "conversation_id": "x; rm -rf /"}).stderr)
        self.assertIn("--resume velha-1", self.reg("", "", "124", AGY_REG_RESUME="velha-1").stderr)
        self.assertIsNone(self.uso["conversation_id"])  # o registro guarda só o que o agy devolveu

    def test_negada(self):
        for cod, d in (("0", {"status": "SUCCESS", "response": ""}), ("1", "")):
            r = self.reg(d, NEGOU, cod)
            self.assertEqual(r.returncode, 69, r.stderr)
            self.assertIn("headless negou", r.stdout)

    def test_resposta_que_cita_a_negativa_nao_e_negada(self):
        d = {"status": "ERROR", "response": "o wrapper trata 'no output produced' com permission e print timeout after 4m0s"}
        self.assertEqual(self.reg(d, "error: 500 internal").returncode, 1)
        d["status"] = "SUCCESS"
        self.assertEqual(self.reg(d, "", "0").returncode, 0)

    def test_sucesso_vazio_diz_que_veio_vazio(self):
        r = self.reg({"status": "SUCCESS", "response": ""}, "", "0")
        self.assertEqual(r.returncode, 1)
        self.assertIn("resposta vazia", r.stdout)

    def test_cota_nunca_depois_de_print_timeout(self):
        e, j = self.st / "e", self.st / "j"
        j.write_text('{"status":"ERROR","response":"x"}', encoding="utf-8")
        e.write_text("RESOURCE_EXHAUSTED: quota exceeded\n" + PT, encoding="utf-8")
        self.assertFalse(preflight.eh_cota(str(e), str(j), "3"))

    def test_negada_com_aviso_de_rede_continua_negada(self):
        r = self.reg({"status": "ERROR", "response": ""}, "warning: mcp server init timed out\nno output produced: a tool required the command permission", "1")
        self.assertEqual(r.returncode, 69, r.stdout)

    def test_negada_na_edicao_avisa_do_worktree(self):
        r = self.reg({"status": "ERROR", "response": ""}, "no output produced: a tool required the command permission", "1", AGY_REG_EDITAR="D:/wt")
        self.assertEqual(r.returncode, 69)
        self.assertIn("--permitir-sujo", r.stderr)

    def test_licao_so_de_resposta_boa(self):
        texto = "[GEMINI→CLAUDE] x\n---\nCONFIANÇA: alta\nLIÇÃO: texto cortado no meio"
        self.reg({"status": "ERROR", "response": texto}, "", "1")
        self.assertNotIn("texto cortado", (self.st / "licoes.md").read_text(encoding="utf-8"))
        self.reg({"status": "SUCCESS", "response": texto}, "", "0")
        self.assertIn("texto cortado", (self.st / "licoes.md").read_text(encoding="utf-8"))

    def test_dividir_pede_conversa_nova_e_segundo_plano(self):
        r = self.reg({"status": "ERROR", "response": "parte"}, PT, "3")
        self.assertIn("--novo", r.stderr)
        self.assertIn("run_in_background", r.stderr)


class Foto(CopiaSkill):
    def test_opcional_nao_falha(self):
        """Sem --allow a foto só serve ao aviso: erro não pode barrar a chamada nem virar 68."""
        nada, arq = Path(self._tmp) / "nao-existe", self.st / "f" / "x.foto"
        arq.parent.mkdir()
        self.assertEqual(self.py("wrapper_util.py", "foto", nada, arq, "--opcional").returncode, 0)
        r = self.py("wrapper_util.py", "conferir", nada, arq, "--")
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
        self.assertEqual(self.py("wrapper_util.py", "foto", nada, arq).returncode, 64)


if __name__ == "__main__":
    unittest.main()
