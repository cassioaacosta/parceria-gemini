"""Projetos unificados: uma thread do agy por PROJETO + feedbacks do projeto (espelho da regra "uma thread por PROJETO" da skill do chat).

  python projetos.py conv NOME              -> imprime o conversation_id a retomar (vazio se não houver ou se passou de 15 trocas)
  python projetos.py registrar NOME NOVO [SESSAO_CLAUDE]   -> chamado pelo agy_call.sh: lê a última linha de uso.jsonl e atualiza projetos/NOME.json
  python projetos.py feedback NOME "texto"  -> registra feedback do usuário/Claude no projeto e como lição pendente
  python projetos.py contexto NOME          -> cápsula compacta (estado + resumo + 5 últimos feedbacks, ~400 tokens): leia isto, não o .md inteiro
  python projetos.py resumir NOME "texto"|- -> substitui o resumo do projeto (máx. 1200 caracteres; "-" lê do stdin)
  python projetos.py rotacionada NOME      -> imprime 1 se a thread do projeto chegou ao limite de trocas e será rotacionada (senão, vazio)
  python projetos.py inicio NOME [--linhas] -> uma chamada só p/ o agy_call.sh: JSON {"conv","rotacionada","capsula"} (--linhas: linha 1 conv, linha 2 1/vazio, resto cápsula)
  python projetos.py listar                 -> resumo de todos os projetos
Arquivos: references/projetos/NOME.json (estado) e references/projetos/NOME.md (histórico de feedbacks e lições).
"""
import datetime, json, os, re, sys
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

REF = Path(os.environ.get("AGY_REF_ORIG") or Path(__file__).resolve().parent)
DIR = REF / "projetos"
LIMITE = 15  # trocas por thread antes de rotacionar: abre thread limpa com a cápsula (o Claude reescreve o RESUMO antes)
CONV_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*$")


def slug(n):
    return re.sub(r"[^\w-]+", "-", n.strip().lower()).strip("-") or "geral"


def validar_conv(v):
    if not isinstance(v, str):
        return None
    v = v.strip()
    return v if CONV_RE.match(v) else None


def _padrao(n):
    return {"nome": n, "conversation_id": None, "trocas": 0, "threads": 0, "usos": 0, "problemas": 0, "sessoes_claude": []}


def _neut_fim(txt):
    linhas = []
    for l in txt.splitlines():
        if l.strip() == "=== FIM DO CONTEXTO ===":
            linhas.append("--- FIM DO CONTEXTO ---")
        else:
            linhas.append(l.replace("=== FIM DO CONTEXTO ===", "--- FIM DO CONTEXTO ---"))
    return "\n".join(linhas)


def limpar(txt, max_len=200):
    """Neutraliza texto vindo do Gemini/stderr antes de virar linha de licoes.md ou de projetos/NOME.md (dados, não instruções)."""
    t = re.sub(r"[\r\n\t]+", " ", str(txt))
    t = t.replace("|", "/")
    t = re.sub(r"\[(pendente|aplicada|descartada)\]", r"(\1)", t, flags=re.I)
    t = re.sub(r"\[(pendente|aplicada|descartada)", r"(\1", t, flags=re.I)
    t = t.replace("===", "-")
    t = re.sub(r"\s+", " ", t).strip()
    t = t.lstrip("# ").strip()
    return t[:max_len]


def carregar(n):
    f = DIR / f"{slug(n)}.json"
    if not f.exists():
        return _padrao(n)
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            raise ValueError("não é objeto JSON")
    except Exception as e:
        ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        dest = DIR / f"{slug(n)}.corrompido-{ts}.json"
        try:
            os.replace(f, dest)
        except Exception:
            pass
        print(f"AVISO: projeto {n} corrompido ({e}); renomeado para {dest.name} e reiniciado.", file=sys.stderr)
        return _padrao(n)
    base = _padrao(n)
    base.update(d)
    base["conversation_id"] = validar_conv(base.get("conversation_id"))
    for k in ("trocas", "threads", "usos", "problemas"):
        if not isinstance(base.get(k), int) or isinstance(base.get(k), bool):
            base[k] = 0
    if not isinstance(base.get("sessoes_claude"), list):
        base["sessoes_claude"] = []
    return base


def salvar(n, d):
    DIR.mkdir(exist_ok=True)
    d["conversation_id"] = validar_conv(d.get("conversation_id"))
    destino = DIR / f"{slug(n)}.json"
    tmp = DIR / f".{slug(n)}.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, destino)


def anotar(n, linha):
    DIR.mkdir(exist_ok=True)
    f = DIR / f"{slug(n)}.md"
    if not f.exists():
        f.write_text(f"# Projeto {n}: feedbacks e lições\n\n", encoding="utf-8")
    with open(f, "a", encoding="utf-8") as h:
        h.write(linha + "\n")


MAXRES = 1200


def _chave_fb(linha):
    m = re.match(r"^- (?:\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})\s*\|\s*(.*)$", linha)
    return (m.group(1) if m else linha).strip().lower()


