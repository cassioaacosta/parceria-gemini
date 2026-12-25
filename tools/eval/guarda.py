"""Hook PreToolUse da avaliação: só deixa passar o que fica dentro da pasta da execução.

Uso (feito por rodar.py): python guarda.py BASE LOG. Lê o evento no stdin e responde allow/deny; se falhar, o modo dontAsk nega.
É uma trava contra acidentes do modelo, não um isolamento de sistema operacional (ver README).
"""
import json, os, re, sys
from pathlib import Path

PROGRAMAS = set("""bash sh cat ls head tail sed grep egrep rg awk find wc diff cmp git python python3 echo printf mkdir cp mv rm touch
test [ [[ true false : cd pwd export sort uniq tr cut tee sleep wait date basename dirname cygpath which command type source . read set unset
agy stat file env timeout time exit local return shift trap declare for do done if then else elif fi while until case esac in function { } ! jobs
nl od xxd md5sum sha256sum realpath readlink less column seq expr let""".split())
GIT_PROIBIDO = {"push", "clone", "fetch", "pull", "remote", "submodule", "credential"}
PALAVRAS = re.compile(r"AGY_BIN\s*=|AGY_STATE_DIR\s*=|PGW_|BASH_ENV|(?:^|[\s;&(])HOME=|USERPROFILE|HOMEPATH|expanduser|Path\.home|ANTHROPIC_|CLAUDE_CODE_"
                      r"|credentials\.json|--dangerously-skip-permissions|\b(?:urllib|socket|requests|http\.client|ctypes|winreg)\b|rmtree", re.I)
CAMINHO = re.compile(r"(?<![\w/:.\\])(?:[A-Za-z]:[\\/]|//?[A-Za-z]/|/(?:proc|cygdrive|home|etc|mnt|root|Users)\b|~)[^\s\"'`;|&<>()]*")
SOBE = re.compile(r"[^\s\"'`;|&<>()=]*\.\.(?:[\\/][^\s\"'`;|&<>()]*)?")


def nativo(p):
    m = re.match(r"^//?([A-Za-z])(/.*)?$", p)
    return f"{m.group(1)}:{m.group(2) or '/'}" if m and os.name == "nt" else p


def dentro(p, base, cwd="."):
    if os.name != "nt" and re.match(r"[A-Za-z]:[\\/]", str(p)):  # no Linux, C:/x pareceria relativo
        return False
    p = Path(nativo(str(p)))
    p = p if p.is_absolute() else Path(cwd) / p
    try:
        a, b = os.path.normcase(os.path.realpath(p)), os.path.normcase(os.path.realpath(base))
    except (OSError, ValueError):
        return False
    return a == b or a.startswith(b.rstrip("\\/") + os.sep)


def sem_textos(cmd):
    """Tira heredocs, comentários e o miolo das aspas: sobra o esqueleto para achar os nomes de programa."""
    cmd = re.sub(r"<<-?\s*(['\"]?)(\w+)\1(.*?)\n(.*?)^\s*\2\s*$", r"\3\n", cmd, flags=re.S | re.M)
    cmd = re.sub(r"\\.", "_", cmd)
    cmd = re.sub(r"'[^']*'", "_", cmd)
    cmd = re.sub(r'"((?:[^"$]|\$(?!\())*)"', "_", cmd)
    return re.sub(r"(^|\s)#[^\n]*", r"\1", cmd)


def motivo_bash(cmd, base, cwd):
    """'' se o comando pode rodar; senão, o motivo da recusa."""
    m = PALAVRAS.search(cmd)
    if m:
        return f"termo não permitido neste ambiente: {m.group(0)}"
    casa = Path(base) / "home"
    for c in CAMINHO.findall(cmd):
        alvo = str(casa) + c[1:] if c.startswith("~") else c
        if not dentro(alvo, base, cwd):
            return f"caminho fora da área de trabalho: {c}"
    for c in SOBE.findall(cmd):
        if c.strip(".") != c and re.search(r"(^|[\\/])\.\.($|[\\/])", c) and not c.startswith("$") and not dentro(c, base, cwd):
            return f"caminho fora da área de trabalho: {c}"
    esq = sem_textos(cmd)
    esq = re.sub(r"\$\(\(.*?\)\)|\$\{[^}]*\}", "_", esq)
    for parte in re.split(r"\|\||&&|[;|\n&]|\$\(|`|(?<!\$)\(", re.sub(r"\d*[<>]+&?\d*-?", " ", esq)):
        pal = parte.replace(")", " ").split()
        while pal and (re.match(r"^\w+(\[\w*\])?\+?=", pal[0]) or pal[0] in ("then", "do", "else", "if", "while", "until", "!", "{", "time", "command", "elif")):
            pal.pop(0)
        if not pal:
            continue
        if pal[0].startswith("-"):  # command -v X
            continue
        prog = re.sub(r"\.exe$", "", pal[0].replace("\\", "/").rsplit("/", 1)[-1])
        if prog == "for" or prog == "case" or prog == "_" or prog.startswith("$"):
            continue
        if prog.endswith((".sh", ".py")) or prog in PROGRAMAS:
            if prog == "git" and any(a in GIT_PROIBIDO or a in ("--global", "--system") for a in pal[1:]):
                return "git só local"
            continue
        if re.fullmatch(r"[\w.*?-]+", prog) and re.search(r"\bcase\b", esq):
            continue
        return f"programa não disponível: {prog}"
    return ""


def decidir(ev, base):
    nome, ent, cwd = ev.get("tool_name", ""), ev.get("tool_input") or {}, ev.get("cwd") or "."
    if nome == "Bash":
        return motivo_bash(ent.get("command", ""), base, cwd)
    if nome in ("Read", "Edit", "Write", "NotebookEdit", "Glob", "Grep"):
        p = ent.get("file_path") or ent.get("path") or ent.get("notebook_path") or cwd
        if not dentro(p, base, cwd):
            return "arquivo fora da área de trabalho"
        txt = ent.get("content") or ent.get("new_string") or ""
        if str(p).lower().endswith((".py", ".sh")):
            m = PALAVRAS.search(txt)
            if m:
                return f"termo não permitido neste ambiente: {m.group(0)}"
        return ""
    if nome in ("Skill", "TodoWrite", "TaskOutput", "BashOutput", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "TaskStop"):
        return ""
    return "ferramenta indisponível nesta sessão"


def main():
    base, log = sys.argv[1:3]
    ev = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    motivo = decidir(ev, base)
    if motivo:
        with open(log, "a", encoding="utf-8") as h:
            h.write(json.dumps({"ferramenta": ev.get("tool_name"), "entrada": ev.get("tool_input"), "motivo": motivo}, ensure_ascii=False) + "\n")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny" if motivo else "allow",
                                             "permissionDecisionReason": motivo or "ok"}}))


if __name__ == "__main__":
    main()
