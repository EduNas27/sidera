"""Mostra o estado da máquina de teste; com "acorda", tira da suspensão. Uso: estado.py <nome> [acorda]"""
import json, os, socket, sys
s = socket.socket(socket.AF_UNIX); s.connect(f"{os.environ['XDG_RUNTIME_DIR']}/sidera-vm/{sys.argv[1]}/qmp"); f = s.makefile("rw")
def c(x):
    f.write(json.dumps({"execute": x}) + "\n"); f.flush()
    while True:
        r = json.loads(f.readline())
        if "return" in r or "error" in r: return r
f.readline(); c("qmp_capabilities"); print(c("query-status"))
if sys.argv[2:] == ["acorda"]: print(c("system_wakeup"), c("query-status"))
