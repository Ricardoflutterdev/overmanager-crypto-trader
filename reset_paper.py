"""Reinicia la papelera del PoC cripto (util para reiniciar la demostracion)."""
import json
import os
import sys

sys.path.insert(0, "/opt/data/crypto-trader")
import crypto_core as cc  # noqa: E402

led = cc.load_ledger()
print("antes: cash %.2f | posiciones %d | operaciones %d"
      % (led.get("cash", 0), len(led.get("positions", [])), len(led.get("trades", []))))
for p in led.get("positions", []):
    print("  posicion:", p.get("symbol"), p.get("qty"), "entrada", p.get("entry"))
for t in led.get("trades", []):
    print("  operacion:", t.get("date"), t.get("symbol"), t.get("qty"), t.get("status"))

led["cash"] = cc.DEFAULT_CONFIG["budget_usdt"]
led["positions"] = []
led["trades"] = []
led["realized_pnl"] = 0.0
led["equity_curve"] = []
led["start_equity"] = cc.DEFAULT_CONFIG["budget_usdt"]
cc.save_ledger(led)
print("despues: cash %.2f | posiciones %d | operaciones %d"
      % (led.get("cash", 0), len(led.get("positions", [])), len(led.get("trades", []))))
