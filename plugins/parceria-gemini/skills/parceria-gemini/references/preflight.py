"""Checagens antes de chamar o agy (só stdlib): segredos no pedido, arquivos sensíveis e pastas proibidas no --add-dir/--editar/-f,
e o tamanho real da linha de comando (caracteres UTF-16, teto do Windows).

  python preflight.py PROMPT [--dir D]... [--file F]... [--home H] [--agy-dir D] [--permitir MOTIVO] [--log ARQ] -- ARGS_DO_AGY...
  python preflight.py --checar-arquivos --file F... [--home H] [--agy-dir D] [--permitir MOTIVO]
  python preflight.py --conferir-allow -- GLOB...   (lê caminhos do stdin; exit 0 ok, 68 fora)
  python preflight.py --eh-cota ERR JSON            (exit 0 se cota/rate-limit/429 em stderr ou campo error; 1 senão)

stdout: TAM=<n> (tamanho estimado da linha de comando, com escapes e margem de 256).
Exit: 0 ok; 67 bloqueado (segredo, arquivo sensível, pasta/link proibido ou varredura acima do limite; o motivo vai para o stderr, nunca o valor); 65 -f acima do teto; 66 arquivo ausente; 64 uso/binário; 68 --allow violado.
--permitir MOTIVO libera só achados de conteúdo/nome de arquivo (nunca pastas proibidas) e grava tipo e motivo em --log.
Regex ancoradas por formato de chave real: citar ".env" ou "token" em texto não dispara; um arquivo chamado .env no --add-dir/-f sim.
"""
import datetime, json, os, re, sys
from pathlib import Path

for _s in (sys.stdin, sys.stdout, sys.stderr):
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
# Valores de exemplo que não contam: <...>, $VAR, ${...}, ***, "your...", "example", "changeme"...
_PH = r"(?![<$*{%\[]|\.\.\.|(?i:your|example|exemplo|placeholder|changeme|dummy|redacted|xxxx|seu_|sua_))"
PADROES += [
    ("credencial em URI (usuário:senha@host)", re.compile(
        r"(?i)\b[a-z][a-z0-9+.-]{1,20}://[^\s:/@'\"<>]{1,64}:" + _PH +
        r"(?!(?:pass|password|senha|secret|pwd)@)[^\s/@'\"<>]{3,}@[A-Za-z0-9.-]+")),
    ("cabeçalho Authorization: Bearer", re.compile(r"(?i)\bAuthorization[\"']?\s*:\s*[\"']?Bearer\s+" + _PH + r"[A-Za-z0-9._~+/=-]{20,}")),
    ("segredo em JSON/YAML", re.compile(
        r"(?i)[\"']?\b(?:client_secret|api_key|apikey|access_token|password|secret)[\"']?\s*[:=]\s*[\"']" + _PH +
        r"(?![^\"'\n]*(?i:your|example|exemplo|placeholder|changeme|dummy|redacted|xxxx))[^\"'\s]{8,}[\"']")),
]
EXC_NOME = (".example", ".sample", ".template")
PULAR = {".git", "node_modules", ".venv", "venv", "__pycache__", ".tox", ".mypy_cache"}
# Pastas de build: nomes são checados, mas não contam para o limite nem têm o conteúdo lido.
BUILD = {"dist", "build", "target", ".next", "vendor"}
MAX_ENTRADAS = 20000
MAX_ARQ_CONTEUDO = 256 * 1024
MAX_BYTES_CONTEUDO = 20 * 1024 * 1024
MAX_ARQ_F = 100 * 1024  # teto pré-leitura de -f (32767 UTF-16 <= 98301 bytes UTF-8)
CREDENCIAIS = {".ssh", ".aws", ".gnupg", ".gemini", ".kube", ".docker"}
NOMES_EXATOS = {".env", "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "credentials.json", ".npmrc", ".netrc", "_netrc",
                ".pypirc", ".git-credentials", ".envrc", "secrets.yaml", "secrets.yml"}
