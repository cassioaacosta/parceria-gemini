"""Checagens antes de chamar o agy (só stdlib): segredos no pedido, arquivos sensíveis e pastas proibidas no --add-dir/--editar/-f,
e o tamanho real da linha de comando (caracteres UTF-16, teto do Windows).

  python preflight.py PROMPT [--dir D]... [--file F]... [--nomes-diff ARQ] [--home H] [--agy-dir D] [--permitir MOTIVO] [--log ARQ] -- ARGS_DO_AGY...
  python preflight.py --checar-arquivos --file F... [--home H] [--agy-dir D] [--permitir MOTIVO]
  python preflight.py --eh-cota ERR JSON [EXIT]     (exit 0 se cota esgotada/429 em stderr ou campo error; 1 senão, e sempre 1 após timeout)

--nomes-diff ARQ: raiz do repositório e caminhos do diff (relativos a ela), separados por NUL; os arquivos podem não existir mais.
stdout: TAM=<n> (tamanho estimado da linha de comando, com escapes e margem de 256).
Exit: 0 ok; 67 bloqueado (segredo, arquivo sensível, pasta/link proibido ou varredura acima do limite; o motivo vai para o stderr, nunca o valor); 65 -f acima do teto; 66 arquivo ausente; 64 uso/binário.
--permitir MOTIVO libera só achados de conteúdo, nome de arquivo e .gemini/.docker de projeto (nunca pastas proibidas); lista os arquivos
liberados no stderr e grava tipos, arquivos e motivo em --log.
Regex ancoradas por formato de chave real: citar ".env" ou "token" em texto não dispara; um arquivo chamado .env no --add-dir/-f sim.
"""
import base64, bisect, csv, datetime, json, os, re, sys, unicodedata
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
    ("chave de IA", re.compile(_B + r"(?:sk-ant-[A-Za-z0-9_-]{20,}|sk-(?:proj-)?(?=[A-Za-z0-9_-]{0,200}[0-9])(?=[A-Za-z0-9_-]{0,200}[A-Z])[A-Za-z0-9_-]{32,}|hf_[A-Za-z0-9]{30,}"
                                   r"|sk-or-v1-[0-9a-f]{64}|sk-[0-9a-f]{32}(?![A-Za-z0-9_-])|gsk_(?![xX]{6})[A-Za-z0-9]{40,}|xai-(?![xX]{6})[A-Za-z0-9]{60,})")),
    ("token do Mercado Pago", re.compile(_B + r"APP_USR-\d{10,}-\d{6}-[0-9a-f]{32}-\d+")),
    ("chave do Supabase", re.compile(_B + r"(?:sbp_[0-9a-f]{40}|sb_secret_(?![xX]{6})[A-Za-z0-9_-]{20,})")),
    ("token do Notion", re.compile(_B + r"ntn_(?![xX]{6})[A-Za-z0-9]{40,}")),
    ("token da Meta", re.compile(_B + r"EAA(?!AAA)(?=[A-Za-z]{0,80}[0-9])[A-Za-z0-9]{100,}")),
    ("assinatura SAS do Azure", re.compile(r"[?&](?:amp;)?sig=(?![xX]{6})(?:[A-Za-z0-9+/]|%2[BbFf]){40,}(?:=|%3[Dd])")),
    ("chave de API do Google (formato AQ.)", re.compile(_B + r"AQ\.(?=[A-Za-z0-9_-]{0,80}[0-9])(?=[A-Za-z0-9_-]{0,80}[A-Z])[A-Za-z0-9_-]{35,}")),
    ("token do Vault", re.compile(_B + r"hv[sb]\.(?![xX]{6})[A-Za-z0-9_-]{24,}")),
    ("token da Atlassian", re.compile(_B + r"ATATT3x[A-Za-z0-9_=-]{40,}")),
    ("token do Databricks", re.compile(_B + r"dapi[0-9a-f]{32}(?![0-9A-Za-z])")),
    ("token de serviço (Linear, Figma, Perplexity, Replicate ou New Relic)", re.compile(
        _B + r"(?:lin_api_(?![xX]{6})[A-Za-z0-9]{32,}|figd_(?![xX]{6})[A-Za-z0-9_-]{32,}|pplx-(?![xX]{6})[A-Za-z0-9]{40,}|r8_(?![xX]{6})[A-Za-z0-9]{32,}|NRAK-(?![xX]{6})[A-Z0-9]{27})")),
    ("token do Slack", re.compile(_B + r"xox[abposr]-[A-Za-z0-9-]{10,}")),
    ("token do GitLab", re.compile(_B + r"gl(?:pat|rt|dt|ptt|ft|soat)-(?![xX*.]{6})[A-Za-z0-9_-]{20,}")),
    ("token do npm", re.compile(_B + r"npm_(?![xX]{6})[A-Za-z0-9]{36}(?![A-Za-z0-9])")),
    ("segredo de cliente OAuth do Google", re.compile(_B + r"GOCSPX-(?![xX]{6})[A-Za-z0-9_-]{20,}")),
    ("token de acesso do Google", re.compile(_B + r"ya29\.(?![xX]{6})[A-Za-z0-9_-]{20,}")),
    ("chave do Stripe", re.compile(_B + r"(?:sk|rk)_(?:live|test)_(?![xX]{6})[0-9A-Za-z]{20,}")),
    ("token do Shopify", re.compile(_B + r"shp(?:at|ss|ca|pa)_[a-fA-F0-9]{32}")),
    ("token do PyPI", re.compile(_B + r"pypi-AgE[A-Za-z0-9_-]{50,}")),
    ("segredo de webhook do Stripe", re.compile(_B + r"whsec_(?![xX]{6})[A-Za-z0-9+/=]{24,}")),
    ("chave do SendGrid", re.compile(_B + r"SG\.(?![xX]{6})[A-Za-z0-9_-]{16,32}\.[A-Za-z0-9_-]{32,64}(?![A-Za-z0-9_-])")),
    ("token da DigitalOcean", re.compile(_B + r"do[opr]_v1_[a-f0-9]{64}(?![a-f0-9])")),
    ("chave de conta do Azure", re.compile(r"(?i)\bAccountKey=(?:[A-Za-z0-9+/]|\\/){40,}={0,2}")),
    ("webhook do Slack", re.compile(r"hooks\.slack\.com/(?:services|workflows|triggers)/T[A-Z0-9]{5,}/[A-Za-z0-9]{5,}/(?:[A-Za-z0-9]+/)?(?![xX]{6})[A-Za-z0-9]{16,}")),
    ("webhook do Discord", re.compile(r"discord(?:app)?\.com/api/(?:v\d+/)?webhooks/\d{15,}/(?![xX]{6})[A-Za-z0-9_-]{40,}")),
    ("token de bot do Telegram", re.compile(_B + r"(?:bot)?\d{8,10}:AA[A-Za-z0-9_-]{32,34}(?![A-Za-z0-9_-])")),
    ("JWT", re.compile(_B + r"eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
]
# Valores de exemplo que não contam: <...>, $VAR, ${...}, ***, "your...", "example", "changeme"...
# %21, %40...: senha codificada em URL, não modelo. Modelos com %: %VAR%, %s, %(nome)s.
_PH = r"(?![<$*{\[]|%(?!%?[0-9A-Fa-f]{2})|%\d+[sd](?=@)|%%?[A-Za-z_][\w-]*%%?(?=[@\s\x22\x27`<>;,&)/:]|$)|\.\.\.|(?i:your|example|exemplo|placeholder|changeme|dummy|redacted|xxxx|seu_|sua_))"
# Pares de desenvolvimento conhecidos: só estes, e só em localhost/127.0.0.1 exatos, não contam como credencial.
PARES_PADRAO = {("postgres", "postgres"), ("root", "root"), ("admin", "admin"), ("user", "user"), ("test", "test"),
                ("guest", "guest"), ("mysql", "mysql"), ("mongo", "mongo"), ("redis", "redis"), ("minioadmin", "minioadmin")}


class _Filtrado:
    """Regex com um filtro em Python; mesmo contrato de search/finditer de re.Pattern usado em PADROES."""
    def __init__(self, rx, aceita):
        self.rx, self.aceita = rx, aceita

    def finditer(self, s):
        return (m for m in self.rx.finditer(s) if self.aceita(s, m))

    def search(self, s):
        return next(self.finditer(s), None)


def _uri_real(_s, m):
    return not (m["h"].lower() in ("localhost", "127.0.0.1") and (m["u"].lower(), m["p"]) in PARES_PADRAO)


def _basic_real(_s, m):
    """Basic leva usuário:senha em base64; "Basic authentication" num texto não."""
    v = m["b"].rstrip("=")
    try:
        t = base64.b64decode(v + "=" * (-len(v) % 4)).decode("utf-8")
    except ValueError:
        return False
    return ":" in t and t.isprintable()


# --- atribuições (NOME=valor, nome: valor, "nome": "valor", $env:NOME = "valor", nome := "valor") ---
# Regra: valor entre aspas dado a um nome sensível é segredo, a não ser que o próprio valor seja reconhecível como exemplo, modelo,
# referência, rótulo ou nome de variável. As isenções olham o valor inteiro: uma palavra de rótulo no meio de uma senha não isenta.
# Sem aspas, NOME=valor no início da linha segue a mesma regra; nos demais casos (código, YAML, texto) o valor precisa ter cara de senha.
# A regex só acha o nome; quem decide é _atribuicao.
_AMBIENTE = (r"PROD|PRODUCTION|PRODUCAO|DEV|DEVELOPMENT|HML|HOMOLOG|HOMOLOGACAO|STAGING|STAGE|STG|QA|UAT|TESTE?|LOCAL|LIVE|SANDBOX|MASTER|ADMIN|ROOT|BACKUP"
             r"|B64|BASE(?:64)?|HEX|PEM|V\d*")
_SUF_AMB = r"(?:_(?:" + _AMBIENTE + r"))*$"  # ambiente, cópia ou formato no fim do nome, em qualquer ordem: DB_PASS_PROD, KEY_PROD_B64
_SUF = r"(?:_(?:" + _AMBIENTE + r"|KEY|VALUE|MAIN|OLD|NEW|PRIMARY|SECONDARY|DEFAULT|\d+|[A-Z]))*$"  # PASS_1 e RENDER_PASS_MAIN também são código
_MARCA = (r"gemini|openai|anthropic|claude|google|aws|azure|stripe|sendgrid|maps|supabase|firebase|mistral|groq|deepseek|huggingface|hf|twilio|mailgun"
          r"|resend|cloudflare|github|llm|jwt|hmac|aes|app")
# O (?=[...]) só poupa tempo: letras com que os nomes abaixo começam (ſ equivale a s).
_NOME_RX = re.compile(r"(?=[A-HJLMOPRSTa-hjlmoprstſ])(?i:(?:passw(?:or)?d|pass|senha|secret|api[_-]?key|(?:access|auth)[_-]?token|access[_-]?key"
                      r"|token|pwd|passphrase|(?:encryption|signing|private|master|service[_-]?role|account|session|" + _MARCA + r")[_-]?key)[\w-]*)")
_FECHA = r"\\?[\"'`]?\]?\*{0,2}[ \t]*"  # fecha "nome", \"nome\", ["nome"] ou **nome**
_OPS = (re.compile(_FECHA + r"(?:=>|:=|=(?![=>~])|:(?!:)(?:\*\*)?)(?P<esp>\s{0,80})"),
        re.compile(_FECHA + r":[ \t]*[A-Za-z_][\w.\[\]|?, ]{0,40}?=(?![=>~])(?P<esp>\s{0,80})"))  # com tipo: password: str = "..."
_ABRE_ASPAS = re.compile(r"[rRbBuUfF]{0,2}(\\?)([\"'`])")
_SEM_ASPAS_ENV = re.compile(r"[^\s'\"]{1,4000}")  # tetos: arquivo sem quebra de linha não pode custar tempo quadrático
_CORPO = {q: re.compile(r"(?:\\[^\n]|[^\\\n" + q + r"]){0,4000}") for q in "\"'`"}
_CORPO_ESC = {q: re.compile(r"[^\n]{0,4000}?(?=\\" + q + ")") for q in "\"'`"}
_LINHA = re.compile(r"[^\n]{0,4000}")
_SEM_ASPAS = re.compile(r"(?:[^\s\"'`;,&|<>(){}\[\]\\]|&(?![\w.%\[\]-]{1,80}=|&)){1,4000}")  # & não separa, salvo ?a=1&b=2 e a && b
_BLOCO = re.compile(r"[|>][+\d-]{0,2}[ \t]{0,20}(?:#[^\n]{0,200})?\r?\n(?:[+-]?[ \t]{0,80}\r?\n){0,3}[+-]?[ \t]{1,80}(?P<v>\S{1,4000})")  # YAML: senha: | e o valor na linha de baixo
_BLOCO_MAIS = re.compile(r"[^\n]{0,4000}(?:\r?\n-[^\n]{0,4000}){0,5}\r?\n\+[ \t]{1,80}(?P<v>\S{1,4000})")  # diff: a linha "+" que troca a "-" do bloco
_INI_LINHA = re.compile(r"[+-]?[ \t]*(?:-[ \t]+)?(?:(?:export|set|ENV|ARG)[ \t]+|\$env:)?$", re.I)  # +/- de diff, item de lista YAML
_CERTO = r"PASSWORD|PASSWD|SECRET|API_?KEY|ACCESS_TOKEN|AUTH_TOKEN|ACCESS_KEY(?!_ID)|(?:^|_)SENHA" + _SUF + r"|(?:^|_)PASS" + _SUF_AMB
_MAIUSC_CERTO = re.compile(_CERTO)
_MAIUSC_SENS = re.compile(_CERTO + r"|(?:^|_)PASS" + _SUF + r"|(?:^|_)SENHA_")  # a mais: PASS_1, SENHA_BANCO, só com valor forte
# minúsculas/camelCase: palavra inteira (não secretary). No fim ou com sufixo de ambiente vale a regra geral; com outro sufixo
# (secretDate, SecretHeaderNotFound, api_keys) o valor precisa ter cara de senha
_MINUSC_SENS = re.compile(r"(?:PASSWORD|PASSWD|SECRET|API_?KEY|ACCESS_?TOKEN|AUTH_?TOKEN|ACCESS_?KEY|(?:^|_)SENHA)S?(?:_|$)|(?:^|_)PASS" + _SUF)
_MINUSC_FIM = re.compile(r"PASS" + _SUF_AMB + r"|(?:PASSWORD|PASSWD|SENHA|SECRET|API_?KEY|ACCESS_?TOKEN|AUTH_?TOKEN|ACCESS_?KEY)" + _SUF)
# Nomes que também são comuns em código (token, pwd, private_key): só contam com valor que tenha cara de senha ou chave
_AMBIGUO = re.compile(r"(?:^|_)(?:TOKEN|PWD|PASSPHRASE|(?:ENCRYPTION|SIGNING|PRIVATE|MASTER|SERVICE_ROLE|ACCOUNT|SESSION|" + _MARCA.upper() + r")_?KEY)" + _SUF)
_CAMINHO_AMB = re.compile(r"~?/[^/]+/|~/|\.{1,2}[\\/]|\\\\|[A-Za-z]:[\\/]|#[0-9a-fA-F]{3,8}$")  # PWD=/home/user1/projeto, color_token = "#1a2b3c"
_NUNCA = re.compile(r"_(?:HASH|FILE|PATH|HEADER|NAME)$")
# Sufixos de configuração: o valor só conta se tiver cara de senha (SECRET_KEY_TTL=3600 não, SECRET_VERSION="<senha>" sim)
_SO_FORTE = re.compile(r"_(?:DIR|ROUTE|ENDPOINT|URL|URI|LENGTH|MIN|MAX|TTL|EXPIRES(?:_IN|_AT)?|EXPIRY|EXPIRATION|LABEL|PLACEHOLDER|HINT|TITLE"
                       r"|MESSAGE|MSG|ERROR|SUBJECT|TEMPLATE|REGEX|PATTERN|POLICY|FIELD|PARAM|ENABLED|REQUIRED|TYPE|ALGORITHM|ALGO|PREFIX|ARN"
                       r"|REF|VERSION|INPUT|SELECTOR|CONFIRMATION|STRENGTH|VALIDATOR|VALIDATION|MANAGER|PROVIDER|SOURCE|SCOPE|CLASS|ID|COUNT)$")
_EXPR = re.compile(r"os\.environ|os\.getenv|getenv|environ\.|process\.env|self\.|config\.|settings\.")
# Partes preenchidas em tempo de execução: ${X}, {{ x }}, {x}, $(cmd), %(x)s, %s, $VAR, %VAR%, <sua chave>
_MODELO = re.compile(r"\$?\{\{(?:(?!\{\{|\}\}).)*\}\}|\$\{[^{}]*\}|\$\([^()]+\)|^\$\([^()]*$|\{\w*\}|%\(\w+\)s|(?<![A-Za-z0-9])%s|(?<![A-Za-z0-9])\$[A-Z_]{3,}(?![a-z0-9])|%[A-Z_]{3,}%|(?<![A-Za-z0-9])<[^<>]*>")
_VARIAVEL = re.compile(r"\$(?:\d|\w+(?:(?:->|::|\.)\w+|\[[^\]]*\])*)|\[[\w=, -]*\]")
_REGEX = re.compile(r"\(\?[:=!<iP]|\\[wdsbWDSB][+*{\]?]|^\^(?=.*(?:\\[wdsbWDSB]|\[[^\]]+\][*+{?$]|\.[*+]|\)\{\d)).*\$$")
_MASCARA = re.compile(r"[*xX.•·#=+_/-]+|\.\.\.\w{0,6}")
_EXEMPLO = re.compile(r"(?:^|-)(?:examples?|(?:api)?examplekey|exemplo|placeholder|change-?me(?:-\d{1,3})?|dummy|redacted|x{4,}|replace-?me|unused"
                      r"|not-(?:needed|used|set|required|real|a))(?:-|$)")
_REFER = re.compile(r"(?i)arn:[\w-]+:|vault:[\w/-]+(?:#[\w-]+)?$|op://|ref\+\w+://|secretsmanager:|ssm:/|keyvault/|projects/[\w-]+/secrets/")
_CAMINHO = re.compile(r"(?:\.{0,2}|~)/(?:[a-z\d_.-]+/?|[\w.@-]+(?:/[\w.@-]+)+/?)$|[A-Za-z]:[\\/][\w\\/ .-]+$")
_URL_COM_TOKEN = re.compile(r"(?i)[?&#][\w-]*(?:token|key|sig|secret|code|pass)[\w-]*=[^&\s]{8,}")
_TECNICO = re.compile(r"(?i)(?:(?:hmac)?sha|md|base|utf|u?int|float|bytes?|hash|aes|rsa|[hrep]s|curve|x|p|oauth|argon|pbkdf|http|ipv|v)\d+"
                      r"|ed25519|secp\d+[kr]\d|i18n|l10n|a11y|k8s|e2e|b2b|2fa")
# Rótulos: {"password": "Password"}, 'auth.fields.password', "required|min:8". Todas as palavras precisam estar em CREDENCIAL ou GENERICAS,
# com ao menos uma de CREDENCIAL; TIPOS vale sozinha.
CREDENCIAL = set("""password passwords passwd pass senha senhas secret secrets segredo key keys chave token tokens auth bearer credential credentials
creds cred contrasena clave passwort kennwort wachtwoord losenord adgangskode passord salasana parola haslo heslo jelszo sifre motdepasse""".split())
GENERICAS = set("""access api client user username usuario name nome field fields label labels form input text id new old current nova novo atual
confirm confirmation confirmed repeat reset forgot change challenge login signin signup register email invalid incorrect wrong missing min max length
string number null none default test db app own gateway type value hint title header button page messages translation""".split())
TIPOS = set("required obrigatorio obrigatoria opcional optional nullable undefined encrypted hashed fallback".split())
# Palavras que marcam uma frase entre aspas como mensagem ao usuário, e não como senha com espaços
MENSAGEM = set("""must should please enter type choose digite informe insira deve precisa invalid invalida incorrect required obrigatorio obrigatoria forgot
show hide characters caracteres wrong mismatch expected missing failed cannot""".split())
SENHA_EM_OUTRAS_ESCRITAS = ("парол", "密码", "密碼", "パスワード", "비밀번호", "كلمة", "סיסמ", "κωδικ", "पासवर्ड", "รหัสผ่าน")


def _segmentos(nome):
    """api_key, api-key e apiKey viram ["api", "key"]."""
    return [x.lower() for x in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[^\W\d_A-Z]+|\d+", nome)]


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))


