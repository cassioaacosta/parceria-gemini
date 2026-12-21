"""Pós-processa uma chamada do agy feita por agy_call.sh: extrai a resposta, registra o uso e detecta problemas.

Args: JSON ERR SAIDA MODELO TIMEOUT PROJETO SEGUNDOS EXIT CHARS_PEDIDO [NOVO] [SESSAO_CLAUDE]
Grava: SAIDA (texto da resposta), references/uso.jsonl (1 linha por uso) e, se houver problema, uma lição [auto] em licoes.md.
Exit 0 se a resposta veio com sucesso, 3 em recusa, 1 caso contrário.
"""
import datetime, json, os, re, sys
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pathlib import Path
import projetos

REF = Path(os.environ.get("AGY_REF_ORIG") or Path(__file__).resolve().parent)
RECUSA = re.compile(r"(sou (uma|um) (ia|modelo)|além das minhas capacidades|não posso ajudar com isso|I can['’]?t help(?!\s+but\b)|I can['’]?t assist|I cannot assist|I['’]?m unable to help|não consigo ajudar com isso)", re.I)
VAZIO_LICAO = {"", "-", "—", "nenhuma", "nenhum", "omitida", "omitido", "n/a", "na", "sem lição"}


def extrair_licao(texto):
    sem_codigo = re.sub(r"```.*?```", "", texto, flags=re.S)
    m_conf = list(re.finditer(r"^\**\s*CONFIANÇA\b", sem_codigo, re.M | re.I))
    if m_conf:
        cauda = sem_codigo[m_conf[-1].start():]
    else:
        m_sep = list(re.finditer(r"^---\s*$", sem_codigo, re.M))
        cauda = sem_codigo[m_sep[-1].end():] if m_sep else sem_codigo[-600:]
    achados = list(re.finditer(r"^\**LIÇÃO:?\**:?\s*(.+)$", cauda, re.M))
    if not achados:
        return None
    valor = achados[-1].group(1).strip()
    if valor.startswith("[") and valor.endswith("]"):
        return None
    norm = valor.rstrip(".;:").strip().lower()
    return None if norm in VAZIO_LICAO else projetos.limpar(valor)


def ler(p):
    try:
        return Path(p).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def main():
    fjson, ferr, saida, modelo, tempo, projeto, seg, cod, chars = sys.argv[1:10]
    novo = sys.argv[10] if len(sys.argv) > 10 else "0"
    sessao = sys.argv[11] if len(sys.argv) > 11 else ""
    out, err, cod = ler(fjson), ler(ferr), int(cod)
    resposta, conv, status, usage = "", None, "ERRO", None
    try:
        d = json.loads(out)
        if isinstance(d, dict):
            resposta = d.get("response") or ""
            if not isinstance(resposta, str):
                resposta = json.dumps(resposta, ensure_ascii=False)
            conv = d.get("conversation_id")
            status = d.get("status") or "?"
            if isinstance(d.get("usage"), dict):
                usage = {k: v for k, v in d["usage"].items() if isinstance(v, int) and not isinstance(v, bool)} or None
        else:
            resposta = out
    except Exception:
        resposta = out

    falhou = status != "SUCCESS" or not resposta.strip()
    err_l = err.lower()
    tudo_falha = (err + out).lower() if falhou else err_l
    recusa = False
    if falhou and "no output produced" in tudo_falha and "permission" in tudo_falha:
        problema = "headless negou uma ferramenta por permissão (sem output): colar no prompt o que o Gemini precisa."
    elif "conflicts with --effort" in tudo_falha:
        problema = "modelo com sufixo de esforço conflita com --effort."
    elif cod in (124, 137) or status.upper() == "TIMEOUT" or "timed out" in err_l:
        problema = f"tempo esgotado ({tempo}s) com {modelo}: aumentar --timeout ou dividir a tarefa."
    elif falhou:
        problema = f"falha (status={status}, exit={cod}): {err.strip()[:160]}"
    elif RECUSA.search(resposta[:400]) and ("[GEMINI→CLAUDE]" not in resposta[:200] or len(resposta.strip()) < 500):
        recusa = True
        problema = f"{modelo} recusou o pedido; tentar gemini-4-carbon-high."
    elif "[GEMINI→CLAUDE]" not in resposta[:200]:
        problema = "resposta sem o cabeçalho [GEMINI→CLAUDE]: reforçar o FORMATO no pedido."
    else:
        problema = None

    Path(saida).write_text(resposta, encoding="utf-8")
    if problema:
        problema = projetos.limpar(problema) or "erro não detalhado"
    reg = {"quando": datetime.datetime.now().isoformat(timespec="seconds"), "projeto": projeto,
           "modelo": modelo, "nivel": os.environ.get("AGY_REG_NIVEL", ""),
           "modo": os.environ.get("AGY_REG_MODO", ""), "editar": os.environ.get("AGY_REG_EDITAR", ""),
           "segundos": int(seg), "status": status, "exit": cod,
           "conversation_id": conv, "chars_pedido": int(chars or 0), "chars_resposta": len(resposta),
           "problema": problema, "usage": usage}
    with open(REF / "uso.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(reg, ensure_ascii=False) + "\n")
    if problema:
        hoje = datetime.date.today().strftime("%Y-%m-%d")
        marca = f"agy [auto:{projetos.slug(projeto)[:40]}]" if projeto else "agy [auto]"
        with open(REF / "licoes.md", "a", encoding="utf-8") as f:
            f.write(f"- {hoje} | {marca} | {problema} | [pendente]\n")
    if projeto:
        projetos.registrar_uso(projeto, novo == "1", sessao, reg)
    licao = extrair_licao(resposta)
    if licao:
        hoje = datetime.date.today().strftime("%Y-%m-%d")
        with open(REF / "licoes.md", "a", encoding="utf-8") as f:
            f.write(f"- {hoje} | gemini (agy) | {licao} | [pendente]\n")
        if projeto:
            projetos.anotar(projeto, f"- {hoje} | lição do Gemini | {licao}")
    print(f"status={status} segundos={seg} conversation_id={conv} problema={problema or '-'}")
    if recusa:
        return 3
    return 0 if status == "SUCCESS" and resposta.strip() else 1


if __name__ == "__main__":
    sys.exit(main())