EXTENSOES = (".pem", ".key", ".p12", ".pfx", ".ppk")
COTA_RE = re.compile(
    r"RESOURCE_EXHAUSTED|quota|rate[\s._-]?limit|"
    r"(?:http(?:/[0-9.]+)?|status(?:[_\s-]?code)?|error[_\s-]?code|code)[\s:=(\"']{1,6}429(?![0-9])|"
    r"error[\s:=(\"']{1,4}429(?![0-9])|(?<![0-9])429\s+too\s+many",
    re.I,
)


def nome_sensivel(nome):
    n = nome.lower()
    if n.endswith(EXC_NOME):
        return False
    return (n in NOMES_EXATOS or n.startswith(".env.") or n.endswith(EXTENSOES)
            or (n.startswith("service-account") and n.endswith(".json")))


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
        return "pasta de credenciais (.ssh/.aws/.gnupg/.gemini/.kube/.docker)"
    if agy_dir:
        na = norm(agy_dir)
        if dentro(nd, na) or dentro(na, nd):
            return "pasta do agy"
    return None


def _eh_link(caminho, pai_real=None):
    try:
        if os.path.islink(caminho):
            return True
        if hasattr(os.path, "isjunction") and os.path.isjunction(caminho):
            return True
        p_limpo = os.path.normpath(caminho)
        if pai_real is None:
            pai_real = norm(os.path.dirname(os.path.abspath(p_limpo)))
        esperado = os.path.normcase(os.path.normpath(os.path.join(pai_real, os.path.basename(p_limpo))))
        return norm(p_limpo) != esperado
    except OSError:
        return True


def varrer(d, home="", agy_dir="", conteudo=True):
    """Percorre d seguindo links com realpath, sem laços. Devolve dict:
    nomes (sensíveis por nome), conteudo [(arq, tipo)], duro (bloqueio sem escape) e limite (texto se estourou)."""
    r = {"nomes": [], "conteudo": [], "duro": None, "limite": None}
    try:
        raiz0 = os.path.realpath(d)
    except OSError:
        raiz0 = os.path.abspath(d)
    vistos = {norm(raiz0)}
    pilha = [(raiz0, False)]
    n, total = 0, 0
    while pilha:
        atual, em_build = pilha.pop()
        pai_real = norm(atual)
        try:
            entradas = list(os.scandir(atual))
        except OSError:
            continue
        for e in entradas:
            cam = e.path
            rel = os.path.relpath(cam, raiz0)
            link = _eh_link(cam, pai_real)
            try:
                eh_dir = e.is_dir(follow_symlinks=True)
            except OSError:
                eh_dir = False
            alvo = norm(cam)
            if link:
                motivo = pasta_proibida(alvo if eh_dir else os.path.dirname(alvo), home, agy_dir)
                partes = {p.lower() for p in Path(alvo).parts}
                if motivo or partes & CREDENCIAIS:
                    r["duro"] = f"link {rel} aponta para pasta proibida ({motivo or 'pasta de credenciais'})"
                    return r
                if nome_sensivel(os.path.basename(alvo)):
                    r["nomes"].append(rel + " (alvo do link)")
            if eh_dir:
                nome = e.name
                if nome in PULAR:
                    continue
                if nome.lower() in CREDENCIAIS:
                    r["duro"] = f"pasta de credenciais dentro de {d}: {rel}"
                    return r
                if alvo in vistos:
                    continue
                vistos.add(alvo)
                pilha.append((cam, em_build or nome.lower() in BUILD))
                continue
            if not em_build:
                n += 1
            if nome_sensivel(e.name):
                r["nomes"].append(rel)
            if n > MAX_ENTRADAS:
                r["limite"] = f"mais de {MAX_ENTRADAS} arquivos em {d}"
                return r
            if not conteudo or em_build:
                continue
            try:
                tam = os.path.getsize(cam)
            except OSError:
                continue
            if tam == 0 or tam > MAX_ARQ_CONTEUDO:
                continue
            try:
                with open(cam, "rb") as h:
                    n_cab = min(8192, MAX_ARQ_CONTEUDO)
                    cab = h.read(n_cab)
                    if not cab or b"\0" in cab:
                        continue
                    dados = cab + (h.read(MAX_ARQ_CONTEUDO - len(cab)) if len(cab) == n_cab and MAX_ARQ_CONTEUDO > n_cab else b"")
            except OSError:
                continue
            total += len(dados)
            if total > MAX_BYTES_CONTEUDO:
                r["limite"] = f"mais de {MAX_BYTES_CONTEUDO} bytes de texto a varrer em {d}"
                conteudo = False
                continue
            texto = dados.decode("utf-8", errors="replace")
            for tipo, rx in PADROES:
                if rx.search(texto):
                    r["conteudo"].append((rel, tipo))
    return r