def _misturado(v):
    """Letras e dígitos embaralhados como em senha ou chave. Nomes de código (user1_token, sha256_hash, Uint8Array) não contam."""
    for seg in re.split(r"[\W_]+", v):
        r = seg
        for m in reversed(list(_TECNICO.finditer(seg))):
            i = m.start()
            if (i == 0 or (seg[i - 1].islower() and seg[i].isupper())) and not seg[m.end():m.end() + 1].isdigit():
                r = r[:i] + r[m.end():]
        if re.search(r"[^\W\d_]", r) and (re.search(r"\d[a-z]|\d{2}", r) or len(re.findall(r"\d", r)) >= 3):
            return True
    return False


def _chave_longa(v):
    """Chave em base64 com poucos dígitos espalhados, que _misturado não vê. Nome de classe ou pasta é feito de palavras: tem trechos longos em minúsculas."""
    if len(v) < 32 or not re.fullmatch(r"[A-Za-z0-9+/_-]+={0,2}", v) or not re.search(r"[A-Z]", v) or len(re.findall(r"[a-z]", v)) < 4:
        return False
    if v.endswith("="):
        return True
    if not re.search(r"\d", v) or (v.count("/") > 3 and max(map(len, v.split("/"))) <= 12):
        return False
    return 3 * sum(map(len, re.findall(r"[a-z]{4,}", v))) < len(v)


