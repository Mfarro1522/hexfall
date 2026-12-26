"""Todas las pruebas a la vez, cada una en su proceso. Al acabar, lo que fallo."""

import subprocess
import sys
import time
from pathlib import Path

t0, aqui = time.monotonic(), Path(__file__).resolve().parent
corren = {p.stem: subprocess.Popen([sys.executable, "-I", "-B", "-X", "utf8", str(p)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
          for p in sorted(aqui.glob("prueba_*.py"))}
fallan = 0
for nombre, p in corren.items():
    dice = p.communicate()[0]
    print(f"{'MAL ' if p.returncode else 'BIEN'} {nombre} ({dice.count('BIEN ')} comprobaciones)")
    if p.returncode:
        fallan += 1
        print("\n".join("    " + x for x in dice.splitlines() if not x.startswith("BIEN"))[-3000:])
print(f"{'HAY FALLOS' if fallan else 'TODO BIEN'} en {time.monotonic() - t0:.0f} s")
sys.exit(fallan)