def varrer_nomes(d):
    """Compatível com a API antiga: (arquivos sensíveis por nome, subpastas de credenciais)."""
    r = varrer(d, conteudo=False)
    return r["nomes"], ([r["duro"]] if r["duro"] else [])


def checar_arquivo(f, home="", agy_dir=""):
    """Valida caminho e metadados de um arquivo -f ARQ (sem ler o corpo inteiro)."""
    r = {"duro": None, "nome": None, "tamanho": 0, "erro": None, "ausente": False}
    alvo = norm(f)
    eh_dir = os.path.isdir(alvo)
    pasta_alvo = alvo if eh_dir else os.path.dirname(alvo)
    motivo = pasta_proibida(pasta_alvo, home, agy_dir)
    partes_alvo = {p.lower() for p in Path(alvo).parts}
    orig_abs = os.path.normcase(os.path.normpath(os.path.abspath(f)))
    partes_orig = {p.lower() for p in Path(os.path.dirname(orig_abs)).parts}
    if motivo or (partes_alvo & CREDENCIAIS) or (partes_orig & CREDENCIAIS):
        r["duro"] = f"-f bloqueado ({motivo or 'pasta de credenciais'}): {f}"
        return r
    if eh_dir:
        r["erro"] = f"-f exige arquivo, não pasta: {f}"
        return r
    orig_base = os.path.basename(os.path.normpath(f))
    alvo_base = os.path.basename(alvo)
    if nome_sensivel(orig_base):
        r["nome"] = f
    elif nome_sensivel(alvo_base):
        r["nome"] = f"{f} (alvo do link)"
    if not os.path.exists(f):
        r["ausente"] = True
        return r
    try:
        r["tamanho"] = os.path.getsize(f)
    except OSError as e:
        r["erro"] = f"não consegui ler tamanho de {f}: {e}"
    return r


def glob_match(caminho, padrao):
    """Casamento de glob estilo caminho POSIX: * não cruza '/', ** cruza '/'."""
    p = padrao.replace("\\", "/").lstrip("/")
    while p.startswith("./"):
        p = p[2:]
    f = caminho.replace("\\", "/").lstrip("/")
    while f.startswith("./"):
        f = f[2:]
    i, n, out = 0, len(p), ["^"]
    while i < n:
        c = p[i]
        if c == "*":
            if i + 1 < n and p[i + 1] == "*":
                i += 2
                if i < n and p[i] == "/":
                    i += 1
                    out.append("(?:.+/)?")
                else:
                    out.append(".*")
            else:
                i += 1
                out.append("[^/]*")
        elif c == "?":
            i += 1
            out.append("[^/]")
        elif c == "[":
            j = i + 1
            if j < n and p[j] in ("!", "^"):
                j += 1
            if j < n and p[j] == "]":
                j += 1
            while j < n and p[j] != "]":
                j += 1
            if j >= n:
                out.append(re.escape(c))
                i += 1
            else:
                inner = p[i + 1:j].replace("\\", "\\\\")
                if inner[0] in ("!", "^"):
                    out.append("[^/" + inner[1:].replace("]", "\\]") + "]")
                else:
                    out.append("(?!/)[" + inner.replace("]", "\\]") + "]")
                i = j + 1
        else:
            out.append(re.escape(c))
            i += 1
    out.append("$")
    try:
        return re.match("".join(out), f) is not None
    except re.error:
        return False


