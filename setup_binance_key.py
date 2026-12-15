"""Configura la API key de Binance para el PoC.

NO pide ni imprime la llave. El usuario la pega en /opt/data/crypto-trader/.env
o la deja en el entorno del contenedor. Este script solo verifica y prueba.

    python3 setup_binance_key.py --check      # solo verifica el entorno
    python3 setup_binance_key.py --test       # prueba contra TESTNET (sin dinero real)
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import binance_feed as bf  # noqa: E402

KEY_ENV = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


def read_env_file():
    env = {}
    if os.path.exists(KEY_ENV):
        with open(KEY_ENV, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def load_key():
    """La llave sale del entorno o del .env local. Nunca se imprime."""
    env = read_env_file()
    key = os.environ.get("BINANCE_API_KEY") or env.get("BINANCE_API_KEY")
    secret = os.environ.get("BINANCE_API_SECRET") or env.get("BINANCE_API_SECRET")
    if key:
        os.environ["BINANCE_API_KEY"] = key
    if secret:
        os.environ["BINANCE_API_SECRET"] = secret
    return bool(key), bool(secret)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--test", action="store_true", help="prueba contra TESTNET")
    a = ap.parse_args()

    has_key, has_secret = load_key()
    print("BINANCE_API_KEY presente:", has_key)
    print("BINANCE_API_SECRET presente:", has_secret)
    if not (has_key and has_secret):
        print("\nFalta la llave. Formato del archivo %s:" % KEY_ENV)
        print("  BINANCE_API_KEY=...")
        print("  BINANCE_API_SECRET=...")
        print("\nPara probar sin dinero real, crea una key en https://testnet.binance.vision")
        return 1

    if a.test:
        os.environ["BINANCE_TESTNET"] = "1"
        print("\nModo TESTNET activado (no mueve dinero real).")
    try:
        acc = bf.account()
        print("Cuenta accesible. canTrade:", acc.get("canTrade"))
        print("Saldos con saldo:")
        for b in acc["balances"]:
            print("  %-6s libre %-14s bloqueado %s" % (b["asset"], b["free"], b["locked"]))
    except Exception as e:
        print("No se pudo leer la cuenta:", e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
