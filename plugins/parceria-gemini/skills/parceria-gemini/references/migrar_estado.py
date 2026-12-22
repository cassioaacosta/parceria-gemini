"""Migra o estado antigo (dentro de references/ da skill) para a pasta de estado separada (v1.15).

  python migrar_estado.py [--origem DIR] [--destino DIR] [--backup DIR] [--seco]

--origem   references/ da instalação antiga (padrão: ~/.claude/skills/parceria-gemini/references)
--destino  pasta de estado (padrão: AGY_STATE_DIR ou ~/.claude/state/parceria-gemini)
--backup   onde guardar o backup (padrão: ~/.claude/skill-backups); nunca dentro da origem, do destino ou de skills/
--seco     só mostra o que faria

Garantias: nunca apaga nem altera a origem (só copia); antes de copiar faz backup da origem e do destino; nunca
sobrescreve arquivo do destino (criação exclusiva O_EXCL; conflito vira cópia NOME.migrado-DATA[-N] única ao lado;
projetos/ e propostas/ são mesclados arquivo a arquivo: só o arquivo em conflito vira NOME.migrado-DATA ao lado dele,
e o resumo final lista os conflitos que pedem mesclagem manual;
exceção: licoes.md no destino byte-idêntico ao template vazio é substituído atomicamente sob trava); idempotente
(marcador .migrado.json inclui itens já idênticos). O Doc ID achado no SKILL.md antigo vai para config.json ("doc_id"),
se lá ainda não houver um doc_id válido (mesma regra de projetos.py e sync.sh; o modelo SEU_DOC_ID não conta).
Saídas: 0 ok (ou nada a migrar), 1 config.json inválido (o erro nomeia o arquivo; nada é copiado), 64 uso inválido, 66 origem ausente.
"""
import contextlib, datetime, json, os, re, shutil, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from projetos import ConfigInvalido, doc_id_valido, docs_no_texto, ler_config  # regra única de doc_id/config.json

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ITENS = ["uso.jsonl", "licoes.md", ".estado.json", "projetos", "propostas"]
MARCA = ".migrado.json"
MODELO_LICOES = Path(__file__).resolve().parent / "licoes.md"
ESPERA_TRAVA = 120
TRAVAS_ITEM = {"licoes.md": "licoes", "uso.jsonl": "uso", ".estado.json": "estado"}


def padrao_destino():
    v = os.environ.get("AGY_STATE_DIR", "").strip()
    return Path(v) if v else Path.home() / ".claude" / "state" / "parceria-gemini"


def dentro(a, b):
    try:
        a.resolve().relative_to(b.resolve())
        return True
    except ValueError:
        return False


def templates_licoes():
    """Bytes aceitos como template vazio de licoes.md (LF/CRLF do modelo da skill e fallback de projetos.py)."""
    res = {b"# Li\xc3\xa7\xc3\xb5es pendentes\n", b"# Li\xc3\xa7\xc3\xb5es pendentes\r\n"}
    if MODELO_LICOES.is_file():
        b = MODELO_LICOES.read_bytes()
        lf = b.replace(b"\r\n", b"\n")
        res.update((b, lf, lf.replace(b"\n", b"\r\n")))
    return res


@contextlib.contextmanager
def _trava(destino, nome):
    """Trava exclusiva em destino/.tmp/locks/<nome>.lock (mesmo protocolo de projetos.trava, sem tocar em ~/.claude)."""
    d = Path(destino) / ".tmp" / "locks"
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