def conferir_allow(globs, caminhos):
    """Devolve lista ordenada dos caminhos que não casam com nenhum glob em globs."""
    fora, vistos = [], set()
    for linha in caminhos:
        f = linha.strip("\r\n")
        if not f or f in vistos:
            continue
        vistos.add(f)
        if not any(glob_match(f, g) for g in globs):
            fora.append(f)
    return sorted(fora)


def eh_cota(ferr, fjson):
    """Retorna True se stderr ou campo estruturado 'error' do JSON indicar cota/rate-limit/429 (e status != SUCCESS)."""
    j_err = ""
    if fjson and os.path.isfile(fjson):
        try:
            d = json.loads(Path(fjson).read_text(encoding="utf-8", errors="replace"))
            if isinstance(d, dict):
                if d.get("status") == "SUCCESS":
                    return False
                ev = d.get("error")
                if ev:
                    j_err = ev if isinstance(ev, str) else json.dumps(ev, ensure_ascii=False)
        except Exception:
            pass
    err_txt = ""
    if ferr and os.path.isfile(ferr):
        try:
            err_txt = Path(ferr).read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass
    return bool(COTA_RE.search(err_txt) or COTA_RE.search(j_err))


def tamanho(s, args):
    n = len(s.encode("utf-16-le")) // 2 + s.count('"') + sum(len(m) for m in re.findall(r"\\+(?=\"|$)", s)) + 3
    for a in args:
        n += len(a.encode("utf-16-le")) // 2 + 1 + (2 if (" " in a or not a) else 0) + a.count('"')
    return n + 256


def _emitir_erros_arquivos(arq_nomes, arq_conteudo):
    for a in (arq_nomes + arq_conteudo)[:10]:
        if a.startswith("-f: "):
            print(f"erro: arquivo sensível em {a} (nome de credencial ou segredo no conteúdo; valor não exibido; "
                  ".example/.sample/.template passam).", file=sys.stderr)
        else:
            print(f"erro: arquivo sensível na pasta enviada: {a} (nome de credencial ou segredo no conteúdo; valor não exibido; "
                  ".example/.sample/.template passam).", file=sys.stderr)


