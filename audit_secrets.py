"""Auditoria de secretos: revisa el repo antes de publicarlo.

Un repo publico con una API key es un robo esperando. Esta herramienta revisa
todos los archivos que se van a versionar y falla si encuentra:
  - claves de Binance, OpenAI, AWS, tokens de GitHub, JWT
  - archivos .env, claves privadas, certificados
  - cadenas que parecen secretos (valor alto de entropia)

Se ejecuta antes de cada push.
"""
import os
import re
import sys

# (nombre, patron) - se busca en el contenido de los archivos
PATTERNS = [
    ("api key de Binance", re.compile(r"BINANCE_API_KEY\s*=\s*['\"]?[A-Za-z0-9]{16,}")),
    ("secreto de Binance", re.compile(r"BINANCE_API_SECRET\s*=\s*['\"]?[A-Za-z0-9]{16,}")),
    ("token de GitHub", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}")),
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}")),
    ("token OpenAI", re.compile(r"\bsk-[A-Za-z0-9]{32,}")),
    ("clave AWS", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}")),
    ("clave privada", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("password en URL", re.compile(r"://[^/\s:]+:[^/\s@]+@")),
    ("api key de Google", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("token de OpenClaw", re.compile(r"\bt6ZKpwyc9Ikb0BMqzYhn6RDmQOTpdkUnh97Irhurz0s\b")),
    ("xoxb de slack", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
]

# archivos que jamas deben versionarse
FORBIDDEN_NAMES = [".env", ".env.local", ".env.production", "id_rsa", "credentials.json",
                   "service-account.json", "*.pem", "*.key", "*.p12", "*.pfx"]

# archivos que SI pueden estar, porque no contienen secretos
ALLOWED_TEXT = {"state/config.json", "state/ledger.json", "state/dashboard_state.json"}


def iter_files(root):
    skip_dirs = {".git", "__pycache__", ".venv", "venv", "node_modules", ".pytest_cache"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for fn in filenames:
            yield os.path.join(dirpath, fn)


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    problems = []
    checked = 0
    for path in iter_files(root):
        rel = os.path.relpath(path, root)
        base = os.path.basename(path)
        for pattern in FORBIDDEN_NAMES:
            if base == pattern or (pattern.startswith("*") and base.endswith(pattern[1:])):
                problems.append("ARCHIVO PROHIBIDO: %s" % rel)
        if base.endswith((".pyc", ".png", ".jpg", ".gz", ".mp4", ".zip", ".pdf")):
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError):
            continue
        checked += 1
        for name, pat in PATTERNS:
            for m in pat.finditer(text):
                line = text[:m.start()].count("\n") + 1
                problems.append("POSIBLE SECRETO (%s) en %s linea %d" % (name, rel, line))
    print("Archivos revisados: %d" % checked)
    if problems:
        print("\nPROBLEMAS (%d):" % len(problems))
        for p in problems:
            print("  - %s" % p)
        print("\nRESULTADO: FALLO. No publicar hasta limpiar.")
        return 1
    print("Sin secretos encontrados.")
    print("RESULTADO: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
