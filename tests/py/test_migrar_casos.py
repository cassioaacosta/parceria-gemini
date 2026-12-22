"""Casos extras do migrador (v1.15): TOCTOU, sufixos únicos, config.json não-dict, idempotência de idênticos e template vazio de licoes.md.

Todos os testes rodam exclusivamente em pastas temporárias (self._tmp); nunca tocam no ~/.claude real.
"""
import contextlib, datetime, importlib.util, io, json, shutil, unittest
from pathlib import Path
from unittest import mock

from base import CopiaSkill


class _FakeDtMod:
    class datetime:
        @staticmethod
        def now(tz=None):
            return datetime.datetime(2026, 12, 21, 12, 0, 0)


class TestMigrarCasos(CopiaSkill):
    def _carregar_migrador(self):
        spec = importlib.util.spec_from_file_location("migrar_estado_teste", self.ref / "migrar_estado.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def _criar_origem(self, nome, uso=None, licoes=None, projetos=None, doc_id=None):
        raiz = Path(self._tmp) / nome
        ref = raiz / "references"
        ref.mkdir(parents=True, exist_ok=True)
        if uso is not None:
            (ref / "uso.jsonl").write_bytes(uso if isinstance(uso, bytes) else uso.encode("utf-8"))
        if licoes is not None:
            (ref / "licoes.md").write_bytes(licoes if isinstance(licoes, bytes) else licoes.encode("utf-8"))
        if projetos:
            pdir = ref / "projetos"
            pdir.mkdir(exist_ok=True)
            for arq, conteudo in projetos.items():
                (pdir / arq).write_text(conteudo, encoding="utf-8")
        if doc_id is not None:
            (raiz / "SKILL.md").write_text(f"Doc https://docs.google.com/document/d/{doc_id}/edit\n", encoding="utf-8")
        return ref

    def _rodar_inproc(self, mod, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = mod.main([str(a) for a in args])
        return rc, buf.getvalue()

    def _rodar_com_toctou(self, mod, origem, destino, bk, injetar):
        orig_copytree = shutil.copytree
        disparou = []

        def copytree_corrida(src, dst, *args, **kwargs):
            res = orig_copytree(src, dst, *args, **kwargs)
            if not disparou and Path(src).resolve() == destino.resolve():
                disparou.append(True)
                injetar()
            return res

        with mock.patch.object(mod.shutil, "copytree", side_effect=copytree_corrida):
            rc, out = self._rodar_inproc(mod, "--origem", origem, "--destino", destino, "--backup", bk)
        self.assertTrue(disparou, "hook TOCTOU não disparou durante o backup do destino")
        return rc, out

    def test_conflito_sufixo_unico_mesmo_segundo_arquivo_e_pasta(self):
        mod = self._carregar_migrador()
        o1 = self._criar_origem("orig1", uso='{"o":1}\n', projetos={"p1.json": '{"p":1}'})
        o2 = self._criar_origem("orig2", uso='{"o":2}\n', projetos={"p2.json": '{"p":2}'})
        dest = self.st / "dest-sufixo"
        (dest / "projetos").mkdir(parents=True)
        (dest / "uso.jsonl").write_text('{"dest":0}\n', encoding="utf-8")
        (dest / "projetos" / "base.json").write_text('{"base":0}', encoding="utf-8")
        bk = Path(self._tmp) / "bk-sufixo"

        with mock.patch.object(mod, "datetime", _FakeDtMod):
            rc1, _ = self._rodar_inproc(mod, "--origem", o1, "--destino", dest, "--backup", bk)
            rc2, _ = self._rodar_inproc(mod, "--origem", o2, "--destino", dest, "--backup", bk)

        self.assertEqual((rc1, rc2), (0, 0))
        self.assertEqual((dest / "uso.jsonl").read_text(encoding="utf-8"), '{"dest":0}\n')
        self.assertEqual((dest / "uso.jsonl.migrado-20261221-120000").read_text(encoding="utf-8"), '{"o":1}\n')
        self.assertEqual((dest / "uso.jsonl.migrado-20261221-120000-1").read_text(encoding="utf-8"), '{"o":2}\n')
        self.assertEqual((dest / "projetos" / "base.json").read_text(encoding="utf-8"), '{"base":0}')
        # v1.15 (item 5): projetos/ é mesclado arquivo a arquivo, sem pasta projetos.migrado-*
        self.assertEqual((dest / "projetos" / "p1.json").read_text(encoding="utf-8"), '{"p":1}')
        self.assertEqual((dest / "projetos" / "p2.json").read_text(encoding="utf-8"), '{"p":2}')
        self.assertEqual(list(dest.glob("projetos.migrado-*")), [])
        self.assertEqual(len(list(bk.iterdir())), 2)

    def test_toctou_arquivo_criado_durante_backup_nao_sobrescreve(self):
        mod = self._carregar_migrador()
        origem = self._criar_origem("orig-toctou-arq", uso='{"antigo":1}\n')
        dest = self.st / "dest-toctou-arq"
        dest.mkdir(parents=True)
        bk = Path(self._tmp) / "bk-toctou-arq"

        rc, _ = self._rodar_com_toctou(
            mod, origem, dest, bk,
            lambda: (dest / "uso.jsonl").write_text('{"concorrente":2}\n', encoding="utf-8"),
        )
        self.assertEqual(rc, 0)
        self.assertEqual((dest / "uso.jsonl").read_text(encoding="utf-8"), '{"concorrente":2}\n')
        migrados = list(dest.glob("uso.jsonl.migrado-*"))
        self.assertEqual(len(migrados), 1)
        self.assertEqual(migrados[0].read_text(encoding="utf-8"), '{"antigo":1}\n')

    def test_toctou_pasta_criada_durante_backup_nao_sobrescreve(self):
        mod = self._carregar_migrador()
        origem = self._criar_origem("orig-toctou-dir", projetos={"antigo.json": '{"a":1}'})
        dest = self.st / "dest-toctou-dir"
        dest.mkdir(parents=True)
        bk = Path(self._tmp) / "bk-toctou-dir"

        def criar_dir():
            (dest / "projetos").mkdir()
            (dest / "projetos" / "concorrente.json").write_text('{"novo":2}', encoding="utf-8")

        rc, _ = self._rodar_com_toctou(mod, origem, dest, bk, criar_dir)
        self.assertEqual(rc, 0)
        self.assertEqual((dest / "projetos" / "concorrente.json").read_text(encoding="utf-8"), '{"novo":2}')
        self.assertEqual((dest / "projetos" / "antigo.json").read_text(encoding="utf-8"), '{"a":1}')
        self.assertEqual(list(dest.glob("projetos.migrado-*")), [])

    def test_toctou_licoes_template_alterado_durante_backup_nao_sobrescreve(self):
        mod = self._carregar_migrador()
        origem = self._criar_origem("orig-toctou-lic", licoes="# Lições\n- 2026-12-01 | x | antiga | [pendente]\n")
        dest = self.st / "dest-toctou-lic"
        dest.mkdir(parents=True)
        (dest / "licoes.md").write_bytes((self.ref / "licoes.md").read_bytes())
        bk = Path(self._tmp) / "bk-toctou-lic"

        def anexar_licao():
            with open(dest / "licoes.md", "a", encoding="utf-8", newline="\n") as h:
                h.write("- 2026-12-21 | agy [auto] | concorrente | [pendente]\n")

        rc, _ = self._rodar_com_toctou(mod, origem, dest, bk, anexar_licao)
        self.assertEqual(rc, 0)
        atual = (dest / "licoes.md").read_text(encoding="utf-8")
        self.assertIn("concorrente", atual)
        self.assertNotIn("antiga", atual)
        migrados = list(dest.glob("licoes.md.migrado-*"))
        self.assertEqual(len(migrados), 1)
        self.assertIn("antiga", migrados[0].read_text(encoding="utf-8"))

    def test_config_json_nao_dict_e_invalido_nao_sobrescreve(self):
        for idx, bruto in enumerate(["[]", '"texto"', "123", "null", "{quebrado"]):
            origem = self._criar_origem(f"orig-cfg-{idx}", doc_id="1AbC_dEf-123")
            dest = self.st / f"dest-cfg-{idx}"
            dest.mkdir(parents=True)
            cfg_f = dest / "config.json"
            cfg_f.write_text(bruto, encoding="utf-8")
            bk = Path(self._tmp) / f"bk-cfg-{idx}"

            r = self.py("migrar_estado.py", "--origem", origem, "--destino", dest, "--backup", bk)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)  # até a v1.16.1: exit 0 com "nada a migrar"
            self.assertIn(str(cfg_f), r.stderr)
            self.assertNotIn("nada a migrar", r.stdout)
            self.assertEqual(cfg_f.read_text(encoding="utf-8"), bruto, f"sobrescreveu config.json com {bruto}")

        # dict válido sem doc_id: preserva chaves existentes e acrescenta doc_id
        origem_ok = self._criar_origem("orig-cfg-dict", doc_id="1AbC_dEf-123")
        dest_ok = self.st / "dest-cfg-dict"
        dest_ok.mkdir(parents=True)
        (dest_ok / "config.json").write_text('{"extra": 1}\n', encoding="utf-8")
        r = self.py("migrar_estado.py", "--origem", origem_ok, "--destino", dest_ok, "--backup", Path(self._tmp) / "bk-cfg-dict")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads((dest_ok / "config.json").read_text(encoding="utf-8")), {"extra": 1, "doc_id": "1AbC_dEf-123"})

        # TOCTOU: config.json criado como não-dict durante o backup não é sobrescrito
        mod = self._carregar_migrador()
        origem_r = self._criar_origem("orig-cfg-toctou", doc_id="1AbC_dEf-123")
        dest_r = self.st / "dest-cfg-toctou"
        dest_r.mkdir(parents=True)
        bk_r = Path(self._tmp) / "bk-cfg-toctou"
        rc, _ = self._rodar_com_toctou(
            mod, origem_r, dest_r, bk_r,
            lambda: (dest_r / "config.json").write_text("[]", encoding="utf-8"),
        )
        self.assertEqual(rc, 1)  # o resto foi migrado, mas o Doc ID não coube: não pode sair 0 em silêncio
        self.assertEqual((dest_r / "config.json").read_text(encoding="utf-8"), "[]")

    def test_identico_marcado_como_feito_e_idempotente_apos_mutacao(self):
        # Caso 1: apenas item idêntico (nada para copiar)
        origem = self._criar_origem("orig-id1", uso='{"a":1}\n')
        dest = self.st / "dest-id1"
        dest.mkdir(parents=True)
        (dest / "uso.jsonl").write_bytes(b'{"a":1}\n')
        bk = Path(self._tmp) / "bk-id1"

        r_seco = self.py("migrar_estado.py", "--origem", origem, "--destino", dest, "--backup", bk, "--seco")
        self.assertEqual(r_seco.returncode, 0, r_seco.stderr)
        self.assertFalse((dest / ".migrado.json").exists())
        self.assertFalse(bk.exists())

        r1 = self.py("migrar_estado.py", "--origem", origem, "--destino", dest, "--backup", bk)
        self.assertEqual(r1.returncode, 0, r1.stderr)
        self.assertTrue((dest / ".migrado.json").exists())
        marca = json.loads((dest / ".migrado.json").read_text(encoding="utf-8"))
        self.assertIn(str((origem / "uso.jsonl").resolve()), marca["itens"].get("uso.jsonl", []))
        self.assertFalse(bk.exists())

        with open(dest / "uso.jsonl", "a", encoding="utf-8", newline="\n") as h:
            h.write('{"b":2}\n')
        r2 = self.py("migrar_estado.py", "--origem", origem, "--destino", dest, "--backup", bk)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertIn("nada a migrar", r2.stdout)
        self.assertEqual(list(dest.glob("uso.jsonl.migrado-*")), [])
        self.assertFalse(bk.exists())

        # Caso 2: item idêntico junto com item novo
        o_mix = self._criar_origem("orig-id2", uso='{"a":1}\n', licoes="# L\n- 2026-12-01 | x | l | [pendente]\n")
        d_mix = self.st / "dest-id2"
        d_mix.mkdir(parents=True)
        (d_mix / "uso.jsonl").write_bytes(b'{"a":1}\n')
        bk_mix = Path(self._tmp) / "bk-id2"

        r3 = self.py("migrar_estado.py", "--origem", o_mix, "--destino", d_mix, "--backup", bk_mix)
        self.assertEqual(r3.returncode, 0, r3.stderr)
        self.assertEqual(len(list(bk_mix.iterdir())), 1)
        with open(d_mix / "uso.jsonl", "a", encoding="utf-8", newline="\n") as h:
            h.write('{"c":3}\n')
        r4 = self.py("migrar_estado.py", "--origem", o_mix, "--destino", d_mix, "--backup", bk_mix)
        self.assertEqual(r4.returncode, 0, r4.stderr)
        self.assertIn("nada a migrar", r4.stdout)
        self.assertEqual(list(d_mix.glob("uso.jsonl.migrado-*")), [])
        self.assertEqual(len(list(bk_mix.iterdir())), 1)

    def test_licoes_template_vazio_substituivel_e_nao_vazio_conflito(self):
        modelo_raw = (self.ref / "licoes.md").read_bytes()
        modelo_lf = modelo_raw.replace(b"\r\n", b"\n")
        modelo_crlf = modelo_lf.replace(b"\n", b"\r\n")
        fallback = b"# Li\xc3\xa7\xc3\xb5es pendentes\n"
        antigas = b"# Li\xc3\xa7\xc3\xb5es\n\n- 2026-12-01 | agy | li\xc3\xa7\xc3\xa3o antiga | [pendente]\n"

        for idx, tmpl in enumerate([modelo_raw, modelo_lf, modelo_crlf, fallback]):
            origem = self._criar_origem(f"orig-tmpl-{idx}", licoes=antigas)
            dest = self.st / f"dest-tmpl-{idx}"
            dest.mkdir(parents=True)
            (dest / "licoes.md").write_bytes(tmpl)
            bk = Path(self._tmp) / f"bk-tmpl-{idx}"

            r = self.py("migrar_estado.py", "--origem", origem, "--destino", dest, "--backup", bk)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual((dest / "licoes.md").read_bytes(), antigas)
            self.assertEqual(list(dest.glob("licoes.md.migrado-*")), [])
            self.assertEqual([p for p in dest.glob("*.tmp") if p.is_file()], [])
            self.assertTrue(any((p / "destino" / "licoes.md").read_bytes() == tmpl for p in bk.iterdir()))

            r_again = self.py("migrar_estado.py", "--origem", origem, "--destino", dest, "--backup", bk)
            self.assertEqual(r_again.returncode, 0, r_again.stderr)
            self.assertIn("nada a migrar", r_again.stdout)

        # Se licoes.md no destino tiver qualquer conteúdo extra, vira conflito e NÃO sobrescreve
        origem_c = self._criar_origem("orig-tmpl-conflito", licoes=antigas)
        dest_c = self.st / "dest-tmpl-conflito"
        dest_c.mkdir(parents=True)
        com_licao = modelo_lf + b"- 2026-12-21 | agy | nova | [pendente]\n"
        (dest_c / "licoes.md").write_bytes(com_licao)
        bk_c = Path(self._tmp) / "bk-tmpl-conflito"

        r_c = self.py("migrar_estado.py", "--origem", origem_c, "--destino", dest_c, "--backup", bk_c)
        self.assertEqual(r_c.returncode, 0, r_c.stderr)
        self.assertEqual((dest_c / "licoes.md").read_bytes(), com_licao)
        migrados = list(dest_c.glob("licoes.md.migrado-*"))
        self.assertEqual(len(migrados), 1)
        self.assertEqual(migrados[0].read_bytes(), antigas)

    def test_conflito_paralelo_duas_origens_sem_perda(self):
        o1 = self._criar_origem("orig-par1", uso='{"p":1}\n', projetos={"a.json": '{"a":1}'})
        o2 = self._criar_origem("orig-par2", uso='{"p":2}\n', projetos={"b.json": '{"b":2}'})
        dest = self.st / "dest-par"
        (dest / "projetos").mkdir(parents=True)
        (dest / "uso.jsonl").write_text('{"base":0}\n', encoding="utf-8")
        (dest / "projetos" / "base.json").write_text('{"base":0}', encoding="utf-8")
        bk = Path(self._tmp) / "bk-par"

        p1 = self.popen("migrar_estado.py", "--origem", o1, "--destino", dest, "--backup", bk)
        p2 = self.popen("migrar_estado.py", "--origem", o2, "--destino", dest, "--backup", bk)
        out1, err1 = p1.communicate(timeout=120)
        out2, err2 = p2.communicate(timeout=120)
        self.assertEqual(p1.returncode, 0, err1.decode("utf-8", "replace"))
        self.assertEqual(p2.returncode, 0, err2.decode("utf-8", "replace"))

        self.assertEqual((dest / "uso.jsonl").read_text(encoding="utf-8"), '{"base":0}\n')
        usos = sorted(p.read_text(encoding="utf-8") for p in dest.glob("uso.jsonl.migrado-*"))
        self.assertEqual(usos, ['{"p":1}\n', '{"p":2}\n'])
        arqs = sorted(f.name for f in (dest / "projetos").iterdir())
        self.assertEqual(arqs, ["a.json", "b.json", "base.json"])
        marca = json.loads((dest / ".migrado.json").read_text(encoding="utf-8"))
        self.assertEqual(len(marca["itens"].get("uso.jsonl", [])), 2)
        self.assertEqual([p for p in dest.glob("*.tmp") if p.is_file()], [])

    def test_mescla_arquivo_a_arquivo_com_conflito_pontual(self):
        """Item 5: só o arquivo em conflito vira NOME.migrado-TS ao lado; o resto entra; resumo lista o conflito."""
        origem = self._criar_origem("orig-mescla", projetos={"novo.json": '{"n":1}', "igual.json": '{"i":1}',
                                                              "briga.json": '{"antigo":1}'})
        (origem / "propostas").mkdir()
        (origem / "propostas" / "x.md").write_text("antiga", encoding="utf-8")
        dest = self.st / "dest-mescla"
        (dest / "projetos").mkdir(parents=True)
        (dest / "propostas").mkdir()
        (dest / "projetos" / "igual.json").write_text('{"i":1}', encoding="utf-8")
        (dest / "projetos" / "briga.json").write_text('{"novo":2}', encoding="utf-8")
        (dest / "propostas" / "x.md").write_text("nova", encoding="utf-8")
        r = self.py("migrar_estado.py", "--origem", origem, "--destino", dest, "--backup", Path(self._tmp) / "bk-mescla")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((dest / "projetos" / "novo.json").read_text(encoding="utf-8"), '{"n":1}')
        self.assertEqual((dest / "projetos" / "briga.json").read_text(encoding="utf-8"), '{"novo":2}')
        c = list((dest / "projetos").glob("briga.json.migrado-*"))
        self.assertEqual(len(c), 1)
        self.assertEqual(c[0].read_text(encoding="utf-8"), '{"antigo":1}')
        self.assertEqual(list((dest / "projetos").glob("igual.json.migrado-*")), [])
        self.assertEqual(len(list((dest / "propostas").glob("x.md.migrado-*"))), 1)
        self.assertEqual(list(dest.glob("projetos.migrado-*")) + list(dest.glob("propostas.migrado-*")), [])
        self.assertIn("RESUMO: 2 arquivo(s) em conflito", r.stdout)
        self.assertIn("briga.json", r.stdout)


if __name__ == "__main__":
    unittest.main()