def main(argv):
    if not argv or argv[0] == "--":
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 64
    if argv[0] == "--eh-cota":
        if len(argv) != 3:
            print("uso: preflight.py --eh-cota ERR JSON", file=sys.stderr)
            return 64
        return 0 if eh_cota(argv[1], argv[2]) else 1
    if argv[0] == "--conferir-allow":
        globs = argv[2:] if len(argv) >= 2 and argv[1] == "--" else argv[1:]
        if not globs:
            print("uso: preflight.py --conferir-allow -- GLOB...", file=sys.stderr)
            return 64
        fora = conferir_allow(globs, sys.stdin.read().splitlines())
        if fora:
            print("erro: o agy alterou arquivos fora de --allow (nada foi revertido; revise o worktree):", file=sys.stderr)
            for x in fora:
                print(f"  {x}", file=sys.stderr)
            return 68
        return 0
    so_arquivos = argv[0] == "--checar-arquivos"
    prompt = None if so_arquivos else argv[0]
    dirs, files, home, agy_dir, permitir, log, agy_args = [], [], "", "", None, "", []
    i = 1
    while i < len(argv):
        a = argv[i]
        if a in ("--dir", "--file", "--home", "--agy-dir", "--permitir", "--log") and i + 1 < len(argv):
            v = argv[i + 1]
            if a == "--dir":
                dirs.append(v)
            elif a == "--file":
                files.append(v)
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
    if (dirs or files) and not home:
        home = os.environ.get("HOME") or os.environ.get("USERPROFILE") or str(Path.home())
    arq_nomes, arq_conteudo, limites = [], [], []
    # --file ARQ: valida realpath/pasta_proibida (duro), nome_sensivel (liberável), tamanho e binário antes de ler
    info_files = []
    for f in files:
        cf = checar_arquivo(f, home, agy_dir)
        if cf["duro"]:
            print(f"erro: {cf['duro']}. Sem exceção por --permitir-segredo; use a pasta mínima do trabalho.", file=sys.stderr)
            return 67
        info_files.append((f, cf))
    for _f, cf in info_files:
        if cf["nome"]:
            arq_nomes.append(f"-f: {cf['nome']}")
    total_f = 0
    for f, cf in info_files:
        if cf["erro"]:
            print(f"erro: {cf['erro']}", file=sys.stderr)
            return 64
        if cf["ausente"]:
            print(f"erro: arquivo -f não encontrado: {f}", file=sys.stderr)
            return 66
        if cf["nome"] and permitir is None:
            continue
        total_f += cf["tamanho"]
        if cf["tamanho"] > MAX_ARQ_F or total_f > MAX_ARQ_F:
            print(f"erro: arquivo(s) -f passam de {MAX_ARQ_F} bytes (teto real da linha de comando é 32767 caracteres): {f}", file=sys.stderr)
            print("dica: os dados de -f/--staged/--diff-base não couberam; envie menos arquivos, um --diff-base mais recente ou use --add-dir.", file=sys.stderr)
            return 65
        try:
            with open(f, "rb") as h:
                n_cab = min(8192, MAX_ARQ_F)
                cab = h.read(n_cab)
                if b"\0" in cab:
                    print(f"erro: arquivo binário em -f não suportado: {f}; passe um arquivo de texto ou use --add-dir.", file=sys.stderr)
                    return 64
                dados = cab + (h.read(MAX_ARQ_F - len(cab)) if len(cab) == n_cab and MAX_ARQ_F > n_cab else b"")
        except OSError as e:
            print(f"erro: não consegui ler {f}: {e}", file=sys.stderr)
            return 66
        texto = dados.decode("utf-8", errors="replace")
        for tipo, rx in PADROES:
            if rx.search(texto):
                arq_conteudo.append(f"-f: {f} (conteúdo: {tipo})")
    if so_arquivos:
        if (arq_nomes or arq_conteudo) and permitir is None:
            _emitir_erros_arquivos(arq_nomes, arq_conteudo)
            return 67
        return 0
    try:
        with open(prompt, encoding="utf-8", errors="replace", newline="") as h:
            s = h.read()
    except OSError as e:
        print(f"erro: preflight não leu o pedido: {e}", file=sys.stderr)
        return 64
    for d in dirs:
        motivo = pasta_proibida(d, home, agy_dir)
        if motivo:
            print(f"erro: --add-dir/--editar bloqueado ({motivo}): {d}. Use a pasta mínima do trabalho.", file=sys.stderr)
            return 67
    achados = [nome for nome, rx in PADROES if rx.search(s)]
    for d in dirs:
        r = varrer(d, home, agy_dir)
        if r["duro"]:
            print(f"erro: --add-dir/--editar bloqueado ({r['duro']}). "
                  "Sem exceção por --permitir-segredo; use a pasta mínima do trabalho.", file=sys.stderr)
            return 67
        arq_nomes += [f"{d}: {x}" for x in r["nomes"]]
        arq_conteudo += [f"{d}: {x} (conteúdo: {t})" for x, t in r["conteudo"]]
        if r["limite"]:
            limites.append(r["limite"])
    if limites:
        if permitir is None:
            for m in limites:
                print(f"erro: varredura incompleta ({m}); por segurança nada foi enviado. "
                      "Use a pasta mínima do trabalho ou --permitir-segredo MOTIVO.", file=sys.stderr)
            return 67
        achados.append("varredura incompleta (limite)")
    if achados or arq_nomes or arq_conteudo:
        tipos = sorted(set(achados))
        if arq_nomes:
            tipos.append("arquivo sensível por nome")
        if arq_conteudo:
            tipos.append("segredo em conteúdo de arquivo")
        if permitir is None:
            for t in sorted(set(achados)):
                print(f"erro: possível segredo no pedido ({t}); valor não exibido. Remova-o ou use --permitir-segredo MOTIVO.", file=sys.stderr)
            _emitir_erros_arquivos(arq_nomes, arq_conteudo)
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
