"""Projetos unificados: uma thread do agy por PROJETO + feedbacks do projeto (espelho da regra "uma thread por PROJETO" da skill do chat).

  python projetos.py conv NOME              -> imprime o conversation_id a retomar (vazio se não houver ou se passou de 15 trocas)
  python projetos.py feedback NOME "texto"  -> registra feedback do usuário/Claude no projeto e como lição pendente
  python projetos.py contexto NOME          -> cápsula compacta (estado + resumo + 5 últimos feedbacks, ~400 tokens): leia isto, não o .md inteiro
  python projetos.py resumir NOME "texto"|- -> substitui o resumo do projeto (máx. 1200 caracteres; "-" lê do stdin)
  python projetos.py rotacionada NOME      -> imprime 1 se a thread do projeto chegou ao limite de trocas e será rotacionada (senão, vazio)
  python projetos.py inicio NOME [--linhas] -> uma chamada só p/ o agy_call.sh: JSON {"conv","rotacionada","capsula"} (--linhas: linha 1 conv, linha 2 1/vazio, resto cápsula)
  python projetos.py listar                 -> resumo de todos os projetos
Arquivos: $AGY_STATE_DIR/projetos/NOME.json (estado) e $AGY_STATE_DIR/projetos/NOME.md (histórico de feedbacks e lições).
Concorrência: travas do SO em $AGY_STATE_DIR/.tmp/locks/ (msvcrt.locking / fcntl.flock; o kernel libera se o processo cair) e escrita
atômica (temporário + fsync + os.replace). Ficam aqui, e não num módulo novo, porque a cópia congelada do --editar leva só
agy_call.sh, registrar.py, projetos.py, preflight.py, autoaprimorar.py e wrapper_util.py.
"""
import contextlib, datetime, json, os, re, sys, time
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

REF = Path(os.environ.get("AGY_REF_ORIG") or Path(__file__).resolve().parent)  # código da skill (nunca estado)


def _estado_padrao():
    """AGY_STATE_DIR ou ~/.claude/state/parceria-gemini (em %USERPROFILE%, nunca em %LOCALAPPDATA%: o Python MSIX não o enxerga)."""
    v = os.environ.get("AGY_STATE_DIR", "").strip()
    return Path(v) if v else Path.home() / ".claude" / "state" / "parceria-gemini"


ESTADO_DIR = _estado_padrao()
DIR = ESTADO_DIR / "projetos"
LIMITE = 15  # trocas por thread antes de rotacionar: abre thread limpa com a cápsula (o Claude reescreve o RESUMO antes)
CONV_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*$")
ESPERA_TRAVA = 120  # segundos; depois disso a operação falha em vez de travar para sempre


def dir_estado():
    """Pasta de estado mutável (uso.jsonl, licoes.md, projetos/, config.json, .tmp/locks/): AGY_STATE_DIR, separada do código,
    para que atualizar a skill (plugin ou sync.sh) nunca apague dados. A cópia congelada herda AGY_STATE_DIR do wrapper."""
    ESTADO_DIR.mkdir(parents=True, exist_ok=True)
    return ESTADO_DIR


def licoes_path():
    """licoes.md do estado (fila local de lições); na 1ª vez nasce do modelo references/licoes.md da skill.
    Criação atômica: o modelo é escrito num temporário e publicado com os.link (falha se já existir), então nenhum
    leitor ou escritor concorrente vê licoes.md vazio ou pela metade."""
    f = dir_estado() / "licoes.md"
    if f.exists():
        return f
    modelo = REF / "licoes.md"
    try:
        texto = modelo.read_text(encoding="utf-8") if modelo.exists() else "# Lições pendentes\n"
    except OSError:
        texto = "# Lições pendentes\n"
    tmp = f.with_name(f".licoes.{os.getpid()}.{time.monotonic_ns()}.tmp")
    try:
        with open(tmp, "x", encoding="utf-8", newline="") as h:
            h.write(texto)
            h.flush()
            os.fsync(h.fileno())
        try:
            os.link(tmp, f)
        except FileExistsError:
            pass
        except OSError:  # sistema de arquivos sem hard link: cai na criação exclusiva direta
            try:
                with open(f, "x", encoding="utf-8", newline="") as h:
                    h.write(texto)
            except FileExistsError:
                pass
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    return f


# Regra única de doc_id e de leitura do config.json: migrar_estado.py e tools/sync.sh usam estas funções, não cópias delas.
DOC_ID_RE = re.compile(r"[A-Za-z0-9_-]{6,}")
DOC_URL_RE = re.compile(r"docs\.google\.com/document/(?:u/\d+/)?d/([A-Za-z0-9_-]{6,})")


