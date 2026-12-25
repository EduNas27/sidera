#!/usr/bin/env bash
# Liga uma máquina virtual de teste, sem janela, e controla por um arquivo de comando. Não usa administrador.
# Uso: vm.sh ligar <nome> <bios|uefi|seguro> [--iso arquivo] [--disco arquivo.qcow2] [--serial]
#      vm.sh foto <nome> <arquivo.png> · vm.sh tecla <nome> <tecla…> · vm.sh texto <nome> "…" · vm.sh clique <nome> x y
#      vm.sh energia <nome> (desliga direito) · vm.sh desligar <nome> (corta na hora)
# Sem /dev/kvm (virtualização desligada na BIOS) roda por emulação: bem mais lento, mesmo resultado.
# Emulando, usa um processador simples (PROC=Nehalem): sem AVX a emulação anda mais rápido.
set -euo pipefail
base="${XDG_RUNTIME_DIR:-/tmp}/sidera-vm"; acao="$1"; nome="$2"; shift 2; d="$base/$nome"; mkdir -p "$d"
qmp() { python3 -I - "$d/qmp" "$@" <<'P'
import json, socket, sys, time
s = socket.socket(socket.AF_UNIX); s.settimeout(30); s.connect(sys.argv[1]); f = s.makefile("rw")
def manda(c, **a):
    f.write(json.dumps({"execute": c, "arguments": a}) + "\n"); f.flush()
    while True:
        r = json.loads(f.readline())
        if "error" in r: sys.exit(str(r["error"]))
        if "return" in r: return r["return"]
f.readline(); manda("qmp_capabilities")
def teclas(*ks): manda("send-key", keys=[{"type": "qcode", "data": k} for k in ks]); time.sleep(.12)
MAPA = {" ": ["spc"], "-": ["minus"], ".": ["dot"], ",": ["comma"], "=": ["equal"], "\n": ["ret"], "/": ["slash"], ";": ["semicolon"], "_": ["shift", "minus"], ":": ["shift", "semicolon"]}
import os
if os.environ.get("TECLADO", "br") == "br": MAPA.update({"/": ["ro"], ";": ["slash"], ":": ["shift", "slash"]})
o, *r = sys.argv[2:]
if o == "foto": manda("screendump", filename=r[0], format="png"); time.sleep(.5)
elif o == "tecla":
    for t in r: teclas(*t.split("+"))
elif o == "texto":
    for c in r[0]: teclas(*(MAPA.get(c) or (["shift", c.lower()] if c.isupper() else [c])))
elif o == "clique":
    x, y = (int(int(v) * 32767 / t) for v, t in zip(r[:2], (int(r[2]) if len(r) > 2 else 1280, int(r[3]) if len(r) > 3 else 800)))
    manda("input-send-event", events=[{"type": "abs", "data": {"axis": "x", "value": x}}, {"type": "abs", "data": {"axis": "y", "value": y}}]); time.sleep(.2)
    for b in (True, False): manda("input-send-event", events=[{"type": "btn", "data": {"button": "left", "down": b}}]); time.sleep(.1)
elif o == "sair": manda("quit")
elif o == "desligar": manda("system_powerdown")
P
}
case "$acao" in
ligar)
    modo="$1"; shift; a=(-name "$nome" -m "${MEM:-4096}" -smp "${CPUS:-4}" -device virtio-vga,xres=1280,yres=800 -display none
        -device qemu-xhci -device usb-tablet -device virtio-rng-pci -nic user,model=virtio-net-pci
        -qmp "unix:$d/qmp,server,nowait" -serial "file:$d/serial.log" -pidfile "$d/pid" -daemonize)
    if [ -w /dev/kvm ]; then a+=(-accel kvm -cpu host); else a+=(-accel "tcg,thread=multi,tb-size=1024" -cpu "${PROC:-Nehalem}"); fi
    O=/usr/share/edk2/ovmf
    case "$modo" in
        bios)   a+=(-machine q35) ;;
        uefi)   cp -n "$O/OVMF_VARS_4M.qcow2" "$d/vars.qcow2" 2>/dev/null || true
                a+=(-machine q35 -drive "if=pflash,format=qcow2,readonly=on,file=$O/OVMF_CODE_4M.qcow2" -drive "if=pflash,format=qcow2,file=$d/vars.qcow2") ;;
        seguro) cp -n "$O/OVMF_VARS_4M.secboot.qcow2" "$d/vars-seguro.qcow2" 2>/dev/null || true
                a+=(-machine q35,smm=on -global driver=cfi.pflash01,property=secure,value=on
                    -drive "if=pflash,format=qcow2,readonly=on,file=$O/OVMF_CODE_4M.secboot.qcow2" -drive "if=pflash,format=qcow2,file=$d/vars-seguro.qcow2") ;;
    esac
    while [ $# -gt 0 ]; do case "$1" in
        --iso) a+=(-drive "file=$2,media=cdrom,readonly=on,if=none,id=cd" -device ide-cd,drive=cd,bootindex=1); shift 2 ;;
        --disco) a+=(-drive "file=$2,if=none,id=hd,format=qcow2,discard=unmap,cache=unsafe" -device virtio-blk-pci,drive=hd,bootindex=2); shift 2 ;;
        *) echo "opção: $1" >&2; exit 2 ;;
    esac; done
    qemu-system-x86_64 "${a[@]}"; echo "ligada: $nome ($modo)" ;;
desligar) qmp sair || true ;;
energia) qmp desligar ;;                                  # aperta o botão de energia: o sistema desliga sozinho
*) qmp "$acao" "$@" ;;
esac
