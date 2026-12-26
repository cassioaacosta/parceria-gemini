"""v1.21.0: planilha com dado pessoal reconhecida pelo cabeçalho; JSON puro sem lição de cabeçalho. Todos os valores são inventados."""
import json, sys, tempfile, unittest
from pathlib import Path

from base import CopiaSkill, SKILL

sys.path.insert(0, str(SKILL / "references"))
import preflight  # noqa: E402

FICHA = "paciente;data_nascimento;cid\nMaria Souza;12/03/1961;B20\n"
COPIA = "paciente;nascimento;idade;cid\nP01;03/1961;60-69;B20\nP02;1975;50-59;E11\n"


class Planilha(CopiaSkill):
    def conferir(self, nome, texto, *mais, enc="utf-8"):
        p = Path(self._tmp) / nome
        p.write_bytes(texto.encode(enc))
        return self.py("preflight.py", p, *(mais or ("--dados-pessoais",)))

    def test_acusa(self):
        for t in (FICHA, FICHA.replace(";", ","), FICHA.replace(";", "\t"), '"Paciente";"Data de Nascimento"\n"Maria Souza";"12/03/1961"\n',
                  "nome;idade\nMaria Souza;64\n", "NOME COMPLETO,IDADE\nmaria souza,64\n", "id;Nome do Paciente\n1;Maria\n", "nome\nMaria Souza\n",
                  "id;data-nascimento\n1;1961-03-12\n", "id;DataNascimento\n1;12 de março de 1961\n", "id;prontuário\n1;4589\n", "id;nº prontuário\n1;4589\n",
                  "id;cartao_sus\n1;700 0012 3456 7890\n", "id;Cartão SUS\n1;700001234567890\n", "id;CNS\n1;700001234567890\n", "id;rg\n1;1234567\n", "id;cpf\n1;52998224725\n",
                  "id;telefone\n1;5550-0101\n", "id;e-mail\n1;maria@clinica.med.br\n", "id;Endereço\n1;Rua das Flores, 10\n", '"nome";"obs"\n"Souza, Maria";"x"\n',
                  "sep=;\n" + FICHA, "Relatório de atendimentos\n\n" + FICHA, "Pacientes\n" + FICHA, "Pacientes\n" + FICHA.replace(";", ","), "Pacientes\nSouza, Maria\n", "id;nome da me\n1;Rita Melo\n", "\ufeff" + FICHA, COPIA + "Maria Souza;03/1961;60-69;B20\n"):
            with self.subTest(t):
                r = self.conferir("a.csv", t)
                self.assertEqual(r.returncode, 67, r.stderr)
                self.assertIn("coluna de identificação", r.stderr)
                self.assertNotIn("Souza", r.stderr)

    def test_acusa_titulos_compostos(self):
        for t in ("nome_mae;cid\nMaria Souza;B20\n", "nome civil;cid\nMaria Souza;B20\n", "Paciente (nome completo);cid\nMaria Souza;B20\n",
                  "CPF (somente números);cid\n52998224725;B20\n", "Nascimento (dd/mm/aaaa);cid\n12/03/1961;B20\n", "id;telefone 1\n1;5550-0101\n",
                  "id;telefone_contato\n1;5550-0101\n", "id;nascimento\n1;12/mar/1961\n", "Unidade;UBS Centro\n" + FICHA,
                  "Unidade;UBS Centro\nnome;nascimento\nMaria Souza;12/03/1961\n"):
            with self.subTest(t):
                self.assertEqual(self.conferir("a.csv", t).returncode, 67)

    def test_dicionario_de_dados_passa(self):
        for t in ("campo;descricao\nnome;Nome do paciente\ncpf;CPF do paciente\n", "nome (arquivo);linhas\nfoto da festa;3\n"):
            with self.subTest(t):
                self.assertEqual(self.conferir("a.csv", t).returncode, 0)

    def test_acusa_csv_ansi_do_excel_e_utf16(self):
        for enc in ("cp1252", "utf-16"):
            self.assertEqual(self.conferir("a.csv", "id;prontuário;endereço\n1;4589;Rua São João, 10\n", enc=enc).returncode, 67)

    def test_texto_com_cabecalho_claro(self):
        self.assertEqual(self.conferir("a.txt", FICHA).returncode, 67)
        self.assertEqual(self.conferir("a.tsv", FICHA.replace(";", "\t")).returncode, 67)

    def test_copia_anonimizada_passa(self):
        for t in (COPIA, COPIA.replace(";", ","), "paciente;telefone;nome\nP01;;\nP02;;removido\n", "paciente;nascimento\nPaciente 1;mar/1961\n", "paciente;prontuario\nP001;P001\n",
                  "paciente,semana\n1,2\n2,4\n", "Pacientes\n" + COPIA, "Pacientes\n" + COPIA.replace(";", ",")):
            with self.subTest(t):
                r = self.conferir("a.csv", t)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("saída 0 não aprova", r.stderr)

    def test_sem_alarme_falso(self):
        for nome, t in (("a.csv", "produto;preco;estoque\nCaneta azul;2,50;10\n"), ("a.csv", "nome;preco\nCaneta azul;2,50\n"), ("a.csv", "estudo,ano,n\nSilva 2020,2020,120\n"),
                        ("a.csv", "nome;cpf\n"), ("a.csv", ""), ("a.csv", "endereco;porta\nhttp://a.local;80\n10.0.0.1;22\n"), ("a.csv", "nome;tipo\ncalc.py;arquivo\nuser_id;int\n"),
                        ("a.py", "nome, idade = ler()\nprint(nome, idade)\n"), ("a.py", "import nome, email\nimport os, sys\n"), ("a.js", "const nome = 1;\nconst cpf = lerCpf(x);\n"),
                        ("a.md", "Paciente, segue o resumo\nOlá, tudo bem\n"), ("a.md", "# Planilha\nUse as colunas nome;cpf;telefone\n"), ("a.sql", "INSERT INTO t (nome, cpf)\nVALUES (?, ?);\n"),
                        ("a.md", "nome;cpf\n\nO cabeçalho acima é só um exemplo.\n")):
            with self.subTest(nome=nome, t=t):
                r = self.conferir(nome, t)
                self.assertEqual(r.returncode, 0, r.stderr)

    def test_no_wrapper_so_avisa(self):
        """-f e pasta: aviso com o nome do arquivo e saída 0."""
        ped = Path(self._tmp) / "ped.md"
        ped.write_text("[CLAUDE→GEMINI] x\n", encoding="utf-8")
        pasta = Path(self._tmp) / "pasta"
        pasta.mkdir()
        (pasta / "fichas.csv").write_text(FICHA, encoding="utf-8")
        for op in (("--file", pasta / "fichas.csv"), ("--dir", pasta)):
            r = self.py("preflight.py", ped, "--montado", *op)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertRegex(r.stderr, "AVISO: possível dado pessoal")
            self.assertIn("fichas.csv", r.stderr)
            self.assertIn("coluna de identificação", r.stderr)
        (pasta / "fichas.csv").write_text(COPIA, encoding="utf-8")
        self.assertNotIn("dado pessoal", self.py("preflight.py", ped, "--montado", "--dir", pasta).stderr)

    def test_aspas_abertas_e_arquivo_grande(self):
        self.assertTrue(preflight.planilha_pessoal('nome;obs\n"x;"aberta\n' + "P01;ok\n" * 50000 + "Maria Souza;ok\n", True))
        self.assertTrue(preflight.planilha_pessoal("nome;obs\nP01;" + "x" * 200000 + "\nMaria Souza;ok\n", True))
        self.assertTrue(preflight.planilha_pessoal("nome;obs\nMaria Souza;" + "x" * 200000 + "\n", True))


class JsonPuro(CopiaSkill):
    def problema(self, resposta):
        d = Path(tempfile.mkdtemp(dir=self._tmp))
        (d / "j").write_text(json.dumps({"status": "SUCCESS", "response": resposta, "conversation_id": "c-1"}), encoding="utf-8")
        (d / "e").write_text("", encoding="utf-8")
        r = self.py("registrar.py", d / "j", d / "e", d / "o", "gemini-4-neon-high", "240", "", "1", "0", "10", "0", "")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_json_puro_sem_licao(self):
        for t in ('{"a": 1}', '[{"a": 1}]', "[1, 2]", "[]", "[true, false]", '```\n{"a": 1}\n```', '```JSON\n{"a": 1}\n```', '```json\n{"a": 1}\n```'):
            self.assertIn("problema=-", self.problema(t), t)
        for t in ("Aqui está: x", "[nota] texto solto", "[1] Fonte: x", "{nota} x", '{"a": 1}\n\nCONFIANÇA: Alta'):
            self.assertIn("sem o cabeçalho", self.problema(t), t)


if __name__ == "__main__":
    unittest.main()
