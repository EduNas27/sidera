"""Teclado virtual para os testes: digita na sessão isolada pelo protocolo zwp_virtual_keyboard_v1, sem programa extra."""
import array
import ctypes
import os
import socket
import struct
import time

TECLAS = {c: n for n, l in ((16, "qwertyuiop"), (30, "asdfghjkl"), (44, "zxcvbnm")) for n, c in enumerate(l, n)} | {
    "\n": 28, "ESC": 1, "TAB": 15, "CAPS": 58, "ESQ": 105, "DIR": 106, " ": 57, "APAGA": 14}


def _mapa() -> bytes:
    x = ctypes.CDLL("libxkbcommon.so.0")
    for f in ("xkb_context_new", "xkb_keymap_new_from_names", "xkb_keymap_get_as_string"):
        getattr(x, f).restype = ctypes.c_void_p
    k = x.xkb_keymap_new_from_names(ctypes.c_void_p(x.xkb_context_new(0)), None, 0)
    return ctypes.string_at(x.xkb_keymap_get_as_string(ctypes.c_void_p(k), 1)) + b"\0"


class Teclado:
    def __init__(self):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ["WAYLAND_DISPLAY"]))
        self.s.settimeout(1)
        self._manda(1, 1, struct.pack("I", 2))               # wl_display.get_registry → 2
        self._manda(1, 0, struct.pack("I", 3))               # sync → 3
        globais, buf = {}, b""
        while True:
            buf += self.s.recv(65536)
            fim = False
            while len(buf) >= 8 and len(buf) >= struct.unpack("II", buf[:8])[1] >> 16:
                obj, x = struct.unpack("II", buf[:8])
                c, buf = buf[8:x >> 16], buf[x >> 16:]
                if obj == 2 and x & 0xffff == 0:
                    n, t = struct.unpack("II", c[:8])
                    globais[c[8:7 + t].decode()] = n
                fim |= obj == 3
            if fim:
                break
        self._liga(globais, "wl_seat", 1, 4)
        self._liga(globais, "zwp_virtual_keyboard_manager_v1", 1, 5)
        self._manda(5, 0, struct.pack("II", 4, 6))
        m = _mapa()
        fd = os.memfd_create("mapa")
        os.write(fd, m)
        self._manda(6, 0, struct.pack("II", 1, len(m)), fd)
        self.caps = False
        time.sleep(.2)

    def _liga(self, g, nome, versao, novo):
        b = nome.encode() + b"\0"
        self._manda(2, 0, struct.pack("II", g[nome], len(b)) + b.ljust((len(b) + 3) // 4 * 4, b"\0") + struct.pack("II", versao, novo))

    def _manda(self, obj, op, corpo=b"", fd=None):
        m = struct.pack("II", obj, (8 + len(corpo)) << 16 | op) + corpo
        self.s.sendmsg([m], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", [fd]))] if fd is not None else [])

    def tecla(self, t):
        for aperta in (1, 0):
            self._manda(6, 1, struct.pack("III", int(time.monotonic() * 1000) & 0xffffffff, TECLAS[t], aperta))
            time.sleep(.03)
        if t == "CAPS":
            self.caps = not self.caps
            self._manda(6, 2, struct.pack("IIII", 0, 0, 2 if self.caps else 0, 0))
            time.sleep(.03)

    def digita(self, texto):
        for c in texto:
            self.tecla(c)
