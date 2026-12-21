"""Migra o estado antigo (dentro de references/ da skill) para a pasta de estado separada (v1.15).

  python migrar_estado.py [--origem DIR] [--destino DIR] [--backup DIR] [--seco]

--origem   references/ da instalação antiga (padrão: ~/.claude/skills/parceria-gemini/references)
--destino  pasta de estado (padrão: AGY_STATE_DIR ou ~/.claude/state/parceria-gemini)
--backup   onde guardar o backup (padrão: ~/.claude/skill-backups); nunca dentro da origem, do destino ou de skills/
--seco     só mostra o que faria

Garantias: nunca apaga nem altera a origem (só copia); antes de copiar faz backup da origem e do destino; nunca
sobrescreve arquivo do destino (conflito vira cópia NOME.migrado-DATA ao lado); idempotente (marcador .migrado.json;
rodar de novo não duplica nada). O Doc ID achado no SKILL.md antigo vai para config.json ("doc_id"), se ainda não houver.
Saídas: 0 ok (ou nada a migrar), 64 uso inválido, 66 origem ausente.
"""
import datetime, json, os, re, shutil, sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ITENS = ["uso.jsonl", "licoes.md", ".estado.json", "projetos", "propostas"]
MARCA = ".migrado.json"


def padrao_destino():
    v = os.environ.get("AGY_STATE_DIR", "").strip()
    return Path(v) if v else Path.home() / ".claude" / "state" / "parceria-gemini"


def dentro(a, b):
    try:
        a.resolve().relative_to(b.resolve())
        return True
    except ValueError:
        return False


def main(argv):
    origem = Path.home() / ".claude" / "skills" / "parceria-gemini" / "references"
    destino, backup, seco = padrao_destino(), Path.home() / ".claude" / "skill-backups", False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--origem", "--destino", "--backup"):
            if i + 1 >= len(argv) or not argv[i + 1]:
                print(f"falta valor para {a}", file=sys.stderr)
                return 64
            v = Path(argv[i + 1])
            if a == "--origem":
                origem = v
            elif a == "--destino":
                destino = v
            else:
                backup = v
            i += 2
        elif a == "--seco":
            seco, i = True, i + 1
        elif a in ("--help", "-h"):
            print(__doc__.strip())
            return 0
        else:
            print(f"opção desconhecida: {a}", file=sys.stderr)
            return 64
    if not origem.is_dir():
        print(f"origem não encontrada: {origem} (nada a migrar)", file=sys.stderr)
        return 66
    if origem.resolve() == destino.resolve() or dentro(destino, origem) or dentro(origem, destino):
        print("erro: origem e destino não podem coincidir nem conter um ao outro", file=sys.stderr)
        return 64
    if dentro(backup, origem) or dentro(backup, destino) or "skills" in [p.lower() for p in backup.resolve().parts]:
        print(f"erro: o backup não pode ficar dentro da origem, do destino nem de skills/: {backup}", file=sys.stderr)
        return 64
    marca = destino / MARCA
    feitos = {}
    if marca.exists():
        try:
            feitos = json.loads(marca.read_text(encoding="utf-8")).get("itens", {})
        except Exception:
            feitos = {}
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    plano = []  # (item, ação, destino_final)
    for nome in ITENS:
        src = origem / nome
        if not src.exists() or str(origem.resolve() / nome) in feitos.get(nome, []):
            continue
        dst = destino / nome
        if not dst.exists():
            plano.append((nome, "copiar", dst))
        elif src.is_file() and dst.is_file() and src.read_bytes() == dst.read_bytes():
            continue
        else:
            plano.append((nome, "conflito", destino / f"{nome}.migrado-{ts}"))
    doc = ""
    skill_md = origem.parent / "SKILL.md"
    if skill_md.exists():
        m = re.search(r"docs\.google\.com/document/d/([A-Za-z0-9_-]{6,})", skill_md.read_text(encoding="utf-8", errors="replace"))
        if m and m.group(1) != "SEU_DOC_ID":
            doc = m.group(1)
    cfg_f = destino / "config.json"
    try:
        cfg = json.loads(cfg_f.read_text(encoding="utf-8")) if cfg_f.exists() else {}
        cfg = cfg if isinstance(cfg, dict) else {}
    except Exception:
        cfg = None  # config.json inválido: não mexe
    grava_doc = bool(doc) and cfg is not None and not cfg.get("doc_id")
    if not plano and not grava_doc:
        print(f"nada a migrar (origem {origem} -> destino {destino})")
        return 0
    for nome, acao, dst in plano:
        print(f"{acao}: {origem / nome} -> {dst}")
    if grava_doc:
        print(f"config: doc_id do SKILL.md antigo -> {cfg_f} (valor não exibido)")
    if seco:
        print("seco: nada gravado")
        return 0
    bk = backup / f"parceria-gemini-estado-{ts}"
    n = 0
    while bk.exists():
        n += 1
        bk = backup / f"parceria-gemini-estado-{ts}-{n}"
    bk.mkdir(parents=True)
    for nome in ITENS:
        src = origem / nome
        if src.is_dir():
            shutil.copytree(src, bk / "origem" / nome)
        elif src.is_file():
            (bk / "origem").mkdir(exist_ok=True)
            shutil.copy2(src, bk / "origem" / nome)
    if destino.exists():
        shutil.copytree(destino, bk / "destino", ignore=shutil.ignore_patterns(".tmp"))
    destino.mkdir(parents=True, exist_ok=True)
    for nome, _acao, dst in plano:
        src = origem / nome
        if src.is_dir():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(src, dst)
        feitos.setdefault(nome, []).append(str(origem.resolve() / nome))
    if grava_doc:
        cfg["doc_id"] = doc
        tmp = cfg_f.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, cfg_f)
    marca.write_text(json.dumps({"quando": ts, "origem": str(origem.resolve()), "itens": feitos}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"migrado para {destino} (backup: {bk}); a origem não foi alterada.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