def _escrever_atomico(caminho, dados):
    """Grava bytes em caminho via arquivo temporário único + fsync + os.replace (com retry de PermissionError no Windows)."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.parent / f".{caminho.name}.{os.getpid()}.{time.monotonic_ns()}.tmp"
    try:
        with open(tmp, "wb") as h:
            h.write(dados)
            h.flush()
            os.fsync(h.fileno())
        for i in range(50):
            try:
                os.replace(tmp, caminho)
                return
            except PermissionError:
                if i == 49:
                    raise
                time.sleep(0.02 * (i + 1))
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _gravar_exclusivo(dst, dados, src_stat=None):
    """Cria dst exclusivamente (O_EXCL); levanta FileExistsError se já existir, sem sobrescrever."""
    dst = Path(dst)
    try:
        h = open(dst, "xb")
    except (FileExistsError, IsADirectoryError) as e:
        raise FileExistsError(str(dst)) from e
    except PermissionError:
        if dst.exists():
            raise FileExistsError(str(dst))
        raise
    try:
        with h:
            h.write(dados)
            h.flush()
            os.fsync(h.fileno())
    except BaseException:
        try:
            os.unlink(dst)
        except OSError:
            pass
        raise
    if src_stat is not None:
        try:
            shutil.copystat(src_stat, dst)
        except OSError:
            pass


def _destino_unico(destino, nome, ts):
    cand = destino / f"{nome}.migrado-{ts}"
    n = 0
    while cand.exists():
        n += 1
        cand = destino / f"{nome}.migrado-{ts}-{n}"
    return cand


def _copiar_arquivo_conflito(src, destino, nome, ts, dados=None):
    if dados is None:
        dados = src.read_bytes()
    for n in range(10000):
        suf = f"{nome}.migrado-{ts}" if n == 0 else f"{nome}.migrado-{ts}-{n}"
        cand = destino / suf
        try:
            _gravar_exclusivo(cand, dados, src)
            return cand
        except FileExistsError:
            continue
    raise RuntimeError(f"não consegui criar nome único para {nome}.migrado-{ts}")


def _copiar_dir_exclusivo(src, destino, nome, ts, tentar_direto):
    ignore = shutil.ignore_patterns("__pycache__")
    if tentar_direto:
        dst = destino / nome
        try:
            shutil.copytree(src, dst, ignore=ignore)
            return "copiar", []
        except FileExistsError:
            if dst.is_dir():  # criada durante a migração: mescla arquivo a arquivo
                return "mesclar", _mesclar_dir(src, dst, ts)
    for n in range(10000):
        suf = f"{nome}.migrado-{ts}" if n == 0 else f"{nome}.migrado-{ts}-{n}"
        cand = destino / suf
        try:
            shutil.copytree(src, cand, ignore=ignore)
            if tentar_direto:
                print(f"conflito (criado durante migração): {src} -> {cand}")
            return "conflito", cand
        except FileExistsError:
            continue
    raise RuntimeError(f"não consegui criar nome único para {nome}.migrado-{ts}")


def _arquivos(src):
    return sorted(p for p in src.rglob("*") if p.is_file() and "__pycache__" not in p.relative_to(src).parts)


def _plano_dir(src, dst):
    """Para pasta já existente no destino: (novos, identicos, conflitos) por caminho relativo."""
    novos, iguais, conf = [], [], []
    for f in _arquivos(src):
        rel = f.relative_to(src)
        alvo = dst / rel
        if not alvo.exists():
            novos.append(rel)
        elif alvo.is_file() and alvo.read_bytes() == f.read_bytes():
            iguais.append(rel)
        else:
            conf.append(rel)
    return novos, iguais, conf


def _mesclar_dir(src, dst, ts):
    """Copia arquivo a arquivo sem sobrescrever; devolve a lista de (arquivo_destino, cópia .migrado) em conflito."""
    conflitos = []
    for f in _arquivos(src):
        rel = f.relative_to(src)
        alvo = dst / rel
        alvo.parent.mkdir(parents=True, exist_ok=True)
        dados = f.read_bytes()
        try:
            _gravar_exclusivo(alvo, dados, f)
            continue
        except FileExistsError:
            pass
        if alvo.is_file() and alvo.read_bytes() == dados:
            continue
        cand = _copiar_arquivo_conflito(f, alvo.parent, alvo.name, ts, dados)
        conflitos.append((alvo, cand))
    return conflitos


def _copiar_arquivo_seguro(src, destino, nome, ts, acao, tmpls):
    """Copia arquivo sem TOCTOU: O_EXCL para copiar/conflito; substituição de template vazio revalidada sob trava."""
    dados = src.read_bytes()
    if acao == "conflito":
        return "conflito", _copiar_arquivo_conflito(src, destino, nome, ts, dados)
    dst = destino / nome
    trava_ctx = _trava(destino, TRAVAS_ITEM[nome]) if nome in TRAVAS_ITEM else contextlib.nullcontext()
    with trava_ctx:
        if acao == "copiar":
            try:
                _gravar_exclusivo(dst, dados, src)
                return "copiar", dst
            except FileExistsError:
                pass
            if dst.is_file():
                atual = dst.read_bytes()
                if atual == dados:
                    return "identico", dst
                if nome == "licoes.md" and atual in tmpls:
                    _escrever_atomico(dst, dados)
                    try:
                        shutil.copystat(src, dst)
                    except OSError:
                        pass
                    return "substituir", dst
            cand = _copiar_arquivo_conflito(src, destino, nome, ts, dados)
            print(f"conflito (criado durante migração): {src} -> {cand}")
            return "conflito", cand
        # acao == "substituir" (licoes.md com template vazio no destino)
        if not dst.exists():
            try:
                _gravar_exclusivo(dst, dados, src)
                return "copiar", dst
            except FileExistsError:
                pass
        if dst.is_file():
            atual = dst.read_bytes()
            if atual == dados:
                return "identico", dst
            if atual in tmpls:
                _escrever_atomico(dst, dados)
                try:
                    shutil.copystat(src, dst)
                except OSError:
                    pass
                return "substituir", dst
        cand = _copiar_arquivo_conflito(src, destino, nome, ts, dados)
        print(f"conflito (alterado durante migração): {src} -> {cand}")
        return "conflito", cand


def _ler_feitos(marca):
    if not marca.exists():
        return {}
    try:
        d = json.loads(marca.read_text(encoding="utf-8"))
        it = d.get("itens", {}) if isinstance(d, dict) else {}
        return {k: list(v) for k, v in it.items() if isinstance(v, list)} if isinstance(it, dict) else {}
    except Exception:
        return {}


def _salvar_feitos(marca, ts, origem_res, novos):
    feitos = _ler_feitos(marca)
    for nome, chave in novos:
        lst = feitos.setdefault(nome, [])
        if chave not in lst:
            lst.append(chave)
    payload = json.dumps({"quando": ts, "origem": str(origem_res), "itens": feitos}, ensure_ascii=False, indent=1)
    _escrever_atomico(marca, payload.encode("utf-8"))


def _gravar_config_doc(destino, cfg_f, doc):
    with _trava(destino, "config"):
        if not cfg_f.exists():
            dados = json.dumps({"doc_id": doc}, ensure_ascii=False, indent=1).encode("utf-8")
            try:
                _gravar_exclusivo(cfg_f, dados)
                return
            except FileExistsError:
                pass
        cfg_atual = ler_config(cfg_f)
        if not doc_id_valido(cfg_atual.get("doc_id")):
            cfg_atual["doc_id"] = doc
            _escrever_atomico(cfg_f, json.dumps(cfg_atual, ensure_ascii=False, indent=1).encode("utf-8"))


def main(argv):
    try:
        return _main(argv)
    except ConfigInvalido as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1


def _main(argv):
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
    origem_res = origem.resolve()
    if origem_res == destino.resolve() or dentro(destino, origem) or dentro(origem, destino):
        print("erro: origem e destino não podem coincidir nem conter um ao outro", file=sys.stderr)
        return 64
    if dentro(backup, origem) or dentro(backup, destino) or "skills" in [p.lower() for p in backup.resolve().parts]:
        print(f"erro: o backup não pode ficar dentro da origem, do destino nem de skills/: {backup}", file=sys.stderr)
        return 64
    cfg_f = destino / "config.json"
    cfg = ler_config(cfg_f)  # inválido: para aqui, antes de copiar qualquer coisa
    marca = destino / MARCA
    feitos = _ler_feitos(marca)
    tmpls = templates_licoes()
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    plano = []      # (item, ação, destino_previsto)
    identicos = []  # itens já byte-idênticos no destino (para marcar como feitos)
    for nome in ITENS:
        src = origem / nome
        if not src.exists() or str(origem_res / nome) in feitos.get(nome, []):
            continue
        dst = destino / nome
        if not dst.exists():
            plano.append((nome, "copiar", dst))
        elif src.is_file() and dst.is_file() and src.read_bytes() == dst.read_bytes():
            identicos.append(nome)
        elif src.is_dir() and dst.is_dir():
            novos, iguais, conf = _plano_dir(src, dst)
            if not novos and not conf:
                identicos.append(nome)
            else:
                plano.append((nome, "mesclar", dst))
                for rel in novos:
                    print(f"  arquivo novo: {src / rel} -> {dst / rel}")
                for rel in conf:
                    print(f"  conflito (mesclar à mão): {dst / rel} (versão antiga irá para {dst / rel}.migrado-{ts})")
        elif nome == "licoes.md" and src.is_file() and dst.is_file() and dst.read_bytes() in tmpls:
            plano.append((nome, "substituir", dst))
        else:
            plano.append((nome, "conflito", _destino_unico(destino, nome, ts)))
    doc = ""
    skill_md = origem.parent / "SKILL.md"
    if skill_md.exists():
        docs = docs_no_texto(skill_md.read_text(encoding="utf-8", errors="replace"))
        doc = docs[0] if docs else ""
    grava_doc = bool(doc) and not doc_id_valido(cfg.get("doc_id"))
    if grava_doc and len(docs) > 1:
        print(f"aviso: {skill_md} cita {len(docs)} Docs diferentes; vale o primeiro. Confira o doc_id em {cfg_f}.", file=sys.stderr)
    rot_id = "idêntico (seria marcado como feito)" if seco else "idêntico (marcado como feito)"
    if not plano and not grava_doc:
        for nome in identicos:
            print(f"{rot_id}: {origem / nome} == {destino / nome}")
        if identicos and not seco:
            with _trava(destino, "migrar"):
                _salvar_feitos(marca, ts, origem_res, [(n, str(origem_res / n)) for n in identicos])
        print(f"nada a migrar (origem {origem} -> destino {destino})")
        if seco and identicos:
            print("seco: nada gravado")
        return 0
    for nome in identicos:
        print(f"{rot_id}: {origem / nome} == {destino / nome}")
    for nome, acao, dst in plano:
        print(f"{acao}: {origem / nome} -> {dst}")
    if grava_doc:
        print(f"config: doc_id do SKILL.md antigo -> {cfg_f} (valor não exibido)")
    if seco:
        print("seco: nada gravado")
        return 0
    destino_existia = destino.exists()
    with _trava(destino, "migrar"):
        feitos_atual = _ler_feitos(marca)
        plano_exec = [(n, a, d) for n, a, d in plano if str(origem_res / n) not in feitos_atual.get(n, [])]
        identicos_exec = [n for n in identicos if str(origem_res / n) not in feitos_atual.get(n, [])]
        grava_doc_exec = bool(doc) and not doc_id_valido(ler_config(cfg_f).get("doc_id"))
        if not plano_exec and not grava_doc_exec:
            if identicos_exec:
                _salvar_feitos(marca, ts, origem_res, [(n, str(origem_res / n)) for n in identicos_exec])
            print(f"nada a migrar (origem {origem} -> destino {destino})")
            return 0
        backup.mkdir(parents=True, exist_ok=True)
        for n in range(10000):
            bk = backup / (f"parceria-gemini-estado-{ts}" if n == 0 else f"parceria-gemini-estado-{ts}-{n}")
            try:
                bk.mkdir(exist_ok=False)
                break
            except FileExistsError:
                continue
        else:
            raise RuntimeError(f"não consegui criar pasta de backup única em {backup}")
        for nome in ITENS:
            src = origem / nome
            if src.is_dir():
                shutil.copytree(src, bk / "origem" / nome)
            elif src.is_file():
                (bk / "origem").mkdir(exist_ok=True)
                shutil.copy2(src, bk / "origem" / nome)
        if destino_existia or any(p.name != ".tmp" for p in destino.iterdir()):
            shutil.copytree(destino, bk / "destino", ignore=shutil.ignore_patterns(".tmp", "*.tmp"))
        destino.mkdir(parents=True, exist_ok=True)
        novos_feitos = [(n, str(origem_res / n)) for n in identicos_exec]
        conflitos = []
        for nome, acao, _dst in plano_exec:
            src = origem / nome
            if acao == "mesclar" and src.is_dir():
                conflitos += _mesclar_dir(src, destino / nome, ts)
            elif src.is_dir():
                res, extra = _copiar_dir_exclusivo(src, destino, nome, ts, tentar_direto=(acao == "copiar"))
                if res == "mesclar":
                    conflitos += extra
                elif res == "conflito":
                    conflitos.append((destino / nome, extra))
            else:
                res, cand = _copiar_arquivo_seguro(src, destino, nome, ts, acao, tmpls)
                if res == "conflito":
                    conflitos.append((destino / nome, cand))
            novos_feitos.append((nome, str(origem_res / nome)))
        _salvar_feitos(marca, ts, origem_res, novos_feitos)
        erro_cfg = None
        if grava_doc_exec:
            try:
                _gravar_config_doc(destino, cfg_f, doc)
            except ConfigInvalido as e:  # estragado por outro processo durante a cópia: o resto já foi migrado
                erro_cfg = e
    print(f"migrado para {destino} (backup: {bk}); a origem não foi alterada.")
    if conflitos:
        print(f"RESUMO: {len(conflitos)} arquivo(s) em conflito pedem mesclagem manual (o do destino foi mantido):")
        for alvo, cand in conflitos:
            print(f"  {alvo}  <-  versão antiga em {cand}")
    if erro_cfg:
        print(f"erro: {erro_cfg} O Doc ID não foi gravado; corrija e rode de novo.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
