"""Checagens antes de chamar o agy (só stdlib): segredos no pedido, arquivos sensíveis e pastas proibidas no --add-dir/--editar,
e o tamanho real da linha de comando (caracteres UTF-16, teto do Windows).

  python preflight.py PROMPT [--dir D]... [--home H] [--agy-dir D] [--permitir MOTIVO] [--log ARQ] -- ARGS_DO_AGY...

stdout: TAM=<n> (tamanho estimado da linha de comando, com escapes e margem de 256).
Exit: 0 ok; 67 bloqueado (segredo, arquivo sensível ou pasta proibida; o motivo vai para o stderr, nunca o valor); 64 uso.
--permitir MOTIVO libera só achados de conteúdo/nome de arquivo (nunca pastas proibidas) e grava tipo e motivo em --log.
Regex ancoradas por formato de chave real: citar ".env" ou "token" em texto não dispara; um arquivo chamado .env no --add-dir sim.
"""
import datetime, json, os, re, sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

_B = r"(?<![A-Za-z0-9_])"  # "=", "/", "@" e "?" na frente não escondem a chave (VAR=chave, ?key=, https://token@host)
PADROES = [
    ("chave privada", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED |PGP )?PRIVATE KEY(?: BLOCK)?-----")),
    ("chave AWS", re.compile(_B + r"(?:AKIA|ASIA)[0-9A-Z]{16}(?![0-9A-Za-z])")),
    ("chave de conta de serviço GCP", re.compile(r"\"private_key_id\"\s*:\s*\"[0-9a-f]{40}\"")),
    ("chave de API do Google", re.compile(_B + r"AIza[0-9A-Za-z_-]{35}(?![0-9A-Za-z_-])")),
    ("token do GitHub", re.compile(_B + r"(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})")),
    ("chave de IA", re.compile(_B + r"(?:sk-ant-[A-Za-z0-9_-]{20,}|sk-(?:proj-)?(?=[A-Za-z0-9_-]*[0-9])(?=[A-Za-z0-9_-]*[A-Z])[A-Za-z0-9_-]{32,}|hf_[A-Za-z0-9]{30,})")),
    ("token do Slack", re.compile(_B + r"xox[abposr]-[A-Za-z0-9-]{10,}")),
    ("chave do Stripe", re.compile(_B + r"(?:sk|rk)_live_[0-9A-Za-z]{20,}")),
    ("JWT", re.compile(_B + r"eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("atribuição de segredo (estilo .env)", re.compile(
        # nomes em MAIÚSCULAS (estilo .env); valor sem aspas que é expressão de código (os.environ, self., ...) não conta
        r"(?m)^[ \t]*(?:export[ \t]+)?(?![A-Z0-9_]*(?:_HASH|_FILE|_PATH|_HEADER|_NAME)\b)[A-Z0-9_]*"
        r"(?:PASSWORD|PASSWD|SECRET|API_KEY|ACCESS_TOKEN|AUTH_TOKEN)[A-Z0-9_]*[ \t]*=[ \t]*"
        r"(?:['\"][^\s'\"$<{]{8,}|(?!(?:os\.environ|os\.getenv|getenv|environ\.|process\.env|self\.|config\.|settings\.)"
        r")(?=(?P<v>[^\s'\"$<{(]{8,}))(?P=v)(?![(\w.\[]))")),  # valor inteiro (sem recuo) não seguido de ( . [
]
EXC_NOME = (".example", ".sample", ".template")
PULAR = {".git", "node_modules", ".venv", "venv", "__pycache__", ".tox", ".mypy_cache"}
MAX_ENTRADAS = 20000
CREDENCIAIS = {".ssh", ".aws", ".gnupg", ".gemini"}


def nome_sensivel(nome):
    n = nome.lower()
    if n.endswith(EXC_NOME):
        return False
    return n == ".env" or n.startswith(".env.") or n.endswith((".pem", ".key")) or n in ("id_rsa", "id_dsa", "id_ecdsa", "id_ed25519")


def norm(p):
    try:
        r = os.path.realpath(p)
    except OSError:
        r = os.path.abspath(p)
    return os.path.normcase(os.path.normpath(r))


def dentro(a, b):
    """a == b ou a dentro de b (caminhos já normalizados)."""
    return a == b or a.startswith(b.rstrip("\\/") + os.sep)


def pasta_proibida(d, home, agy_dir):
    nd = norm(d)
    if os.path.dirname(nd) == nd:
        return "raiz do disco"
    if home:
        nh = norm(home)
        if dentro(nh, nd):
            return "pasta pessoal (HOME) ou acima dela"
    partes = {p.lower() for p in Path(nd).parts}
    if partes & CREDENCIAIS:
        return "pasta de credenciais (.ssh/.aws/.gnupg/.gemini)"
    if agy_dir:
        na = norm(agy_dir)
        if dentro(nd, na) or dentro(na, nd):
            return "pasta do agy"
    return None