class ConfigInvalido(ValueError):
    """config.json existe, mas não dá para ler como objeto JSON. A mensagem nomeia o arquivo e nunca mostra o conteúdo."""


def ler_config(caminho):
    """Objeto do config.json (UTF-8 com ou sem BOM); ausente = {}. Ilegível, JSON quebrado ou não-objeto = ConfigInvalido."""
    for i in range(20):  # Windows: leitura concorrente com os.replace dá PermissionError passageiro
        try:
            d = json.loads(Path(caminho).read_text(encoding="utf-8-sig"))
            break
        except FileNotFoundError:
            return {}
        except PermissionError as e:
            if i == 19:
                raise ConfigInvalido(f"{caminho} ilegível ({e.strerror}); nada foi alterado nele.") from None
            time.sleep(0.01 * (i + 1))
        except (OSError, ValueError) as e:  # ValueError cobre JSON quebrado e bytes que não são UTF-8
            raise ConfigInvalido(f"{caminho} inválido ({type(e).__name__}); corrija o JSON (UTF-8) ou apague o arquivo.") from None
    if not isinstance(d, dict):
        raise ConfigInvalido(f"{caminho} inválido (não é um objeto JSON); use {{\"doc_id\": \"...\"}} ou apague o arquivo.")
    return d


def doc_id_valido(v):
    """O próprio ID se v for string no formato de Doc ID e não for o modelo SEU_DOC_ID; senão ''."""
    v = v.strip() if isinstance(v, str) else ""
    return v if DOC_ID_RE.fullmatch(v) and v != "SEU_DOC_ID" else ""


def docs_no_texto(txt):
    """IDs válidos de todas as URLs de Doc do texto, na ordem e sem repetir (o SEU_DOC_ID de modelo não esconde o real)."""
    return list(dict.fromkeys(v for v in map(doc_id_valido, DOC_URL_RE.findall(txt)) if v))


def doc_id(estrito=False):
    """doc_id do estado ou '' (modo local). config.json inválido: avisa no stderr, ou levanta ConfigInvalido se estrito."""
    try:
        return doc_id_valido(ler_config(dir_estado() / "config.json").get("doc_id"))
    except ConfigInvalido as e:
        if estrito:
            raise
        print(f"AVISO: {e} Seguindo em modo local (sem Doc).", file=sys.stderr)
        return ""