def _forte(v):
    """Evidência no próprio valor, exigida quando nome e sintaxe não bastam (valor sem aspas em código, YAML ou texto)."""
    v = re.sub(r"[!?]\.", ".", v)  # this.campo!.value
    if len(v) < 8 or re.fullmatch(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", v):
        return False
    if v.isdigit() or _misturado(v):
        return True
    if re.fullmatch(r"[A-Za-z0-9][\w!@#$%^&*+-]*", v) and all(re.search(c, v) for c in ("[A-Z]", "[a-z]", r"\d", "[!@#$%^&*]")):
        return True  # StrongPass9!
    return bool(re.search(r"[A-Za-z0-9][!@#$%^&][A-Za-z0-9]", v) and (re.search(r"\d", v) or (re.search("[a-z]", v) and re.search("[A-Z]", v))) and "#" not in v)


def _exemplo(v):
    segs = _segmentos(v)
    junto = "-".join(segs)
    achou = _EXEMPLO.search(junto) or re.match(r"(?i)(?:seu|sua)[_-]", v) or (
        any(x == "your" or (x[:4] == "your" and x[4:] in CREDENCIAL | {"apikey"}) for x in segs) and re.search("|".join(CREDENCIAL), junto))
    if not achou:
        return False
    if re.search(r"(?<![A-Z])EXAMPLE(?:KEY)?$|[A-Za-z0-9]EXAMPLEKEY$", v):  # convenção das chaves fictícias da documentação da AWS
        return True
    resto = _EXEMPLO.sub("-", junto)
    return not (re.search(r"[!@#$%^&*+=?]", v) or _misturado(resto) or re.search(r"\d{3}", resto))


def _rotulo(v):
    if not _sem_acento(v).isascii():  # tradução em outra escrita (parola e contraseña, sem acento, estão em CREDENCIAL)
        return all(c.isalpha() or c in " :…" for c in v) and any(p in v.lower() for p in SENHA_EM_OUTRAS_ESCRITAS)
    if re.fullmatch(r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*_(?:PASSWORD|KEY|TOKEN|SECRET|PASS|SENHA|CREDENTIALS)", v):  # nome de variável de ambiente
        return not re.search(r"\d{2}", v)
    v = re.sub(r"(?i)\b(?:min|max|length|size)[:=]\d{1,3}\b", "min", _sem_acento(v))
    if not re.fullmatch(r"[#.]?[A-Za-z]+(?:[_.:/,|-]+[A-Za-z]+)*[:*?.…|,]*", v):
        return False
    segs = _segmentos(v)
    return (len(segs) == 1 and segs[0] in TIPOS) or (all(x in CREDENCIAL or x in GENERICAS or x in TIPOS for x in segs)
                                                     and any(x in CREDENCIAL or x in TIPOS for x in segs))


def _mensagem(v):
    """Frase entre aspas que fala de senha ou instrui o usuário, sem nenhuma palavra com cara de senha."""
    palavras = v.split()
    if any(_forte(p) or (len(p) > 5 and _misturado(p)) for p in (x.strip(".,:;!?()") for x in palavras)):
        return False
    return _rotulo("".join(palavras)) or any(p in CREDENCIAL or p in MENSAGEM for x in palavras for p in _segmentos(_sem_acento(x)))


def _inofensivo(v):
    """O valor inteiro é exemplo, modelo, máscara, expressão regular, caminho/URL ou referência a cofre."""
    r = _MODELO.sub(lambda m: m.group() if _misturado(m.group()) else "", v)
    if r != v:
        return not _misturado(r) and (len(r) < 8 or _inofensivo(r) or _rotulo(r))
    if _MASCARA.fullmatch(v) or _REFER.match(v) or _REGEX.search(v) or _exemplo(v):
        return True
    if re.match(r"(?i)https?://", v):
        return not _URL_COM_TOKEN.search(v)
    return bool(_CAMINHO.match(v) or _VARIAVEL.fullmatch(v)) and not _misturado(v)


def _classe(nome):
    """(sensível, ambíguo, só vale valor forte) do nome de uma variável."""
    maiusc = nome == nome.upper()
    n = nome.replace("-", "_") if maiusc else "_".join(_segmentos(nome)).upper()
    ambiguo = not (_MAIUSC_SENS if maiusc else _MINUSC_SENS).search(n)
    if (ambiguo and not _AMBIGUO.search(n)) or _NUNCA.search(n) or (not maiusc and n.endswith("KEY_ID")):
        return False, False, True
    return True, ambiguo, bool(ambiguo or _SO_FORTE.search(n) or not (_MAIUSC_CERTO if maiusc else _MINUSC_FIM).search(n))


def _senha_solta(v, so_forte=False):
    """O valor, isolado, é segredo? Usado onde não há NOME=valor: par name/value, XML, curl -u, SQL, setPassword()."""
    if len(v) < 8 or _inofensivo(v) or _rotulo(v) or (re.search(r"\s", v) and _mensagem(v)):
        return False
    return not so_forte or (_forte(v) and not v.isdigit()) or _chave_longa(v)


def _par(s, m):
    """name: DB_PASSWORD + value: ... (Kubernetes, ECS, XML de configuração), em qualquer ordem."""
    nome = m["n"].strip("-.")
    sensivel, ambiguo, so_forte = _classe(nome.replace(".", "_"))
    if not sensivel:
        return False
    x = _PAR_DEPOIS.match(s, m.end()) or _PAR_ANTES.search(s[max(0, m.start() - 600):m.start()])
    v = x and next((g for g in x.group("a", "b", "c", "d", "e", "f") if g), "")
    if not v or (ambiguo and not _chave_longa(v) and _CAMINHO_AMB.match(v)):
        return False
    return _senha_solta(v, so_forte or nome != nome.upper())


def _atribuicao(s, m):
    ini = m.start()
    while ini > 0 and m.start() - ini < 64 and (s[ini - 1].isalnum() or s[ini - 1] in "_-"):
        ini -= 1
    nome = s[ini:m.end()]
    ini += len(nome) - len(nome.lstrip("-"))  # --password=... e linha "-" de diff
    nome = nome.strip("-")
    maiusc, ops = nome == nome.upper(), [op for op in (rx.match(s, m.end()) for rx in _OPS) if op]
    if not ops:  # o mais comum em código: poupa a análise do nome
        return False
    sensivel, ambiguo, so_forte = _classe(nome)
    if not sensivel:
        return False
    for op in ops:
        v = _valor(s, op, maiusc, ini)
        longa = v and ambiguo and _chave_longa(v)
        if v and ambiguo and not longa and _CAMINHO_AMB.match(v):
            continue
        if v and (not so_forte or longa or (_forte(v) and not v.isdigit())):
            return True
    return False


def _valor(s, op, maiusc, ini):
    """O valor atribuído, se a regra o considerar segredo; senão None."""
    pos = op.end()
    aspas = _ABRE_ASPAS.match(s, pos)
    if aspas:
        q, a = aspas[2], aspas.end()
        corpo = (_CORPO_ESC if aspas[1] else _CORPO)[q].match(s, a)
        if corpo and not aspas[1] and s[corpo.end():corpo.end() + 1] != q and len(corpo.group()) < 4000:  # aspas sem fechar
            corpo = None
        if not corpo and maiusc:  # .env com aspas sem fechar
            corpo = _LINHA.match(s, a)
        v = corpo.group().rstrip("\r") if corpo else ""
        if len(v) < 8 or (v[0] in " +,;)&|.\"'" and v[-1] in " +,;(&|.=\"'" and not (_forte(v) or _misturado(v))):  # sobra de "a='" + b + "'"
            return None
        if q == "`":  # `código` citado em texto
            return v if _forte(v) and not _inofensivo(v) else None
        return None if _inofensivo(v) or (_mensagem(v) if re.search(r"\s", v) else _rotulo(v)) else v
    if "\n" in op["esp"]:
        return None
    sinal = op.group()[:len(op.group()) - len(op["esp"])]
    nl = s.rfind("\n", max(0, ini - 256), ini)
    if maiusc and sinal.endswith("=") and (nl >= 0 or ini <= 256) and _INI_LINHA.match(s, nl + 1, ini):  # estilo .env
        mv = _SEM_ASPAS_ENV.match(s, pos)
        v = mv.group().rstrip(";,") if mv else ""
        chamada = re.match(r"([A-Za-z_][\w.]*[(\[])[\w.,=()\[\]]*$", v)
        if len(v) < 8 or _EXPR.match(v) or v[0] in "({" or (re.fullmatch(r"\[[\w., -]*\]?", v) and not _misturado(v)) or _inofensivo(v) or (chamada and not _misturado(v)):
            return None
        if op["esp"] and not _forte(v):  # espaços em volta do "=": código, e outro identificador (default_password, cfg.api_key) não é valor
            if _rotulo(v) or re.fullmatch(r"[a-z]+[A-Za-z]*(?:[_.][A-Za-z0-9]+)+|[a-z]+(?:[A-Z][a-z0-9]+)+|(?:[A-Za-z_]\w*\.)+\w+|[A-Z0-9]+(?:_[A-Z0-9]+)+", v):
                return None
        return v
    bloco = _BLOCO.match(s, pos) if sinal.endswith(":") else None
    if bloco:
        mais = _BLOCO_MAIS.match(s, bloco.end()) if s[s.rfind("\n", 0, bloco.start("v")) + 1] == "-" else None
        for v in (m["v"].strip("\"'") for m in (bloco, mais) if m):
            if (_forte(v) or _chave_longa(v)) and not _inofensivo(v):
                return v
        return None
    mv = _SEM_ASPAS.match(s, pos)
    if not mv or s[mv.end():mv.end() + 1] in tuple("([{<"):
        return None
    v = mv.group().rstrip(".:*?")
    v = v if _forte(v) else v.rstrip(".:*!?")
    return v if (_forte(v) or _chave_longa(v)) and not _inofensivo(v) else None


# Nome e valor em campos separados: name: DB_PASSWORD + value: ... (YAML, JSON, XML, Terraform), com aspas escapadas ou não
# Os dois campos têm de ser do mesmo item: marcador de lista ("- "), chave ou "---" entre eles encerra a busca.
_ASP = r"(?:\\?[\"'])?"
_VAL = (r"(?:\\\"(?P<e>[^\"\n]{0,4000}?)\\\"|\\'(?P<f>[^'\n]{0,4000}?)\\'|\"(?P<a>(?:\\[^\n]|[^\"\\\n]){0,4000})\"|'(?P<b>(?:\\[^\n]|[^'\\\n]){0,4000})'"
        r"|[|>][+-]?[ \t]{0,20}\r?\n[+-]?[ \t]{1,80}(?P<d>[^\s\"']{1,4000})|(?P<c>[^\s\"',}<>\\]{1,4000}))")
_CHAVE_VALOR = _ASP + r"value" + _ASP + r"[ \t]{0,40}[:=][ \t]{0,40}" + _VAL
_ENTRE = r"[ \t]{0,40}(?:,[ \t]{0,40})?(?:#[^\n]{0,200})?(?:\r?\n%s(?:#[^\n]{0,200})?){0,3}"  # %s: começo de linha, com ou sem + e - de diff
_DEPOIS = _ENTRE % r"(?:\+?[ \t]{0,80}|-(?:[ \t]{2,80})?)"
_OUTRO = (r"(?!" + _ASP + r"(?:name|key|value)\b)" + _ASP + r"[A-Za-z][\w.-]{0,40}" + _ASP + r"[ \t]{0,9}[:=][ \t]{0,9}"
          r"(?:\\?\"[^\"\n]{0,200}\"|\\?'[^'\n]{0,200}'|[^\s\"',{}\[\]<>]{1,200})")  # campo no meio: "type":"x"
_INI = r"(?:(?<![\w-])|(?m:(?<=^-)))"  # começo de palavra, também logo após o "-" de linha removida no diff
_PAR_NOME = re.compile(r"(?i)" + _INI + r"(?:name|key)" + _ASP + r"[ \t]{0,40}[:=][ \t]{0,40}" + _ASP + r"/?(?:[\w.-]{1,40}/){0,6}(?P<n>[A-Za-z][\w.-]{2,80})" + _ASP)
_PAR_DEPOIS = re.compile(r"(?i)" + _DEPOIS + r"(?:" + _OUTRO + _DEPOIS + r"){0,4}" + _INI + _CHAVE_VALOR)
_PAR_ANTES = re.compile(r"(?i)(?<![\w-])" + _CHAVE_VALOR + _ENTRE % r"\+?[ \t]{0,80}" + _ASP + r"$")
_XML = re.compile(r"<(?P<n>[A-Za-z][\w.:-]{2,64})(?:\s[^<>]{0,200})?>\s{0,80}(?:<!\[CDATA\[\s{0,9}(?P<w>(?:(?!\]\]>)\S){8,400})\s{0,9}\]\]>|(?P<v>[^<>\s]{8,400}))\s{0,80}</(?P=n)>")
_CURL = re.compile(r"\bcurl\b(?:(?!&&|\|)[^\n\\]|\\\r?\n|\\.){0,800}?\s(?:-[A-Za-z]{0,8}u[ =]{0,3}|--user[ =]{1,3})" + _ASP + r"[^\s:\"']{0,64}:(?P<v>(?:[^\s\"'\\]|\\(?![\"'\r\n])){8,200})")
_MYSQL = re.compile(r"\b(?:mysql(?:dump|admin)?|mariadb(?:-dump)?)\b[^\n|;&]{0,200}?\s-p[\"']?(?P<v>[^\s\"'-][^\s\"']{7,200})")
_SSHPASS = re.compile(r"\bsshpass\s{1,9}(?:-[a-oq-zA-Z]\s{1,9}){0,3}-p[ \t]{0,9}[\"']?(?P<v>[^\s\"']{8,200})")
_OPCAO = re.compile(r"(?i)(?<![\w-])--?(?:[a-z0-9]{1,20}[_-]){0,3}(?:password|passwd|passphrase|senha|secret|token|api-?key|access-?key|secret-?key)"
                    r"(?:[\"']?(?:[ \t]{1,9}|,\s{0,9})(?:\"(?P<a>(?:\\[^\n]|[^\\\"\n]){8,400})\"|'(?P<b>[^'\n]{8,400})')|[ \t]{1,9}(?P<c>[^\s\"'-][^\s\"']{7,399}))")  # --password X e ["--password", "X"]; com "=" quem vê é _atribuicao
# Nome com espaço, em texto comum: "API key: ...", "Chave de API: ...", "Senha do banco (prod): ...". Só valor com cara de senha ou chave
_FRASE = re.compile(r"(?i)" + _INI + r"(?:(?:api|access|secret|private|encryption|signing|master|" + _MARCA + r")[ \t]{1,3}(?:(?:api|access|secret)[ \t_-]{1,3})?keys?"
                    r"|chaves?[ \t]{1,3}(?:d[aeo][ \t]{1,3})?(?:api|acesso|secreta|privada|mestra|criptografia|" + _MARCA + r")(?:[ \t]{1,3}[\w.-]{1,30}){0,3}"
                    r"|(?:senha|password|passphrase|segredo|secret|token)[ \t]{1,3}(?:d[aeo]s?|para|for|of)(?:[ \t]{1,3}[\w.-]{1,30}){1,4})"
                    r"(?:[ \t]{0,3}\([^()\n]{1,40}\))?[\"'`*_]{0,3}[ \t]{0,3}[:=][*_]{0,2}[ \t]{0,9}`?"
                    r"(?:\"(?P<a>(?:\\[^\n]|[^\\\"\n]){8,400})\"|'(?P<b>[^'\n]{8,400})'|(?P<c>[^\s\"'`]{8,400}))")
_LINK_MD = re.compile(r"\[[^\]\n]*\]\((https?://[^\s)]+)\)[.,;:]?")
_SQL = re.compile(r"(?i)\b(?:(?:CREATE|ALTER)\s{1,9}(?:USER|ROLE|LOGIN)|GRANT\s[^;\n]{1,200}?\sTO)\s(?:[^;'\"`]|'[^'\n]{0,80}'|\"[^\"\n]{0,80}\"|`[^`\n]{0,80}`){1,200}?"
                  r"\b(?:IDENTIFIED\s{1,9}(?:WITH\s{1,9}\S{1,40}\s{1,9})?BY|PASSWORD)\s{0,9}(?:=|PASSWORD\b)?\s{0,9}(?P<q>['\"])(?P<v>[^'\"\n]{8,200})(?P=q)")
_SETTER = re.compile(r"(?i)set_?[a-z_]{0,20}?(?:password|passwd|senha|secret|api_?key|token)\(\s{0,9}(?P<q>[\"'])(?P<v>[^\"'\n]{8,400})(?P=q)")


def _elemento(_s, m):
    v, (sensivel, ambiguo, _) = m["w"] or m["v"], _classe(m["n"].split(":")[-1].replace(".", "_"))
    return sensivel and not (ambiguo and not _chave_longa(v) and _CAMINHO_AMB.match(v)) and _senha_solta(v, True)


def _opcao(_s, m):
    v = m["a"] or m["b"] or m["c"]
    return (_chave_longa(v) or not _CAMINHO_AMB.match(v)) and _senha_solta(v, True)


def _frase(_s, m):
    v = m["a"] or m["b"] or m["c"]
    link = _LINK_MD.fullmatch(v)
    return not _EXPR.match(v) and not (link and _inofensivo(link[1])) and _opcao(_s, m)


PADROES += [
    ("atribuição de segredo (.env, código, JSON ou YAML)", _Filtrado(_NOME_RX, _atribuicao)),
    ("segredo em par name/value", _Filtrado(_PAR_NOME, _par)),
    ("segredo em elemento XML", _Filtrado(_XML, _elemento)),
    ("senha em curl -u", _Filtrado(_CURL, lambda _s, m: _senha_solta(m["v"]))),
    ("senha em mysql -p", _Filtrado(_MYSQL, lambda _s, m: _senha_solta(m["v"], True))),
    ("senha em sshpass -p", _Filtrado(_SSHPASS, lambda _s, m: _senha_solta(m["v"]))),
    ("senha em opção de comando (--password X)", _Filtrado(_OPCAO, _opcao)),
    ("chave ou senha em texto (API key: X)", _Filtrado(_FRASE, _frase)),
    ("senha em comando SQL", _Filtrado(_SQL, lambda _s, m: _senha_solta(m["v"]))),
    ("senha em chamada setPassword()", _Filtrado(_SETTER, lambda _s, m: (_chave_longa(m["v"]) or not _CAMINHO_AMB.match(m["v"])) and _senha_solta(m["v"], True))),
    ("credencial em URI (usuário:senha@host)", _Filtrado(re.compile(
        r"(?i)\b[a-z][a-z0-9+.-]{1,20}://(?P<u>[^\s:/@'\"<>]{0,64}):" + _PH +
        r"(?!(?:pass|password|senha|secret|pwd)@)(?P<p>[^\s/@'\"<>]{3,})@(?P<h>[A-Za-z0-9.-]+)"), _uri_real)),
    ("cabeçalho Authorization: Bearer", re.compile(r"(?i)\bAuthorization[\"']?\s*:\s*[\"']?(?:Bearer|Token)\s+" + _PH + r"[A-Za-z0-9._~+/=-]{20,}")),
    ("cabeçalho Authorization: Basic", _Filtrado(re.compile(
        r"(?i)\bAuthorization[\"']?\s*:\s*[\"']?Basic\s+(?P<b>[A-Za-z0-9+/]{6,}={0,2})(?![A-Za-z0-9+/=])"), _basic_real)),
]


def achar(texto):
    """[(tipo, posição)] dos padrões presentes no texto."""
    texto = texto.replace("\ufeff", "\n")  # BOM no início do arquivo não esconde a 1ª linha
    return [(tipo, m.start()) for tipo, rx in PADROES for m in [rx.search(texto)] if m]


def achar_todos(texto):
    """Como achar, mas com todas as ocorrências: quem libera um diff precisa ver cada arquivo que será enviado."""
    texto = texto.replace("\ufeff", "\n")
    return [(tipo, m.start()) for tipo, rx in PADROES for m in rx.finditer(texto)]


def _corte(texto, pos):
    """Ponto de corte até 4 KB antes de pos, num fim de linha ou num espaço: um valor partido ao meio não é o que está no arquivo."""
    if pos >= len(texto):
        return len(texto)
    for c in "\n ":
        j = texto.rfind(c, pos - 4096, pos)
        if j >= 0:
            return j + 1
    return pos


def achar_em_blocos(texto):
    """achar para texto grande, em blocos sobrepostos: uma linha de vários MB não pode custar tempo quadrático."""
    tipos, ini, fim = {}, 0, 0
    while fim < len(texto):
        fim = _corte(texto, ini + BLOCO + SOBRA)
        for tipo, pos in achar(texto[ini:fim]):
            tipos.setdefault(tipo, ini + pos)
        ini = _corte(texto, ini + BLOCO)
    return list(tipos.items())


EXC_NOME = (".example", ".sample", ".template")
PULAR = {".git", "node_modules", ".venv", "venv", "__pycache__", ".tox", ".mypy_cache"}
# Pastas de build: nomes são checados, mas não contam para o limite nem têm o conteúdo lido.
BUILD = {"dist", "build", "target", ".next", "vendor"}
MAX_ENTRADAS = 20000
TEXTOS = (".md", ".txt", ".csv", ".tsv", ".json", ".sql", ".html", ".xml", ".log")  # onde ficha e planilha costumam estar
DOCUMENTOS = (".pdf", ".docx", ".xlsx", ".pptx", ".doc", ".xls", ".ppt", ".odt", ".ods", ".zip", ".7z", ".rar", ".db", ".sqlite",
              ".png", ".jpg", ".jpeg", ".webp", ".heic", ".tif", ".tiff")
BLOCO = 256 * 1024  # texto maior é varrido em blocos sobrepostos
SOBRA = 12 * 1024
MAX_BYTES_CONTEUDO = 20 * 1024 * 1024
MAX_BYTES_PDF = 4 * 1024 * 1024  # à parte: PDF sem byte nulo no começo não pode gastar a cota do texto nem bloquear
MAX_ARQ_F = 100 * 1024  # teto pré-leitura de -f (32767 UTF-16 <= 98301 bytes UTF-8)
CREDENCIAIS = {".ssh", ".aws", ".gnupg", ".kube"}  # bloqueio duro em qualquer lugar
FERRAMENTAS = {".gemini", ".docker"}  # duro só como filhos diretos de HOME; num projeto, liberável
NOMES_EXATOS = {".env", "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "credentials.json", ".npmrc", ".netrc", "_netrc",
                ".pgpass", "pgpass.conf", ".htpasswd", ".credentials.json", "id_ecdsa_sk", "id_ed25519_sk", ".pypirc", ".git-credentials", ".envrc", "secrets.yaml", "secrets.yml"}
EXTENSOES = (".pem", ".key", ".p12", ".pfx", ".ppk", ".kdbx", ".kdb", ".jks", ".keystore")
# Só esgotamento declarado (ou HTTP 429); "quota project", "rate limit info" e parecidos não trocam o modelo.
_NAO_FALSO = r"(?![\"']?\s*[:=]\s*[\"']?(?:false|no\b|0))"
COTA_RE = re.compile(
    r"RESOURCE_EXHAUSTED|"
    r"quota[\s_-]*(?:limit[\s_-]*)?(?:(?:has|have|was|is|been|already)\s+){0,3}(?:exceeded|exhausted|reached|depleted)" + _NAO_FALSO + "|"
    r"(?:exceeded|exhausted|reached|hit|out of|insufficient)[\s_-]+(?:\w+\s+){0,4}quota(?![\s_-]*(?:project|info|user))" + _NAO_FALSO + "|"
    r"rate[\s._-]?limit[\s._-]*(?:(?:has|was|is|been)\s+){0,2}(?:exceeded|hit|reached)" + _NAO_FALSO + r"|(?<!not )rate[\s-]limited|"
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


def _partes(p):
    return {x.lower() for x in Path(p).parts}


def _casas(home):
    return {c for c in (home, os.environ.get("USERPROFILE", ""), os.path.expanduser("~")) if c} if home else set()


def pastas_de_home(home):
    """Caminhos reais das pastas de credenciais e de ferramentas do usuário (inclui o perfil do Windows, se HOME apontar para outro lugar)."""
    return {norm(os.path.join(c, n)) for c in _casas(home) for n in CREDENCIAIS | FERRAMENTAS}


def pasta_proibida(d, home, agy_dir):
    nd = norm(d)
    if os.path.dirname(nd) == nd:
        return "raiz do disco"
    if home:
        nh = norm(home)
        if dentro(nh, nd):
            return "pasta pessoal (HOME) ou acima dela"
        if nd in {norm(os.path.join(c, ".claude")) for c in _casas(home)}:  # só ela: o estado e as skills, dentro dela, são enviados de propósito
            return "pasta .claude de HOME (login e histórico do Claude Code)"
    # sem HOME conhecido não dá para distinguir o .gemini do usuário do de um projeto: bloqueia
    if _partes(nd) & (CREDENCIAIS if home else CREDENCIAIS | FERRAMENTAS) or any(dentro(nd, x) for x in pastas_de_home(home)):
        return "pasta de credenciais (.ssh/.aws/.gnupg/.kube, ou .gemini/.docker de HOME)"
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


def _pode_ser_link(e):
    """Teste barato (sem realpath) para arquivos depois do limite: link simbólico ou outro ponto de nova análise do Windows."""
    try:
        return e.is_symlink() or bool(getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0) & 0x400)
    except OSError:
        return True


def _decodificar(dados):
    """Texto dos bytes, ou None se for binário. UTF-16 só com BOM."""
    if dados[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return dados.decode("utf-16", errors="replace")
    return None if b"\0" in dados[:8192] else dados.decode("utf-8", errors="replace")


ASSINATURAS = (b"PK\x03\x04", b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"\xd0\xcf\x11\xe0", b"Rar!", b"7z\xbc\xaf", b"SQLite format 3\0",
               b"II*\0", b"MM\0*", b"\x1f\x8b")


def pedido_binario(b):
    """PDF, imagem, Office, banco ou zip passado como PEDIDO. Um NUL perdido no meio de um texto não conta: o wrapper o remove e confere o resto."""
    if b[:5] == b"%PDF-":  # texto que só começa com %PDF- passa
        try:
            b.decode("utf-8")
        except UnicodeDecodeError:
            return True
        return b"\0" in b
    if b.startswith(ASSINATURAS) or (b[:4] == b"RIFF" and b[8:12] in (b"WEBP", b"WAVE", b"AVI ")):
        return True
    return b[:2] not in (b"\xff\xfe", b"\xfe\xff") and b.count(b"\0") > 3  # também UTF-16 sem BOM, HEIC e MP4


def varrer(d, home="", agy_dir="", conteudo=True):
    """Percorre d seguindo links com realpath, sem laços. Devolve dict:
    nomes (sensíveis por nome), conteudo [(arq, tipo)], duro (bloqueio sem escape), limite (texto se estourou),
    binarios (conteúdo que não dá para ler: só avisa), pessoais [(arq, tipo)] (só avisa).
    Estourar um limite só desliga a leitura de conteúdo: nomes, links e
    pastas proibidas são conferidos até o fim, porque o limite é liberável e a pasta proibida não."""
    r = {"nomes": [], "conteudo": [], "duro": None, "limite": None, "binarios": [], "pessoais": []}
    try:
        raiz0 = os.path.realpath(d)
    except OSError:
        raiz0 = os.path.abspath(d)
    vistos = {norm(raiz0)}
    de_home = pastas_de_home(home)
    if _partes(norm(raiz0)) & FERRAMENTAS:
        r["nomes"].append(". (dentro de .gemini/.docker)")
    pilha = [(raiz0, False)]
    n, total, total_pdf = 0, 0, 0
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
            try:
                eh_dir = e.is_dir(follow_symlinks=True)
            except OSError:
                eh_dir = False
            link = (n <= MAX_ENTRADAS or eh_dir or _pode_ser_link(e)) and _eh_link(cam, pai_real)
            alvo = norm(cam) if link or eh_dir else ""
            if link:
                motivo = pasta_proibida(alvo if eh_dir else os.path.dirname(alvo), home, agy_dir)
                if motivo or _partes(alvo) & CREDENCIAIS:
                    r["duro"] = f"link {rel} aponta para pasta proibida ({motivo or 'pasta de credenciais'})"
                    return r
                if nome_sensivel(os.path.basename(alvo)) or _partes(alvo) & FERRAMENTAS:
                    r["nomes"].append(rel + " (alvo do link)")
            if eh_dir:
                nome = e.name
                if nome in PULAR:
                    if nome == ".git" and conteudo:  # o resto de .git é pulado, mas a URL do remoto pode levar senha
                        r["conteudo"] += [(os.path.join(rel, "config"), t) for t in _achados_em(os.path.join(cam, "config"))]
                    continue
                if nome.lower() in (CREDENCIAIS if home else CREDENCIAIS | FERRAMENTAS) or alvo in de_home:
                    r["duro"] = f"pasta de credenciais dentro de {d}: {rel}"
                    return r
                if nome.lower() in FERRAMENTAS:
                    r["nomes"].append(rel + " (pasta de ferramenta)")
                if alvo in vistos:
                    continue
                vistos.add(alvo)
                pilha.append((cam, em_build or nome.lower() in BUILD))
                continue
            if not em_build:
                n += 1
            if nome_sensivel(e.name):
                r["nomes"].append(rel)
            if n > MAX_ENTRADAS and conteudo:
                r["limite"] = r["limite"] or f"mais de {MAX_ENTRADAS} arquivos em {d}"
                conteudo = False
            if not conteudo or em_build:
                continue
            try:
                tam = os.path.getsize(cam)
                if tam == 0:
                    continue
                with open(cam, "rb") as h:
                    dados = h.read(8192)
                    binario = _decodificar(dados) is None
                    pdf = dados[:5] == b"%PDF-"  # comprimido pode parecer texto: avisa sempre e lê só o que couber na cota à parte
                    if binario or pdf or e.name.lower().endswith(DOCUMENTOS):
                        r["binarios"].append(rel)
                    if binario:
                        continue
                    if pdf:
                        dados += h.read(max(0, MAX_BYTES_PDF - total_pdf - len(dados)))
                        total_pdf += len(dados)
                        if total_pdf <= MAX_BYTES_PDF:
                            r["conteudo"] += [(rel, t) for t, _ in achar_em_blocos(_decodificar(dados))]
                        continue
                    if total + max(tam, len(dados)) <= MAX_BYTES_CONTEUDO:
                        dados += h.read(MAX_BYTES_CONTEUDO - total + 1 - len(dados)) if len(dados) == 8192 else b""
                        tam = len(dados)
            except OSError:
                continue
            total += tam
            if total > MAX_BYTES_CONTEUDO:
                r["limite"] = f"mais de {MAX_BYTES_CONTEUDO} bytes de texto a varrer em {d}, ao chegar em {_nome_exibivel(rel)}"
                conteudo = False
                continue
            texto = _decodificar(dados)
            r["conteudo"] += [(rel, t) for t, _ in achar_em_blocos(texto)]
            if e.name.lower().endswith(TEXTOS):  # e-mail fica de fora: está em quase todo projeto de código
                limpo = texto.replace("\ufeff", "\n")
                r["pessoais"] += [(rel, t) for t, rx in PESSOAIS if t != "e-mail" and rx.search(limpo)]
                if planilha_pessoal(limpo, eh_planilha(rel)):
                    r["pessoais"].append((rel, PLANILHA))
    return r


def _achados_em(caminho):
    try:
        with open(caminho, "rb") as h:
            return [t for t, _ in achar_em_blocos(_decodificar(h.read(MAX_BYTES_CONTEUDO)) or "")]
    except OSError:
        return []


def checar_arquivo(f, home="", agy_dir=""):
    """Valida caminho e metadados de um arquivo -f ARQ (sem ler o corpo inteiro)."""
    r = {"duro": None, "nome": None, "tamanho": 0, "erro": None, "ausente": False}
    alvo = norm(f)
    eh_dir = os.path.isdir(alvo)
    pasta_alvo = alvo if eh_dir else os.path.dirname(alvo)
    motivo = pasta_proibida(pasta_alvo, home, agy_dir)
    orig_abs = os.path.normcase(os.path.normpath(os.path.abspath(f)))
    partes = _partes(alvo) | _partes(os.path.dirname(orig_abs))
    if motivo or partes & CREDENCIAIS:
        r["duro"] = f"{motivo or 'pasta de credenciais'}: {f}"
        return r
    if eh_dir:
        r["erro"] = f"-f exige arquivo, não pasta: {f}"
    orig_base = os.path.basename(os.path.normpath(f))
    alvo_base = os.path.basename(alvo)
    if nome_sensivel(orig_base):
        r["nome"] = f
    elif nome_sensivel(alvo_base):
        r["nome"] = f"{f} (alvo do link)"
    elif partes & FERRAMENTAS:
        r["nome"] = f"{f} (dentro de .gemini/.docker)"
    if eh_dir:
        return r
    if not os.path.exists(f):
        r["ausente"] = True
        return r
    try:
        r["tamanho"] = os.path.getsize(f)
    except OSError as e:
        r["erro"] = f"não consegui ler tamanho de {f}: {e}"
    return r


def checar_nomes_diff(arq, home="", agy_dir=""):
    """Nomes que entram no diff enviado: (motivo duro ou None, [caminhos sensíveis]). Aceita arquivo que já não existe."""
    with open(arq, "rb") as h:
        partes = h.read().decode("utf-8", errors="surrogateescape").split("\0")
    raiz, nomes = partes[0], [x for x in partes[1:] if x]
    if not raiz:
        raise ValueError("sem a raiz do repositório")
    sensiveis = []
    for n in dict.fromkeys(nomes):
        c = checar_arquivo(os.path.join(raiz, n), home, agy_dir)
        if c["duro"]:
            return c["duro"], []
        if c["nome"]:
            sensiveis.append(n)
    return None, sensiveis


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
    return sorted(c for c in caminhos if not any(glob_match(c, g) for g in globs))


def eh_cota(ferr, fjson, cod=""):
    """True se stderr ou o campo 'error' do JSON declarar cota esgotada/429. Nunca após tempo esgotado: repetir dobraria a espera."""
    from wrapper_util import tempo_esgotado
    j_err, status = "", ""
    if fjson and os.path.isfile(fjson):
        try:
            d = json.loads(Path(fjson).read_text(encoding="utf-8", errors="replace"))
            if isinstance(d, dict):
                status = d.get("status")
                if status == "SUCCESS":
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
    if tempo_esgotado(status, cod, err_txt + "\n" + j_err):
        return False
    return bool(COTA_RE.search(err_txt) or COTA_RE.search(j_err))


def tamanho(s, args):
    n = len(s.encode("utf-16-le")) // 2 + s.count('"') + sum(len(m) for m in re.findall(r"\\+(?=\"|$)", s)) + 3
    for a in args:
        n += len(a.encode("utf-16-le")) // 2 + 1 + (2 if (" " in a or not a) else 0) + a.count('"')
    return n + 256


def _nome_exibivel(n):
    """Caminho seguro para tela e registro: sem caracteres de controle e nunca com algo que pareça segredo."""
    n = "".join(c if c.isprintable() else "?" for c in n)
    return "(nome oculto: parece conter um segredo)" if achar(n) else n


def _localizador(s):
    """Função posição -> arquivo do bloco de dados (-f ou diff) em que ela cai; "" se for no texto do pedido."""
    ms = list(re.finditer(r"(?m)^(?:--- arquivo: (?P<f>.+) ---|diff --git (?P<d>.+))$", s))
    inicios = [m.start() for m in ms]

    def onde(pos):
        i = bisect.bisect_right(inicios, pos)
        return "" if not i else ms[i - 1]["f"] or ms[i - 1]["d"].split(" b/")[-1]
    return onde


def _avisar_binarios(arqs):
    """PDF, imagem e Office vão junto sem ninguém ler o conteúdo: diz quais, documentos primeiro."""
    if not arqs:
        return
    arqs = sorted(arqs, key=lambda a: (not a.lower().endswith(DOCUMENTOS), a))
    print(f"AVISO: {len(arqs)} arquivo(s) da pasta enviada sem o conteúdo verificado (PDF, imagem, Office ou outro binário); "
          "o preflight não procura segredo nem dado pessoal neles. Abra e confira; se houver, tire da pasta:", file=sys.stderr)
    for a in arqs[:10]:
        print(f"  não verificado: {_nome_exibivel(a)}", file=sys.stderr)
    if len(arqs) > 10:
        print(f"  … e mais {len(arqs) - 10}", file=sys.stderr)


def _avisar_pessoais(arqs):
    if not arqs:
        return
    print(f"AVISO: possível dado pessoal em {len(arqs)} arquivo(s) da pasta enviada; valor não exibido e, sem --seco, o envio já segue. "
          "Se for de uma pessoa real, conte ao usuário e tire da pasta antes da próxima chamada:", file=sys.stderr)
    for a, tipos in list(arqs.items())[:10]:
        print(f"  dado pessoal: {_nome_exibivel(a)} ({'; '.join(tipos)})", file=sys.stderr)
    if len(arqs) > 10:
        print(f"  … e mais {len(arqs) - 10}", file=sys.stderr)


def _cpf_valido(s):
    n = [int(c) for c in s if c.isdigit()]
    return len(n) == 11 and len(set(n)) > 1 and all(
        sum(a * b for a, b in zip(n[:k], range(k + 1, 1, -1))) * 10 % 11 % 10 == n[k] for k in (9, 10))


_NOME_PROPRIO = r"(?-i:[A-ZÀ-Ý][a-zà-ÿ]+)"
_CODIGO = re.compile(r"(?:p|pac|paciente|id|caso|sujeito|participante|volunt[áa]rio)[ _.#-]*\d{1,5}", re.I)
_FICHA_SEP = re.compile(r"^[ \t>*#|_-]{0,8}(?P<k>[^:|\n]{1,30}?)[*_]{0,2}[ \t]{0,4}(?P<sep>[:|])[*_]{0,2}[ \t]{0,4}")
_CHAVES_CODIGO = {"paciente", "nome", "nome completo", "nome do paciente", "nome da paciente"}
_NOME_APOS_CODIGO = re.compile(
    r"(?<!\w)(?:(?:Sra?|Dra?)\.[ \t]+)?[A-ZÀ-Ý](?:\.|(?:[^\W\d_]|['’-]){1,30})[ \t]{1,4}(?:d[aeo]s?[ \t]{1,4})?[A-ZÀ-Ý](?:[^\W\d_]|['’-])"
)


def _ficha_real(s, m):
    """Em paciente/nome, valor que é só código (_CODIGO) seguido de delimitador (sem nome nem data completa depois) não acusa. Linear."""
    fim = s.find("\n", m.start())
    linha = s[m.start():len(s) if fim < 0 else fim].rstrip("\r")
    sep = _FICHA_SEP.match(linha)
    if not sep or sep["k"].strip("*_` ").lower() not in _CHAVES_CODIGO:
        return True
    val = linha[sep.end():].lstrip("*_` \t")
    cod = _CODIGO.match(val)
    if not cod:
        return True
    apos = val[cod.end():].lstrip("*_`")
    if sep["sep"] == "|":
        apos = apos.lstrip(" \t")
        if apos and not apos.startswith("|"):
            return True
        resto = apos.lstrip(" \t|")
    else:
        esp = apos[:1] in (" ", "\t")
        apos = apos.lstrip(" \t")
        if not apos:
            return False
        if apos[0] == ".":
            if len(apos) > 1 and apos[1] not in " \t":
                return True
        elif apos[0] in ",;()—–":
            pass
        elif esp and apos[0] == "-" and (len(apos) == 1 or apos[1] in " \t"):
            pass
        else:
            return True
        resto = apos[1:]
    resto = unicodedata.normalize("NFC", resto)
    return bool(_NOME_APOS_CODIGO.search(resto) or _DIA_EXATO.search(resto))


_SEPARA, _NUMERO = r"(?::[ \t]{0,3}|[ \t]{1,4})", r"(?:n[ºo°.]{1,2}|n[úu]mero)[: \t]{0,3}"
PESSOAIS = [
    ("CPF", _Filtrado(re.compile(r"(?<![\d.,/-])\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?![\d/-])"), lambda _s, m: _cpf_valido(m[0]))),
    ("telefone", re.compile(r"(?<![\d(])(?:\+?55[ -]?)?(?:\([1-9]\d\)[ ]?|[1-9]\d[ ])9?\d{4}-\d{4}(?!\d)"
                            r"|(?<![\w.,/(-])(?:\+?55[ .-]?)?\(?[1-9][1-9]\)?[ -]?9\d{4}[ .-]?\d{4}(?![\w/-])")),
    ("e-mail", re.compile(r"(?i)(?<![\w.+/@-])(?!git@|no-?reply@)[a-z0-9][\w.+-]{0,63}@(?!(?:[\w-]{1,40}\.){0,3}(?:example|exemplo|test|localhost|invalid)\b|users\.noreply\.|\d+(?:\.\d+)*x?\.)"
                          r"(?:[a-z0-9-]{1,63}\.){1,4}[a-z]{2,10}(?![\w-])")),
    ("ficha de pessoa (paciente, prontuário, nascimento...)", _Filtrado(re.compile(
        r"(?im)^[ \t>*#|_-]{0,8}(?:(?:nome completo|nome d[oa] paciente|paciente|prontu[áa]rio|n[ºo°.]{1,2} do prontu[áa]rio|data de nascimento|nascimento|cart[ãa]o sus|cns|rg|conv[êe]nio)"
        r"[*_]{0,2}[ \t]{0,4}[:|][*_]{0,2}[ \t]{0,4}[^\s|]"
        # título de tabela Markdown: ver tabelas_pessoais. Ficha em pé (a linha seguinte começa com "Idade", "CID"...) continua valendo, salvo com código
        r"(?![^\n]*\n[ \t>]*(?:\|[ \t]*)?:?-{2,}:?[ \t]*\|[^\n]*(?:\n(?![ \t>|*_]*(?:idade|sexo|g[êe]nero|cid|diagn[óo]stico|leito|conv[êe]nio)\b)|\Z))"
        r"|(?:d\.?n\.?|(?:(?:data[ \t]|dt(?:\.[ \t]?|[ \t]))(?:de[ \t])?)?nasc\.?)[*_]{0,2}[ \t]{0,4}[:|][*_]{0,2}[ \t]{0,4}[*_]{0,2}(?!\d{1,2}[/.-]\d{4}(?!\d)|\d{4}(?![\d/.-]))\d"  # só mês e ano não conta
        # "nome" sozinho também é coluna de tabela e campo de YAML: o valor precisa parecer nome de gente
        r"|nome[*_]{0,2}[ \t]{0,4}:[*_]{0,2}[ \t]{0,4}(?:" + _NOME_PROPRIO + r"|[^\W\d_]{2,}[ ][^\W\d_]{2,})"
        r"|nome[*_]{0,2}[ \t]{0,4}\|[ \t]{0,4}(?!nome\b)" + _NOME_PROPRIO + r"(?![^\n]*\n[ \t>]*(?:\|[ \t]*)?:?-{2,}))"), _ficha_real)),
    ("documento (prontuário, RG ou cartão SUS com número)", re.compile(
        r"(?i)\b(?:prontu[áa]rio" + _SEPARA + r"(?:" + _NUMERO + r"\d{3}|\d{5})"
        r"|rg" + _SEPARA + r"(?:" + _NUMERO + r")?(?:[a-z]{2}-)?(?:\d{1,2}\.\d{3}\.\d{3}(?:-[\dx]{1,2})?|\d{6,9}-[\dx]{1,2}|\d{7,10}x?)\b"
        r"|(?:cns|cart[ãa]o (?:do )?sus|cart[ãa]o nacional de sa[úu]de)" + _SEPARA + r"(?:" + _NUMERO + r")?\d{3}(?:[ .-]?\d{4}){3})")),
]


csv.field_size_limit(2**31 - 1)  # o padrão (131072) descartaria a linha com campo gigante, e o nome junto
PLANILHA = "planilha ou tabela com coluna de identificação preenchida"
# Cabeçalho sem acento, espaço nem pontuação. Letra opcional: o CSV do Excel em ANSI chega sem os acentos ("prontu?rio").
_COLUNAS = [
    ("nome", re.compile(r"(?:paciente)?nome(?:completo|social|civil)?(?:d[ao])?(?:ma?e|pai|responsa?vel)?")),
    ("paciente", re.compile(r"pacientes?")),
    ("nascimento", re.compile(r"(?:(?:data|dt)(?:de)?)?nasc(?:imento)?|dn")),
    ("numero", re.compile(r"(?:n|no|nro|numero)?(?:d[oe])?(?:cpf|rg|prontua?rio|cns|carta?o(?:do)?sus|carta?onacionaldesa?u?de|(?:telefone|fone|tel|celular|whatsapp)(?:\d|(?:de)?contato|celular|residencial)?)")),
    ("email", re.compile(r"e?mail")),
    ("endereco", re.compile(r"enderec?o(?:completo|residencial)?")),
]
_LISTA_DE_COISAS = {"preco", "sku", "estoque", "fabricante", "versao"}  # com uma destas, "nome" é nome de produto
_SEM_VALOR = {"", "na", "nan", "null", "none", "sim", "nao", "naoinformado", "ignorado", "anonimo", "anonimizado", "removido", "omitido"}
_DIA_EXATO = re.compile(r"(?<!\d)(?:\d{1,2}[/. -]\d{1,2}[/. -](?:\d{4}|\d{2})|\d{4}[/. -]\d{1,2}[/. -]\d{1,2}|\d{8})(?!\d)|\d{1,2}º?(?: de |[/. -])[^\W\d_]{3,}(?: de |[/. -])\d{2,4}")


def _chave(t):
    return re.sub(r"[^a-z0-9]", "", _sem_acento(t).lower())


def _coluna_pessoal(titulo):
    for t in (titulo, re.sub(r"\(.*?\)", "", titulo)):  # "Paciente (nome completo)", "CPF (só números)"
        k = _chave(t)
        k = re.sub(r"(?:d[oa])?paciente$", "", k) or k  # "nome do paciente" = "nome"
        tipo = next((tipo for tipo, rx in _COLUNAS if rx.fullmatch(k)), "")
        if tipo and (t == titulo or tipo != "nome"):  # "nome (arquivo)" não é pessoa
            return tipo
    return ""


def _identifica(tipo, v):
    v = v.strip()
    if _chave(v) in _SEM_VALOR or _CODIGO.fullmatch(v):
        return False
    if tipo == "nascimento":
        return bool(_DIA_EXATO.search(v))
    if tipo == "numero":
        return sum(c.isdigit() for c in v) >= 3
    if tipo == "email":
        return "@" in v
    if not re.search(r"[^\W\d_]{2}", v):
        return False
    return " " in v if tipo == "endereco" else not re.search(r"[_/\\=<>{}@]|\w\.\w", v)


def eh_planilha(nome):
    return nome.lower().endswith((".csv", ".tsv"))


_TITULO_PESSOAL = re.compile(r"(?i)nome|pacient|nasc|\bdn\b|cpf|\brg\b|prontu|\bcns\b|sus\b|sa.?.?de|fone|\btel|celular|whats|mail|endere")
_SOBRE_PESSOA = {"idade", "sexo", "genero", "cid", "cid10", "diagnostico", "leito", "convenio", "exame", "medicacao", "queixa", "alergias", "datadaconsulta"}  # ao lado delas, "nome" é nome de gente
_NOME_E_SOBRENOME = re.compile(r"[A-ZÀ-Ý](?:[^\W\d_]|['’-])+\.?(?:,?[ ]+(?:(?:d[aeo]s?|e)[ ]+)?[A-ZÀ-Ý](?:[^\W\d_]|['’-])*\.?){1,7}")
_FIM_DE_FRASE = re.compile(r"(?<=\w{3})(?<!Dra)(?<!Sra)(?<!rof)(?<!ofa)[.!?]\s|\n[ \t\r]*\n|\n[ \t]*(?=(?:[-*•]|#+) )")


def _nasceu_alguem(s, m):
    """A frase tem "paciente", ou um nome e sobrenome logo antes. Lê até 200 caracteres de cada lado, para o tempo ser linear."""
    antes = unicodedata.normalize("NFC", _FIM_DE_FRASE.split(s[max(0, m.start() - 200):m.start()])[-1])
    fim = _FIM_DE_FRASE.search(s, m.end(), m.end() + 200)
    if re.search(r"(?i)\bpaciente\b", antes + s[m.start():fim.start() if fim else m.end() + 200]):
        return True
    return any(re.fullmatch(r"[\s,;:(*_—–-]*(?:(?:(?:de|com) )?\d{1,3} anos[\s,()—–-]*)?(?:(?:[ée]|que|com|tem) )?", antes[n.end():]) for n in _NOME_E_SOBRENOME.finditer(antes))


PESSOAIS.append(("data de nascimento em frase", _Filtrado(re.compile(
    r"(?i)\b(?:(?:nascid[oa](?:\([oa]\))?\s{1,3}(?:em|no dia)|nasceu\s{1,3}(?:em|no dia)|data de nascimento)\b"
    r"(?:[^\d.!?;|\n]|\n(?![ \t\r]*\n)|(?<=[a-z])\d{1,3}(?![\d/.-])){0,60}"
    # forma curta: a data vem logo depois. "Nascimento" também é sobrenome: sozinho, só depois de pontuação ou antes de ":"
    r"|(?:d\.?n\b\.?|(?:(?:data[ \t]|dt(?:\.[ \t]?|[ \t]))(?:de[ \t])?)?nasc\b\.?|(?:data[ \t]|dt(?:\.[ \t]?|[ \t]))(?:de[ \t])?nascimento|(?:(?<=[,;(–—-])|(?<=[,;(–—-] ))nascimento|nascimento(?=[*_]{0,2}[ \t]{0,3}:))"
    r"[*_]{0,2}[ \t]{0,3}(?:(?:[:=é–—-]|em|no dia)[*_]{0,2}[ \t]{0,3})?[*_]{0,2})(?:" + _DIA_EXATO.pattern + ")"), _nasceu_alguem)))
_DOCUMENTO = re.compile(r"(?=(?:\D*\d){4})[\dxX ()./+-]{4,30}")
_TITULO_CSV = re.compile(r"[^\W\d][\w ./-]{0,39}(?:\([^()]{0,40}\))?")
_REGUA = re.compile(r"[\s|:+=-]+")  # |---|---| do Markdown


def _dado_certo(tipo, v):
    """Mais exigente que _identifica: em texto comum, "nome" também é título de tabela de coisas e de dicionário de dados."""
    v = unicodedata.normalize("NFC", v)
    if tipo in ("nome", "paciente"):
        return not _coluna_pessoal(v) and bool(_NOME_E_SOBRENOME.fullmatch(re.split(r" ?\(|, ?(?=\d)", v)[0])) and _identifica(tipo, v)  # "Maria Souza (UBS)", "Maria Souza, 64 anos"
    if tipo in ("numero", "telefone"):
        return bool(_DOCUMENTO.fullmatch(v))
    if tipo == "email":
        return bool(dict(PESSOAIS)["e-mail"].search(v))
    return _identifica(tipo, v) and (tipo == "nascimento" or any(c.isdigit() for c in v))


def tabelas_pessoais(texto):
    """Posição do cabeçalho de cada tabela com dado de pessoa, em qualquer ponto do texto: linhas seguidas com o mesmo separador e o mesmo
    número de colunas. Uma passada só, linha a linha. Exige duas colunas de identificação, ou uma com dado que aponta a pessoa sozinho."""
    def partir(linha, sep):
        if sep == "|":
            celulas = linha.strip().removeprefix("|").removesuffix("|").split("|")
        elif '"' in linha:
            try:
                celulas = next(csv.reader([linha], delimiter=sep), [])
            except csv.Error:
                celulas = linha.split(sep)
        else:
            celulas = linha.split(sep)
        return [x.strip(" \t*_`\"") for x in celulas]

    def cabecalho(linha):
        # tab só no começo é recuo, não separador
        sep = "|" if linha.lstrip().startswith("|") else next((c for c in "\t;|" if c in linha.lstrip("\t")), ",")
        if len(linha) > 10000 or sep not in linha or sep == "," and ", " in linha or not _TITULO_PESSOAL.search(linha):
            return None  # vírgula com espaço também separa frase e código
        titulos = partir(linha, sep)
        if len(titulos) < 2 or sep == "," and not all(map(_TITULO_CSV.fullmatch, titulos)) or any(map(_CODIGO.fullmatch, titulos)):
            return None  # com "P01" é linha de dados
        colunas = {n: _coluna_pessoal(t) for n, t in enumerate(titulos) if len(t) <= 60 and _TITULO_PESSOAL.search(t)}
        if not any(colunas.values()):
            return None
        chaves = set(map(_chave, titulos))
        for n, tipo in list(colunas.items()):
            if not tipo or tipo == "nome" and _LISTA_DE_COISAS & chaves:
                del colunas[n]
            elif re.search("fone|tel|cel|whats", _chave(titulos[n])):
                colunas[n] = "telefone"
        # telefone, e-mail e endereço também são de loja ou de UBS: só contam ao lado de outra coluna de gente
        tipos = set(colunas.values())
        de_gente = "paciente" in tipos or bool(_SOBRE_PESSOA & chaves) or len(tipos) > 1 and bool(tipos & {"nome", "nascimento", "numero"})
        return (sep, len(titulos), colunas, de_gente) if de_gente or tipos & {"nascimento", "numero"} else None

    # vivos: cabeçalhos em uso (posição, colunas, de_gente). São até dois: numa linha de dados, "WhatsApp" ou "RG" também parece título,
    # então o primeiro continua valendo e nenhuma linha se perde
    achadas, vivos, sep, total = [], [], "", 0
    for m in re.finditer(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+", texto):
        linha = m[0].rstrip("\r\n").lstrip("+-> ")  # diff e citação
        if not linha.strip():
            if sep == "|" and "-+" not in m[0]:  # linha vazia encerra a tabela Markdown; a régua "---+---" do MySQL e do psql, não; CSV colado do Word pode ter uma entre as linhas
                vivos = []
            continue
        celulas = partir(linha, sep) if vivos and sep in linha else []
        novo = cabecalho(linha)
        if sep == "|" and _REGUA.fullmatch(linha):  # também a régua "+====+====+"
            continue
        if vivos and len(celulas) == total:
            for inicio, colunas, de_gente in vivos:
                certos = {tipo for n, tipo in colunas.items() if _dado_certo(tipo, celulas[n])}
                if certos & {"nascimento", "numero"} or certos and de_gente:
                    achadas.append(inicio)
                    vivos, novo = [], None
                    break
        elif vivos and not novo and (not celulas or sep == ","):
            vivos = []  # nos outros separadores, linha incompleta no meio não encerra a tabela
        if novo:
            mesma = vivos and novo[:2] == (sep, total)
            sep, total = novo[:2]
            vivos = (vivos[:1] if mesma else []) + [(m.start(), *novo[2:])]
    return achadas


def planilha_pessoal(texto, certeza):
    """True se há coluna de identificação (nome, nascimento, CPF...) com valor que identifica alguém. certeza: o arquivo é .csv/.tsv.
    Em outro texto, vale também a 1ª linha que é claramente cabeçalho, se a 2ª tem as mesmas colunas."""
    if tabelas_pessoais(texto):
        return True
    linhas = [x for x in texto.splitlines() if x.strip() and not x.lower().startswith("sep=")]
    maior = 1
    for i, cab in enumerate(linhas[:5 if certeza else 1]):  # relatório exportado costuma trazer título antes do cabeçalho
        sep = max(";\t,", key=cab.count)

        def celulas(linha):
            try:
                return next(csv.reader([linha], delimiter=sep), [])
            except csv.Error:
                return linha.split(sep)
        titulos = celulas(cab)
        prox = "".join(linhas[i + 1:i + 2])
        # título solto, como "Pacientes"; com vírgula, só se a linha seguinte for cabeçalho ("Souza, Maria" é dado)
        if len(titulos) == 1 and (re.search(r"[;\t]", prox) or "," in prox and any(map(_coluna_pessoal, prox.split(",")))):
            continue
        cheias = sum(bool(x.strip()) for x in titulos)
        if maior > 1 and cheias <= maior and len(set(map(_coluna_pessoal, titulos)) - {""}) < 2:  # já é linha de dados, não cabeçalho
            break
        maior = max(maior, cheias)
        if not certeza and (len(titulos) < 2 or ", " in cab or len(celulas("".join(linhas[1:2]))) != len(titulos)
                            or not all(re.fullmatch(r"[^\W\d][\w ./-]{0,39}", x.strip()) for x in titulos)):
            return False
        colunas = {n: tipo for n, tipo in enumerate(map(_coluna_pessoal, titulos)) if tipo}
        if _LISTA_DE_COISAS & set(map(_chave, titulos)):
            colunas = {n: tipo for n, tipo in colunas.items() if tipo != "nome"}
        if colunas:
            return any(_identifica(colunas[n], v) for x in linhas[i + 1:] for n, v in enumerate(celulas(x)) if n in colunas)
    return False


def _emitir_erros_arquivos(arqs):
    for a in arqs[:50]:
        onde = "em" if a.startswith(("-f: ", "diff: ")) else "na pasta enviada:"
        print(f"erro: arquivo sensível {onde} {a} (nome de credencial ou segredo no conteúdo; valor não exibido; "
              ".example/.sample/.template passam).", file=sys.stderr)
    if len(arqs) > 50:
        print(f"erro: … e mais {len(arqs) - 50} arquivo(s) sensível(is); a liberação lista todos.", file=sys.stderr)


def main(argv):
    if not argv or argv[0] == "--":
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 64
    if argv[0] == "--eh-cota":
        if len(argv) not in (3, 4):
            print("uso: preflight.py --eh-cota ERR JSON [EXIT]", file=sys.stderr)
            return 64
        return 0 if eh_cota(*argv[1:]) else 1
    so_arquivos = argv[0] == "--checar-arquivos"
    prompt = None if so_arquivos else argv[0]
    dirs, files, home, agy_dir, permitir, log, nomes_diff, agy_args = [], [], "", "", None, "", "", []
    i = 1
    pessoais = montado = False
    while i < len(argv):
        a = argv[i]
        if a == "--dados-pessoais":
            pessoais, i = True, i + 1
        elif a == "--montado":  # pedido já montado pelo wrapper, que conferiu o arquivo original
            montado, i = True, i + 1
        elif a in ("--dir", "--file", "--home", "--agy-dir", "--permitir", "--log", "--nomes-diff") and i + 1 < len(argv):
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
            elif a == "--nomes-diff":
                nomes_diff = v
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
    if (dirs or files or nomes_diff) and not home:
        home = os.environ.get("HOME") or os.environ.get("USERPROFILE") or str(Path.home())
    arq_nomes, arq_conteudo, limites = [], [], []
    # --file ARQ: valida realpath/pasta_proibida (duro), nome_sensivel (liberável), tamanho e binário antes de ler
    info_files = []
    for f in files:
        cf = checar_arquivo(f, home, agy_dir)
        if cf["duro"]:
            print(f"erro: -f bloqueado: {cf['duro']}. Sem exceção por --permitir-segredo; use a pasta mínima do trabalho.", file=sys.stderr)
            return 67
        info_files.append((f, cf))
    for _f, cf in info_files:
        if cf["nome"]:
            arq_nomes.append(f"-f: {cf['nome']}")
    if nomes_diff:
        try:
            duro, sensiveis = checar_nomes_diff(nomes_diff, home, agy_dir)
        except (OSError, ValueError) as e:
            print(f"erro: não consegui conferir os nomes do diff: {e}", file=sys.stderr)
            return 64
        if duro:
            print(f"erro: --staged/--diff-base bloqueado: {duro}. Sem exceção por --permitir-segredo; tire o arquivo do diff.", file=sys.stderr)
            return 67
        arq_nomes += [f"diff: {n}" for n in sensiveis]
    total_f, planilhas = 0, []
    for f, cf in info_files:
        if cf["erro"]:
            print(f"erro: {cf['erro']}", file=sys.stderr)
            return 64
        if cf["ausente"]:
            print(f"erro: arquivo -f não encontrado: {f}. Confira o caminho e use o completo.", file=sys.stderr)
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
                dados = h.read(MAX_ARQ_F)
                if dados[:5] == b"%PDF-" or (b"\0" in dados and dados[:2] not in (b"\xff\xfe", b"\xfe\xff")):
                    print(f"erro: arquivo binário em -f não suportado: {f}; passe um arquivo de texto ou ponha-o numa pasta só dele e use --add-dir (o conteúdo não é verificado: confira antes).", file=sys.stderr)
                    return 64
        except OSError as e:
            print(f"erro: não consegui ler {f}: {e}", file=sys.stderr)
            return 66
        texto = _decodificar(dados) or ""
        if planilha_pessoal(texto.lstrip("\ufeff"), eh_planilha(f)):
            planilhas.append(f)
        arq_conteudo += [f"-f: {f} (conteúdo: {tipo})" for tipo, _ in achar(texto)]
    if so_arquivos:
        if (arq_nomes or arq_conteudo) and permitir is None:
            _emitir_erros_arquivos([_nome_exibivel(a) for a in arq_nomes + arq_conteudo])
            return 67
        return 0
    try:
        bruto = Path(prompt).read_bytes()  # UTF-16 com BOM: o que o PowerShell 5 grava com > e Out-File
        utf16 = bruto[:2] in (b"\xff\xfe", b"\xfe\xff")
        if not montado and (bruto[:5] == b"%PDF-" or (b"\0" in bruto and not utf16)):  # TAM= num PDF ou Word pareceria aprovação
            print(f"erro: {prompt} não é texto (PDF, imagem, Office ou outro binário): conteúdo não verificado. Abra e confira você.", file=sys.stderr)
            return 64
        s = bruto.decode("utf-16" if utf16 else "utf-8", errors="replace")
    except OSError as e:
        print(f"erro: preflight não leu o pedido: {e}", file=sys.stderr)
        return 64
    for d in dirs:
        motivo = pasta_proibida(d, home, agy_dir)
        if motivo:
            print(f"erro: --add-dir/--editar bloqueado ({motivo}): {d}. Use a pasta mínima do trabalho.", file=sys.stderr)
            return 67
    onde = _localizador(s)
    binarios, pessoais_dir = [], {}
    sinais = []
    if pessoais or montado:
        limpo = s.replace("\ufeff", "\n")
        for tipo, rx in PESSOAIS:
            arqs = sorted({onde(m.start()) for m in rx.finditer(limpo)})
            if arqs:
                sinais.append(tipo + ("" if arqs == [""] else ", em " + ", ".join(_nome_exibivel(a) if a else "texto do pedido" for a in arqs)))
        tabelas = {onde(p) for p in tabelas_pessoais(limpo)}
        if not tabelas and planilha_pessoal(limpo, eh_planilha(prompt)):
            tabelas = {""}
        do_f = {Path(f).name for f in planilhas}  # o texto montado repete os arquivos do -f
        planilhas = sorted(a for a in tabelas if Path(a).name not in do_f) + planilhas
        if planilhas:
            sinais.append(PLANILHA + ("" if planilhas == [""] else ", em " + ", ".join(_nome_exibivel(a) if a else "texto do pedido" for a in planilhas)))
        if sinais and not pessoais:  # no wrapper só avisa: um telefone num código não pode barrar a chamada
            print(f"AVISO: possível dado pessoal no pedido ({'; '.join(sinais)}); valor não exibido e, sem --seco, o envio já segue. "
                  "Se for de uma pessoa real, conte ao usuário e tire o que a identifica antes da próxima chamada.", file=sys.stderr)
        elif sinais:
            print(f"erro: possível dado pessoal no texto ({'; '.join(sinais)}); valor não exibido. Não envie: tire o que identifica a pessoa e repita. "
                  "Se você abriu o texto e viu que não é dado de uma pessoa (exemplo, telefone de instituição), repita sem --dados-pessoais: os segredos continuam conferidos.", file=sys.stderr)
        elif pessoais:
            print("aviso: nenhum sinal conhecido de dado pessoal, mas saída 0 não aprova o texto nem a planilha: nome solto, endereço, história clínica "
                  "e coluna com outro título não são reconhecidos. Leia antes de enviar.", file=sys.stderr)
    achados = sorted({(tipo, onde(pos)) for tipo, pos in achar_todos(s)})
    for d in dirs:
        r = varrer(d, home, agy_dir)
        if r["duro"]:
            print(f"erro: --add-dir/--editar bloqueado ({r['duro']}). "
                  "Sem exceção por --permitir-segredo; use a pasta mínima do trabalho.", file=sys.stderr)
            return 67
        arq_nomes += [f"{d}: {x}" for x in r["nomes"]]
        arq_conteudo += [f"{d}: {x} (conteúdo: {t})" for x, t in r["conteudo"]]
        binarios += [f"{d}: {x}" for x in r["binarios"]]
        for x, t in r["pessoais"]:
            pessoais_dir.setdefault(f"{d}: {x}", []).append(t)
        if r["limite"]:
            limites.append(r["limite"])
    _avisar_binarios(binarios)
    _avisar_pessoais(pessoais_dir)
    arqs = [_nome_exibivel(a) for a in dict.fromkeys(arq_nomes + arq_conteudo)]
    if permitir is None and (limites or achados or arqs):
        for m in limites:
            print(f"erro: varredura incompleta ({m}); por segurança nada foi enviado. "
                  "Use a pasta mínima do trabalho ou --permitir-segredo MOTIVO.", file=sys.stderr)
        for t, arq in achados:
            print(f"erro: possível segredo no pedido ({t}{', em ' + _nome_exibivel(arq) if arq else ''}); valor não exibido. "
                  "Remova-o ou use --permitir-segredo MOTIVO.", file=sys.stderr)
        _emitir_erros_arquivos(arqs)
        return 67
    if limites or achados or arqs:
        tipos = sorted({t for t, _ in achados} | ({"varredura incompleta (limite)"} if limites else set()))
        if arq_nomes:
            tipos.append("arquivo sensível por nome")
        if arq_conteudo:
            tipos.append("segredo em conteúdo de arquivo")
        arqs = [f"pedido: {_nome_exibivel(arq) if arq else 'texto'} ({t})" for t, arq in achados] + arqs
        print(f"AVISO: segredo liberado por --permitir-segredo ({', '.join(tipos)}); motivo registrado.", file=sys.stderr)
        for a in arqs:  # sem corte: liberar é aprovar cada item desta lista
            print(f"  liberado: {a}", file=sys.stderr)
        if log:
            try:
                Path(log).parent.mkdir(parents=True, exist_ok=True)
                with open(log, "a", encoding="utf-8", errors="replace") as h:
                    h.write(json.dumps({"quando": datetime.datetime.now().isoformat(timespec="seconds"), "tipos": tipos,
                                        "arquivos": arqs, "motivo": permitir.strip()[:200]}, ensure_ascii=False) + "\n")
            except OSError as e:
                print(f"erro: não consegui registrar a liberação ({e}); nada enviado.", file=sys.stderr)
                return 67
    if sinais and pessoais:
        return 67
    print(f"TAM={tamanho(s, agy_args)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