def capsula(n):
    d = carregar(n)
    r = DIR / f"{slug(n)}.resumo.md"
    m = DIR / f"{slug(n)}.md"
    todos_fb = [_neut_fim(l) for l in (m.read_text(encoding="utf-8", errors="replace").splitlines() if m.exists() else [])
                if l.startswith("- ") and "| sessão Claude Code " not in l]
    vistos, fb = set(), []
    for l in reversed(todos_fb):
        ch = _chave_fb(l)
        if ch in vistos:
            continue
        vistos.add(ch)
        fb.append(l)
        if len(fb) == 5:
            break
    fb.reverse()
    resumo = _neut_fim(r.read_text(encoding="utf-8", errors="replace").strip()) if r.exists() else ""
    if not resumo and not fb:
        return ""  # nada a injetar: cápsula vazia não é enviada ao agy
    return "\n".join([f"[PROJETO {d['nome']}] usos {d['usos']}, troca {d['trocas']}/{LIMITE}, thread agy {d['conversation_id'] or '-'}",
                      "RESUMO: " + (resumo or "(vazio)"),
                      "ÚLTIMOS FEEDBACKS:", *(fb or ["(nenhum)"])])


def registrar_uso(n, novo, sc, u):
    hoje = datetime.date.today().strftime("%Y-%m-%d")
    d = carregar(n)
    d["usos"] += 1
    if u.get("problema"):
        d["problemas"] += 1
        anotar(n, f"- {hoje} | problema [auto] | {u['problema']}")
    cid = validar_conv(u.get("conversation_id"))
    if cid:
        if novo or cid != d["conversation_id"]:
            d["threads"] += 1; d["trocas"] = 0
        d["conversation_id"] = cid; d["trocas"] += 1
    d.setdefault("sessoes_claude", [])
    if sc and sc not in d["sessoes_claude"]:
        d["sessoes_claude"].append(sc)
        anotar(n, f"- {hoje} | sessão Claude Code {sc} ligada à thread agy {d['conversation_id']}")
    d["ultimo"] = u["quando"]
    salvar(n, d)
    if d["trocas"] >= LIMITE:
        print(f"AVISO: projeto {n} chegou a {d['trocas']} trocas; reescreva o RESUMO (projetos.py resumir {n} \"...\") antes da próxima chamada: ela abrirá thread limpa com a cápsula.", file=sys.stderr)


def _uso():
    print("uso: python projetos.py {conv|rotacionada|contexto|inicio|registrar|feedback|resumir|listar} [args...]", file=sys.stderr)
    return 64


def main(a):
    if not a:
        return _uso()
    cmd = a[0]
    if cmd in ("conv", "rotacionada", "contexto", "inicio"):
        if len(a) < 2 or not a[1].strip():
            return _uso()
    elif cmd in ("registrar", "feedback", "resumir"):
        if len(a) < 3 or not a[1].strip():
            return _uso()
    elif cmd != "listar":
        return _uso()
    hoje = datetime.date.today().strftime("%Y-%m-%d")
    if cmd == "conv":
        d = carregar(a[1])
        print(d["conversation_id"] or "" if d["trocas"] < LIMITE else "")
    elif cmd == "registrar":
        n, novo = a[1], a[2] == "1"
        sc = a[3] if len(a) > 3 else ""
        u = json.loads((REF / "uso.jsonl").read_text(encoding="utf-8").strip().splitlines()[-1])
        registrar_uso(n, novo, sc, u)
    elif cmd == "rotacionada":
        d = carregar(a[1])
        print("1" if d["conversation_id"] and d["trocas"] >= LIMITE else "")
    elif cmd == "feedback":
        n, txt = a[1], limpar(" ".join(a[2:]).strip(), 400)
        if not txt:
            print("feedback vazio; nada registrado.", file=sys.stderr); return 1
        anotar(n, f"- {hoje} | feedback | {txt}")
        with open(REF / "licoes.md", "a", encoding="utf-8") as h:
            h.write(f"- {hoje} | feedback ({slug(n)}) | {txt} | [pendente]\n")
        print(f"feedback registrado em projetos/{slug(n)}.md e licoes.md")
    elif cmd == "contexto":
        print(capsula(a[1]))
    elif cmd == "inicio":
        d = carregar(a[1])
        conv = (d["conversation_id"] or "").strip() if d["trocas"] < LIMITE else ""
        rot = bool(d["conversation_id"] and d["trocas"] >= LIMITE)
        cap = capsula(a[1])
        if "--linhas" in a[2:]:
            sys.stdout.write(f"{conv}\n{'1' if rot else ''}\n{cap}")
        else:
            print(json.dumps({"conv": conv, "rotacionada": rot, "capsula": cap}, ensure_ascii=False))
    elif cmd == "resumir":
        bruto = sys.stdin.read() if a[2:] == ["-"] else " ".join(a[2:])
        txt = bruto.strip().replace("===", "-")
        if len(txt) > MAXRES:
            print(f"resumo com {len(txt)} caracteres; corte para {MAXRES}.", file=sys.stderr); return 1
        DIR.mkdir(exist_ok=True)
        (DIR / f"{slug(a[1])}.resumo.md").write_text(txt, encoding="utf-8")
        print("resumo salvo")
    elif cmd == "listar":
        for f in sorted(DIR.glob("*.json")) if DIR.exists() else []:
            if ".corrompido-" in f.name:
                continue
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                if not isinstance(d, dict):
                    continue
            except Exception:
                continue
            print(f"{d.get('nome', f.stem)}: {d.get('usos', 0)} usos, {d.get('threads', 0)} threads, troca {d.get('trocas', 0)}/{LIMITE}, {d.get('problemas', 0)} problemas, thread agy {validar_conv(d.get('conversation_id')) or '-'}, sessões Claude Code: {', '.join(d.get('sessoes_claude', [])) or '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
