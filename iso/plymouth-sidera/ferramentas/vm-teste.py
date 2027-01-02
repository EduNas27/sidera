#!/usr/bin/env python3
"""Liga uma máquina virtual com a tela de boot e um disco com senha, erra a senha uma vez, acerta e fotografa. Sem root e sem rede.
   vm-teste.py <pasta feita pelo vm-preparar.sh> <senha> [limite em segundos]"""
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

P, SENHA = Path(sys.argv[1]), sys.argv[2]
LIMITE = int(sys.argv[3]) if len(sys.argv) > 3 else 160
uuid = (P / "uuid").read_text().strip()
serial, sock, fotos = P / "serial.log", P / "qmp", P / "fotos"
serial.unlink(missing_ok=True)
fotos.mkdir(exist_ok=True)
for f in fotos.glob("*.png"):
    f.unlink()
acel = ["-accel", "kvm", "-cpu", "host"] if Path("/dev/kvm").exists() else ["-accel", "tcg,thread=multi", "-cpu", "max"]
vm = subprocess.Popen(["qemu-system-x86_64", "-machine", "q35", *acel, "-smp", "4", "-m", "1536", "-nic", "none", "-display", "none",
                       "-device", "virtio-vga,xres=1920,yres=1080", "-kernel", str(P / "vmlinuz"), "-initrd", str(P / "initrd.img"),
                       "-drive", f"file={P / 'disco.img'},format=raw,if=virtio,snapshot=on", "-serial", f"file:{serial}", "-qmp", f"unix:{sock},server,nowait", "-no-reboot",
                       "-append", f"root=/dev/mapper/luks-{uuid} ro rd.luks.uuid={uuid} rhgb quiet splash plymouth.ignore-serial-consoles console=ttyS0 console=tty0 "
                                  "vconsole.keymap=us rd.luks.options=timeout=0 rd.timeout=0 selinux=0"])
t0, falhas = time.time(), 0


def ok(nome, v):
    global falhas
    falhas += not v
    print("ok   " if v else "FALHA", nome, f"({time.time() - t0:.0f} s)", flush=True)
    return v


def qmp(cmd, **a):
    fio.write(json.dumps({"execute": cmd, "arguments": a}) + "\n")
    fio.flush()
    while True:
        r = json.loads(fio.readline())
        if "return" in r or "error" in r:
            return r


def foto(nome=None):
    f = fotos / f"{nome or 'agora'}.png"
    r = qmp("screendump", filename=str(f), format="png")
    return Image.open(f).convert("RGB") if "return" in r else None


def cena(nome):
    """Fotografa e diz se o quadro está mesmo na tela: o meio da lua não pode estar preto."""
    im = foto(nome)
    return im is not None and im.size == (1920, 1080) and max(im.resize((192, 108)).crop((60, 10, 130, 75)).getextrema(), key=lambda c: c[1])[1] > 60


def campo():
    """O risco do campo de senha está na tela? É ele que diz que o Plymouth está esperando."""
    im = foto()
    if im is None or im.size != (1920, 1080):
        return False
    return sum(max(im.getpixel((x, 931))) > 70 for x in range(800, 1120, 8)) > 36


def digitar(s):
    for c in s:
        qmp("send-key", keys=[{"type": "qcode", "data": "ret" if c == "\n" else c}])
        time.sleep(.25)


def espera(cond, ate):
    while time.time() - t0 < ate and vm.poll() is None:
        if cond():
            return True
        time.sleep(1)
    return False


def disse(x):
    return serial.exists() and f"PROVA {x}" in serial.read_text(errors="replace")


try:
    while not sock.exists() and time.time() - t0 < 10:
        time.sleep(.1)
    s = socket.socket(socket.AF_UNIX)
    s.connect(str(sock))
    s.settimeout(30)
    fio = s.makefile("rw")
    fio.readline()
    qmp("qmp_capabilities")
    if ok("pede a senha do disco", espera(campo, LIMITE * .6)):
        time.sleep(1)
        foto("1-senha")
        digitar("errada")
        time.sleep(1.5)
        foto("2-digitando")
        digitar("\n")
        time.sleep(3)
        ok("senha errada: pede de novo, disco fechado", espera(campo, LIMITE * .8) and not disse("raiz"))
        foto("3-errada")
        digitar(SENHA + "\n")
        ok("senha certa: o disco abre e o sistema começa", espera(lambda: disse("raiz aberta: /dev/mapper/luks-"), LIMITE))
        ok("a tela continua depois do disco", espera(lambda: disse("plymouth vivo"), LIMITE))
        time.sleep(2)
        ok("  com a imagem na tela", cena("4-aberto"))
        for p in (35, 85):
            ok(f"atualização em {p}%", espera(lambda p=p: disse(f"atualizar {p}"), LIMITE))
            time.sleep(2)
            ok("  com a imagem na tela", cena(f"5-atualizar-{p}"))
        ok("desligando", espera(lambda: disse("desligar"), LIMITE + 20))
        time.sleep(2)
        ok("  com a imagem na tela", cena("6-desligando"))
        ok("o Plymouth não caiu no caminho", espera(lambda: disse("ainda vivo"), LIMITE + 40))
        ok("desliga sozinha", espera(lambda: False, LIMITE + 40) or vm.poll() is not None)
    else:
        foto("parou")
finally:
    if vm.poll() is None:
        vm.terminate()
        vm.wait(10)
    sock.unlink(missing_ok=True)
    (fotos / "agora.png").unlink(missing_ok=True)
print(f"{falhas} falhas")
sys.exit(bool(falhas))