def varrer_nomes(d):
    """(arquivos sensíveis por nome, subpastas de credenciais). As subpastas bloqueiam sempre, sem --permitir-segredo."""
    achados, cred, n = [], [], 0
    for raiz, dirs, arqs in os.walk(d):
        dirs[:] = [x for x in dirs if x not in PULAR]
        for x in dirs:
            if x.lower() in CREDENCIAIS:
                cred.append(os.path.relpath(os.path.join(raiz, x), d))
        dirs[:] = [x for x in dirs if x.lower() not in CREDENCIAIS]
        for a in arqs:
            n += 1
            if nome_sensivel(a):
                achados.append(os.path.relpath(os.path.join(raiz, a), d))
            if n >= MAX_ENTRADAS:
                return achados, cred
    return achados, cred


def tamanho(s, args):
    n = len(s.encode("utf-16-le")) // 2 + s.count('"') + sum(len(m) for m in re.findall(r"\\+(?=\"|$)", s)) + 3
    for a in args:
        n += len(a.encode("utf-16-le")) // 2 + 1 + (2 if (" " in a or not a) else 0) + a.count('"')
    return n + 256


def main(argv):
    agy_args = []
    if not argv or argv[0] == "--":
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 64
    prompt, dirs, home, agy_dir, permitir, log = argv[0], [], "", "", None, ""
    i = 1
    while i < len(argv):
        a = argv[i]
        if a in ("--dir", "--home", "--agy-dir", "--permitir", "--log") and i + 1 < len(argv):
            v = argv[i + 1]
            if a == "--dir":
                dirs.append(v)
            elif a == "--home":
                home = v
            elif a == "--agy-dir":
                agy_dir = v
            elif a == "--permitir":
                permitir = v
            else:
                log = v
            i += 2
        elif a == "--":  # tratado aqui: um motivo "--" em --permitir não corta as opções
            agy_args = argv[i + 1:]
            break
        else:
            print(f"preflight: opção inválida: {a}", file=sys.stderr)
            return 64
    if permitir is not None and not permitir.strip():
        print("erro: --permitir-segredo exige um motivo", file=sys.stderr)
        return 64
    try:
        with open(prompt, encoding="utf-8", errors="replace", newline="") as h:
            s = h.read()
    except OSError as e:
        print(f"erro: preflight não leu o pedido: {e}", file=sys.stderr)
        return 64
    if dirs and not home:
        home = os.environ.get("HOME") or os.environ.get("USERPROFILE") or str(Path.home())
    for d in dirs:
        motivo = pasta_proibida(d, home, agy_dir)
        if motivo:
            print(f"erro: --add-dir/--editar bloqueado ({motivo}): {d}. Use a pasta mínima do trabalho.", file=sys.stderr)
            return 67
    achados = [nome for nome, rx in PADROES if rx.search(s)]
    arquivos = []
    for d in dirs:
        nomes, cred = varrer_nomes(d)
        if cred:
            print(f"erro: --add-dir/--editar bloqueado (pasta de credenciais dentro de {d}: {cred[0]}). "
                  "Sem exceção por --permitir-segredo; use a pasta mínima do trabalho.", file=sys.stderr)
            return 67
        arquivos += [f"{d}: {x}" for x in nomes]
    if achados or arquivos:
        tipos = sorted(set(achados)) + (["arquivo sensível por nome"] if arquivos else [])
        if permitir is None:
            for t in sorted(set(achados)):
                print(f"erro: possível segredo no pedido ({t}); valor não exibido. Remova-o ou use --permitir-segredo MOTIVO.", file=sys.stderr)
            for a in arquivos[:10]:
                print(f"erro: arquivo sensível na pasta enviada: {a} (.env*/.pem/.key/id_*; .example/.sample/.template passam).", file=sys.stderr)
            return 67
        print(f"AVISO: segredo liberado por --permitir-segredo ({', '.join(tipos)}); motivo registrado.", file=sys.stderr)
        if log:
            try:
                Path(log).parent.mkdir(parents=True, exist_ok=True)
                with open(log, "a", encoding="utf-8") as h:
                    h.write(json.dumps({"quando": datetime.datetime.now().isoformat(timespec="seconds"), "tipos": tipos,
                                        "motivo": permitir.strip()[:200]}, ensure_ascii=False) + "\n")
            except OSError as e:
                print(f"erro: não consegui registrar a liberação ({e}); nada enviado.", file=sys.stderr)
                return 67
    print(f"TAM={tamanho(s, agy_args)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
