"""Con una tarea vieja en cola en disco, ¿llega al modelo? (sin red, simulacion)"""
import sys
from pathlib import Path
sys.argv[1:] = [str(Path(__file__).resolve().parents[1] / "lanzador.py")]
import sys, os, json, tempfile, importlib.util
from pathlib import Path
d = Path(tempfile.mkdtemp()); os.environ["FREEFALL_DATA_DIR"] = str(d); os.environ["FREEFALL_RUNS_DIR"] = str(d)
spec = importlib.util.spec_from_file_location("lanzador", sys.argv[1]); L = importlib.util.module_from_spec(spec); spec.loader.exec_module(L)
sys.stdout.reconfigure(encoding="utf-8"); os.environ[L.CLAVE] = 'x' * 24
t = L._TaskStore(d / "tasks.sqlite"); t.add("TAREA VIEJA"); t.close()
def contexto():
    j = max(d.glob("*.jsonl"), key=lambda p: p.stat().st_mtime); return next(e["context"] for e in map(json.loads, j.open(encoding="utf-8")) if e["type"] == "turn")
def corre():
    import contextlib, io, time
    with contextlib.redirect_stdout(io.StringIO()): L.cli.main(["run", "--provider", "fake:demo", "--decider", "local", "--config", str(L.AQUI / "config.toml"), "--text", "nueva"])
    time.sleep(1.1); return "TAREA VIEJA" in contexto()
print("sin el arreglo, la tarea vieja llega al modelo:", corre())
L.tareas.TaskStore = L.solo_esta_tarea
mal = corre(); print("con el arreglo, la tarea vieja llega al modelo:", mal); sys.exit(mal)