@contextlib.contextmanager
def trava(nome):
    """Trava exclusiva entre processos (msvcrt.locking no Windows, fcntl.flock fora dele). Nomes distintos não se aninham."""
    d = dir_estado() / ".tmp" / "locks"
    d.mkdir(parents=True, exist_ok=True)
    h = open(d / (re.sub(r"[^\w.-]+", "-", nome) + ".lock"), "a+b")
    fim = time.monotonic() + ESPERA_TRAVA
    try:
        if os.name == "nt":
            import msvcrt
            while True:
                h.seek(0)
                try:
                    msvcrt.locking(h.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() > fim:
                        raise TimeoutError(f"trava {nome} ocupada há mais de {ESPERA_TRAVA}s")
                    time.sleep(0.02)
        else:
            import fcntl
            while True:
                try:
                    fcntl.flock(h.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    if time.monotonic() > fim:
                        raise TimeoutError(f"trava {nome} ocupada há mais de {ESPERA_TRAVA}s")
                    time.sleep(0.02)
        yield
    finally:
        try:
            if os.name == "nt":
                import msvcrt
                h.seek(0)
                msvcrt.locking(h.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(h.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        h.close()


def escrever_atomico(caminho, texto):
    """Grava texto em caminho sem deixar arquivo pela metade: temporário + fsync + os.replace (repete se o Windows negar)."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.parent / f".{caminho.name}.{os.getpid()}.{time.monotonic_ns()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as h:
        h.write(texto)
        h.flush()
        os.fsync(h.fileno())
    for i in range(50):
        try:
            os.replace(tmp, caminho)
            return
        except PermissionError:
            if i == 49:
                try:
                    tmp.unlink()
                except OSError:
                    pass
                raise
            time.sleep(0.02 * (i + 1))


def append_linha(caminho, linha):
    """Acrescenta 1 linha (garante \\n antes se o arquivo não terminar em \\n). Quem chama segura a trava do arquivo."""
    caminho = Path(caminho)
    precisa_nl = False
    if caminho.exists() and caminho.stat().st_size > 0:
        with open(caminho, "rb") as fr:
            fr.seek(-1, os.SEEK_END)
            precisa_nl = fr.read(1) != b"\n"
    with open(caminho, "a", encoding="utf-8", newline="") as fa:
        fa.write(("\n" if precisa_nl else "") + linha + "\n")
        fa.flush()
        os.fsync(fa.fileno())


def licao(linha):
    """Acrescenta uma linha a licoes.md sob a trava única de licoes.md (registrar.py, feedback e autoaprimorar --marcar)."""
    with trava("licoes"):
        append_linha(licoes_path(), linha)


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
        for _i in range(20):  # Windows: leitura concorrente com os.replace dá PermissionError passageiro
            try:
                txt = f.read_text(encoding="utf-8")
                break
            except PermissionError:
                if _i == 19:
                    raise
                time.sleep(0.05 * (_i + 1))
        d = json.loads(txt)
        if not isinstance(d, dict):
            raise ValueError("não é objeto JSON")
    except PermissionError:
        raise  # arquivo travado não é arquivo corrompido: nunca renomeia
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
    d["conversation_id"] = validar_conv(d.get("conversation_id"))
    escrever_atomico(DIR / f"{slug(n)}.json", json.dumps(d, ensure_ascii=False, indent=1))


def anotar(n, linha):
    DIR.mkdir(parents=True, exist_ok=True)
    f = DIR / f"{slug(n)}.md"
    with trava(f"md-{slug(n)}"):
        if not f.exists():
            append_linha(f, f"# Projeto {n}: feedbacks e lições\n")
        append_linha(f, linha)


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


def registrar_uso(n, novo, sc, u, cego=False, recusa=False):
    with trava(f"proj-{slug(n)}"):
        d = _registrar_uso(n, novo, sc, u, cego, recusa)
    if d["trocas"] >= LIMITE:
        print(f"AVISO: projeto {n} chegou a {d['trocas']} trocas; reescreva o RESUMO (projetos.py resumir {n} \"...\") antes da próxima chamada: ela abrirá thread limpa com a cápsula.", file=sys.stderr)


def _registrar_uso(n, novo, sc, u, cego=False, recusa=False):
    hoje = datetime.date.today().strftime("%Y-%m-%d")
    d = carregar(n)
    d["usos"] += 1
    if u.get("problema"):
        d["problemas"] += 1
        anotar(n, f"- {hoje} | problema [auto] | {u['problema']}")
    cid = validar_conv(u.get("conversation_id"))
    cegas = [c for c in d["cegas"] if isinstance(c, str)] if isinstance(d.get("cegas"), list) else []
    if cego and cid and cid not in cegas:
        d["cegas"] = cegas = (cegas + [cid])[-20:]
    if cego or cid in cegas:  # revisão cega, ou a 2ª rodada dela com --resume: não vira a conversa do projeto
        cid = sc = None
    if recusa and cid != d["conversation_id"]:  # conversa nova recusada ou que falhou sem resposta: a próxima chamada não a retoma
        cid = sc = None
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
    return d


def _uso():
    print("uso: python projetos.py {conv|rotacionada|contexto|inicio|feedback|resumir|listar} [args...]", file=sys.stderr)
    return 64


def main(a):
    if not a:
        return _uso()
    cmd = a[0]
    if cmd in ("conv", "rotacionada", "contexto", "inicio"):
        if len(a) < 2 or not a[1].strip():
            return _uso()
    elif cmd in ("feedback", "resumir"):
        if len(a) < 3 or not a[1].strip():
            return _uso()
    elif cmd != "listar":
        return _uso()
    hoje = datetime.date.today().strftime("%Y-%m-%d")
    if cmd == "conv":
        d = carregar(a[1])
        print(d["conversation_id"] or "" if d["trocas"] < LIMITE else "")
    elif cmd == "rotacionada":
        d = carregar(a[1])
        print("1" if d["conversation_id"] and d["trocas"] >= LIMITE else "")
    elif cmd == "feedback":
        n, txt = a[1], limpar(" ".join(a[2:]).strip(), 400)
        if not txt:
            print("feedback vazio; nada registrado.", file=sys.stderr); return 1
        anotar(n, f"- {hoje} | feedback | {txt}")
        licao(f"- {hoje} | feedback ({slug(n)}) | {txt} | [pendente]")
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
        with trava(f"proj-{slug(a[1])}"):
            escrever_atomico(DIR / f"{slug(a[1])}.resumo.md", txt)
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
