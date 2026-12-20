#!/usr/bin/python3 -I
# Sidera — testa uma pilha PAM com o leitor de verdade, sem root e sem mexer no sistema.
# Pasta com cópias dos arquivos (o serviço + system-auth, password-auth, postlogin):
#   PAM_PASTA=<pasta> ferramentas/digital/testar-pam.py sudo "$USER" ""   ("" = Enter vazio)
# Sem PAM_PASTA usa o /etc/pam.d de verdade (só lê).
import ctypes, ctypes.util, sys, time
libpam = ctypes.CDLL(ctypes.util.find_library("pam"))
libc = ctypes.CDLL(ctypes.util.find_library("c"))
libc.calloc.restype = ctypes.c_void_p
libc.strdup.restype = ctypes.c_void_p
class Msg(ctypes.Structure): _fields_ = [("style", ctypes.c_int), ("msg", ctypes.c_char_p)]
class Resp(ctypes.Structure): _fields_ = [("resp", ctypes.c_void_p), ("code", ctypes.c_int)]
CONV = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.POINTER(Msg)),
                        ctypes.POINTER(ctypes.POINTER(Resp)), ctypes.c_void_p)
class Conv(ctypes.Structure): _fields_ = [("conv", CONV), ("data", ctypes.c_void_p)]
servico, usuario, *resps = sys.argv[1:]
resps = resps or [""]
t0 = time.time(); n = [0]
def conv(num, msgs, out, _):
    r = libc.calloc(num, ctypes.sizeof(Resp)); arr = ctypes.cast(r, ctypes.POINTER(Resp))
    for i in range(num):
        m = msgs[i].contents; txt = (m.msg or b"").decode(errors="replace")
        if m.style in (1, 2):   # pedido (sem eco / com eco)
            v = resps[min(n[0], len(resps) - 1)]; n[0] += 1
            print(f"[{time.time()-t0:5.1f}s] PEDIDO: {txt!r} -> {'(vazio)' if v == '' else '(senha)'}", flush=True)
            arr[i].resp = libc.strdup(v.encode())
        else:
            print(f"[{time.time()-t0:5.1f}s] AVISO: {txt}", flush=True)
    out[0] = arr; return 0
cb = CONV(conv); c = Conv(cb, None); h = ctypes.c_void_p()
import os
pasta = os.environ.get("PAM_PASTA")
if pasta:
    libpam.pam_start_confdir(servico.encode(), usuario.encode(), ctypes.byref(c), pasta.encode(), ctypes.byref(h))
else:
    libpam.pam_start(servico.encode(), usuario.encode(), ctypes.byref(c), ctypes.byref(h))
r = libpam.pam_authenticate(h, 0)
libpam.pam_strerror.restype = ctypes.c_char_p
print(f"[{time.time()-t0:5.1f}s] RESULTADO: {r} ({libpam.pam_strerror(h, r).decode()}) pedidos={n[0]}")
libpam.pam_end(h, r)
