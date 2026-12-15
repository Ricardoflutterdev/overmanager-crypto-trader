"""Reinicia el servidor del dashboard cripto de forma controlada."""
import os
import signal
import subprocess
import sys
import time
import urllib.request

PORT = 8898
HERE = "/opt/data/crypto-trader"

# 1) buscar el PID por el puerto, sin pkill (evita bloquear la sesion)
pids = []
for pid_dir in os.listdir("/proc"):
    if not pid_dir.isdigit():
        continue
    try:
        with open("/proc/%s/cmdline" % pid_dir, "rb") as fh:
            cmd = fh.read().decode("utf-8", "replace")
    except OSError:
        continue
    if "server.py" in cmd and str(PORT) in cmd:
        pids.append(int(pid_dir))

for pid in pids:
    print("deteniendo pid", pid)
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError as e:
        print("  no se pudo:", e)
time.sleep(2)

# 2) relanzar
log = open(os.path.join(HERE, "server.log"), "a")
proc = subprocess.Popen([sys.executable, "server.py", "--port", str(PORT), "--symbol", "BTCUSDT"],
                        cwd=HERE, stdout=log, stderr=log, start_new_session=True)
print("nuevo pid:", proc.pid)

# 3) esperar a que responda
for i in range(20):
    time.sleep(1.5)
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/health" % PORT, timeout=10) as r:
            print("vivo:", r.status)
            break
    except Exception as e:
        print("esperando...", e)
else:
    print("el servidor no respondio")

# 4) verificar que el HTML nuevo trae el webhook de estado
with urllib.request.urlopen("http://127.0.0.1:%d/dashboard" % PORT, timeout=20) as r:
    html = r.read().decode("utf-8", "replace")
print("HTML con estado-cripto:", "estado-cripto" in html)
