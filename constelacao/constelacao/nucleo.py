"""Leitura do sistema: tudo de /proc, /sys e D-Bus, sem root. Não depende de tela.

O que o aparelho não informa volta como None, e as telas mostram "—" (nunca um número inventado).
"""
from __future__ import annotations

import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from .lingua import lingua, tr

SYS, PROC = Path("/sys"), Path("/proc")
PERFIS = [("power-saver", "Economia"), ("balanced", "Equilíbrio"), ("performance", "Desempenho")]


# ---------------------------------------------------------------- ajudas
def ler(p, padrao=None):
    try:
        return Path(p).read_text(errors="replace").strip()
    except OSError:
        return padrao


def ler_int(p):
    t = ler(p)
    try:
        return int(t)
    except (TypeError, ValueError):
        return None


def rodar(*cmd, limite=8) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=limite, env={**os.environ, "LC_ALL": "C.UTF-8"})
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def num(v, casas=1) -> str:
    if v is None:
        return "—"
    t = f"{v:,.{casas}f}"
    if lingua() in ("en", "zh", "ja", "ko"):
        return t
    return t.replace(",", "\0").replace(".", ",").replace("\0", "\u00a0" if lingua() in ("fr", "ru") else ".")


def bytes_txt(b) -> str:
    if b is None:
        return "—"
    for un, d in (("TB", 1024 ** 4), ("GB", 1024 ** 3), ("MB", 1024 ** 2)):
        if b >= d:
            v = b / d
            return f"{num(v, 1 if un != 'MB' or v < 10 else 0)} {un}"
    return f"{b / 1024:.0f} KB"


def taxa_txt(b) -> str:
    if b is None:
        return "—"
    return "0" if b < 512 else bytes_txt(b) + "/s"


def uso_txt(v) -> str:
    return "0%" if v < .05 else f"{num(v, 1 if v < 10 else 0)}%"


def pct(v) -> str:
    return "—" if v is None else f"{v:.0f}%"


def graus(v) -> str:
    return "—" if v is None else f"{v:.0f} °C"


def tempo_txt(s) -> str:
    if s is None:
        return "—"
    m = int(s // 60)
    d, h, m = m // 1440, m // 60 % 24, m % 60
    return f"{d} d {h} h" if d else f"{h} h {m} min" if h else f"{m} min"


# ---------------------------------------------------------------- medidas gerais
@dataclass
class Medida:
    quando: float = 0
    cpu: float = 0
    linhas: list = field(default_factory=list)
    ghz: float | None = None
    temp: float | None = None
    ventoinha: int | None = None          # rpm; None = sem sensor
    gpu: float | None = None
    mem_usada: int = 0
    mem_total: int = 1
    swap_usada: int = 0
    swap_total: int = 0
    baixa: float | None = None
    envia: float | None = None
    rede_tipo: str = ""
    le: float | None = None
    grava: float | None = None
    disco_pct: float = 0
    disco_livre: int = 0
    disco_temp: float | None = None
    bat: float | None = None
    bat_estado: str = ""                  # Charging, Discharging, Full, Not charging
    bat_w: float | None = None
    bat_resta: float | None = None        # segundos até acabar ou até encher
    bat_v: float | None = None
    tomada: bool = True
    ligado: float = 0

    @property
    def mem_pct(self):
        return 100 * self.mem_usada / self.mem_total

    @property
    def descarregando(self):
        return self.bat_estado == "Discharging"

    def ventoinha_txt(self):
        return "sem sensor" if self.ventoinha is None else "parada" if self.ventoinha == 0 else f"{num(self.ventoinha, 0)} rpm"

    def bat_txt(self):
        if self.bat is None:
            return "sem bateria"
        if self.descarregando:
            return tempo_txt(self.bat_resta) if self.bat_resta else "calculando"
        if self.bat_estado == "Charging":
            return f"cheia em {tempo_txt(self.bat_resta)}" if self.bat_resta else "carregando"
        return "cheia, na tomada" if self.bat_estado == "Full" else "na tomada"


class Leitor:
    """Guarda a leitura anterior para calcular porcentagens e taxas."""

    def __init__(self):
        self._cpu = self._net = self._dsk = None
        self._t = 0.0
        self._w = None
        self._achar()
        self.ler()

    def _achar(self):
        self.hw = {}
        for h in sorted((SYS / "class/hwmon").glob("hwmon*")):
            self.hw.setdefault(ler(h / "name", ""), h)
        self.s_temp = next((self.hw[n] / "temp1_input" for n in ("k10temp", "coretemp", "zenpower", "cpu_thermal", "thinkpad", "acpitz")
                            if n in self.hw), None)
        self.s_vent = next((f for h in self.hw.values() for f in sorted(h.glob("fan*_input"))), None)
        self.s_disco = self.hw["nvme"] / "temp1_input" if "nvme" in self.hw else None
        self.s_gpu = next(iter(sorted((SYS / "class/drm").glob("card?/device/gpu_busy_percent"))), None)
        self.s_bat = next((p for p in sorted((SYS / "class/power_supply").glob("*"))
                           if ler(p / "type") == "Battery" and ler(p / "scope") != "Device"), None)
        self.s_ac = [p / "online" for p in (SYS / "class/power_supply").glob("*") if ler(p / "type") == "Mains"]
        self.freqs = sorted((SYS / "devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_cur_freq"))

    @staticmethod
    def _temp(p):
        v = ler_int(p) if p else None
        return v / 1000 if v else None

    def ler(self) -> Medida:
        agora = time.monotonic()
        dt = agora - self._t
        m = Medida(quando=time.time())
        # processador
        cpu = []
        for l in (PROC / "stat").read_text().splitlines():
            if not l.startswith("cpu"):
                break
            v = [int(x) for x in l.split()[1:9]]
            cpu.append((sum(v), v[3] + v[4]))
        if self._cpu and len(self._cpu) == len(cpu):
            u = [max(0.0, min(100.0, 100 * (1 - (b[1] - a[1]) / (b[0] - a[0])))) if b[0] > a[0] else 0.0
                 for a, b in zip(self._cpu, cpu)]
            m.cpu, m.linhas = u[0], u[1:]
        else:
            m.linhas = [0.0] * (len(cpu) - 1)
        self._cpu = cpu
        fs = [f for f in map(ler_int, self.freqs) if f]
        m.ghz = sum(fs) / len(fs) / 1e6 if fs else None
        m.temp, m.disco_temp = self._temp(self.s_temp), self._temp(self.s_disco)
        m.ventoinha = ler_int(self.s_vent) if self.s_vent else None
        m.gpu = ler_int(self.s_gpu) if self.s_gpu else None
        # memória
        mi = {k: int(v.split()[0]) * 1024 for k, v in (l.split(":", 1) for l in (PROC / "meminfo").read_text().splitlines())}
        m.mem_total, m.mem_usada = mi["MemTotal"], mi["MemTotal"] - mi["MemAvailable"]
        m.swap_total, m.swap_usada = mi["SwapTotal"], mi["SwapTotal"] - mi["SwapFree"]
        # rede: só placas de verdade (sem docker, pontes e loopback)
        rx = tx = 0
        for l in (PROC / "net/dev").read_text().splitlines()[2:]:
            nome, d = l.split(":", 1)
            nome = nome.strip()
            if (SYS / "class/net" / nome / "device").exists():
                d = d.split()
                rx, tx = rx + int(d[0]), tx + int(d[8])
                if ler(SYS / "class/net" / nome / "operstate") == "up" and not m.rede_tipo:
                    m.rede_tipo = "Wi-Fi" if (SYS / "class/net" / nome / "wireless").exists() else "Cabo"
        if self._net and dt > 0:
            m.baixa, m.envia = max(0, rx - self._net[0]) / dt, max(0, tx - self._net[1]) / dt
        self._net = (rx, tx)
        # disco
        r = w = 0
        for b in (SYS / "block").iterdir():
            if (b / "device").exists():
                s = (ler(b / "stat") or "").split()
                if len(s) > 6:
                    r, w = r + int(s[2]) * 512, w + int(s[6]) * 512
        if self._dsk and dt > 0:
            m.le, m.grava = max(0, r - self._dsk[0]) / dt, max(0, w - self._dsk[1]) / dt
        self._dsk = (r, w)
        st = os.statvfs("/")
        m.disco_pct = 100 * (st.f_blocks - st.f_bfree) / max(1, st.f_blocks - st.f_bfree + st.f_bavail)
        m.disco_livre = st.f_bavail * st.f_frsize
        self._bateria(m)
        m.ligado = float((PROC / "uptime").read_text().split()[0])
        self._t = agora
        return m

    def _bateria(self, m: Medida):
        m.tomada = any(ler_int(p) == 1 for p in self.s_ac) if self.s_ac else True
        b = self.s_bat
        if not b:
            return
        m.bat, m.bat_estado = ler_int(b / "capacity"), ler(b / "status", "")
        v = ler_int(b / "voltage_now")
        m.bat_v = v / 1e6 if v else None
        w = ler_int(b / "power_now")
        if w is None and v and (i := ler_int(b / "current_now")) is not None:
            w = i * v / 1e6
        m.bat_w = abs(w) / 1e6 if w is not None else None
        cheia, agora = (ler_int(b / "energy_full"), ler_int(b / "energy_now"))
        if cheia is None and v and (cf := ler_int(b / "charge_full")) and (cn := ler_int(b / "charge_now")) is not None:
            cheia, agora = cf * v / 1e6, cn * v / 1e6
        # média móvel: o consumo pula muito de um segundo para o outro
        if m.bat_w and m.bat_estado in ("Charging", "Discharging"):
            mesmo = self._w and self._w[0] == m.bat_estado
            self._w = (m.bat_estado, self._w[1] * 0.9 + m.bat_w * 0.1 if mesmo else m.bat_w)
            if cheia and agora is not None and self._w[1] > 0.3:
                falta = agora if m.descarregando else max(0, cheia * (ler_int(b / "charge_control_end_threshold") or 100) / 100 - agora)
                m.bat_resta = falta / 1e6 / self._w[1] * 3600
        else:
            self._w = None


# ---------------------------------------------------------------- perfil de energia e brilho (D-Bus)
def _bus(sistema=True):
    from gi.repository import Gio
    return Gio.bus_get_sync(Gio.BusType.SYSTEM if sistema else Gio.BusType.SESSION, None)


def _chamar(dest, obj, iface, metodo, args=None, limite=4000):
    from gi.repository import Gio
    return _bus().call_sync(dest, obj, iface, metodo, args, None, Gio.DBusCallFlags.NONE, limite, None).unpack()


def dbus_props(dest, obj, iface) -> dict:
    from gi.repository import GLib
    try:
        return _chamar(dest, obj, "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (iface,)))[0]
    except GLib.Error:
        return {}


_PP = ("net.hadess.PowerProfiles", "/net/hadess/PowerProfiles", "net.hadess.PowerProfiles")


def perfil_ler() -> str | None:
    return dbus_props(*_PP).get("ActiveProfile")


def perfil_nome(p) -> str:
    return dict(PERFIS).get(p, "indisponível")


def perfil_definir(p: str) -> tuple[bool, str]:
    from gi.repository import GLib
    try:
        _chamar(_PP[0], _PP[1], "org.freedesktop.DBus.Properties", "Set",
                GLib.Variant("(ssv)", (_PP[2], "ActiveProfile", GLib.Variant("s", p))), 10000)
        return True, f"Perfil {perfil_nome(p)} ligado."
    except GLib.Error as e:
        return False, "O sistema não deixou trocar o perfil: " + e.message.split(": ", 1)[-1]


def brilho_reduzir(alvo=0.2) -> tuple[bool, str]:
    """Baixa o brilho pelo logind (sem root). Nunca aumenta."""
    from gi.repository import GLib
    for b in (SYS / "class/backlight").glob("*"):
        mx, at = ler_int(b / "max_brightness"), ler_int(b / "brightness")
        if not mx or at is None:
            continue
        novo = int(mx * alvo)
        if at <= novo:
            return True, "A tela já está bem escura."
        try:
            _chamar("org.freedesktop.login1", "/org/freedesktop/login1/session/auto", "org.freedesktop.login1.Session",
                    "SetBrightness", GLib.Variant("(ssu)", ("backlight", b.name, novo)))
            return True, "Pronto, tela mais escura."
        except GLib.Error as e:
            return False, "Não consegui mudar o brilho: " + e.message.split(": ", 1)[-1]
    return False, "Esta tela não deixa mudar o brilho por aqui."


# ---------------------------------------------------------------- hardware e sistema
def _os() -> dict:
    return dict((k, v.strip('"')) for k, v in (l.split("=", 1) for l in (ler("/etc/os-release") or "").splitlines() if "=" in l))


def _modulos():
    t = rodar("udevadm", "info", "-q", "property", "/sys/devices/virtual/dmi/id")
    p = dict(l.split("=", 1) for l in t.splitlines() if "=" in l)
    r = []
    for i in range(16):
        tam = p.get(f"MEMORY_DEVICE_{i}_SIZE", "")
        if tam.isdigit() and int(tam):
            r.append((int(tam), p.get(f"MEMORY_DEVICE_{i}_CONFIGURED_SPEED_MTS") or p.get(f"MEMORY_DEVICE_{i}_SPEED_MTS")))
    return r


def mem_instalada(total: int) -> int:
    global _INST
    if _INST is None:
        _INST = sum(t for t, _ in _modulos())
    return _INST or total


_INST = None


def _pci(padrao: str) -> str:
    for l in rodar("lspci").splitlines():
        if re.search(padrao, l, re.I):
            t = re.sub(r"\(rev .*?\)|Corporation|Co\., Ltd\.|Semiconductor|Advanced Micro Devices, Inc\.|, Inc\.|\[AMD/ATI\]", "",
                       l.split(": ", 1)[1])
            m = re.search(r"\[([^\]]+)\]\s*$", t.strip())
            if m and "Radeon" in m[1]:
                return "AMD " + m[1].split(" / ")[0].replace("Radeon Vega Series", "Radeon Vega")
            return re.sub(r" (PCIe )?(Wireless )?(Network )?(Adapter|Controller)$", "", " ".join(t.split()))
    return "—"


def _smart() -> dict:
    from gi.repository import GLib
    try:
        objs = _chamar("org.freedesktop.UDisks2", "/org/freedesktop/UDisks2", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")[0]
    except GLib.Error:
        return {}
    raiz = os.path.basename(os.path.realpath("/dev/" + _disco_raiz()))
    alvo = next((v["org.freedesktop.UDisks2.Block"]["Drive"] for k, v in objs.items() if k.endswith("/block_devices/" + raiz)
                 and "org.freedesktop.UDisks2.Block" in v), None)
    o = objs.get(alvo, {})
    d = {"modelo": o.get("org.freedesktop.UDisks2.Drive", {}).get("Model")}
    if "org.freedesktop.UDisks2.NVMe.Controller" in o:
        try:
            a = _chamar("org.freedesktop.UDisks2", alvo, "org.freedesktop.UDisks2.NVMe.Controller", "SmartGetAttributes",
                        GLib.Variant("(a{sv})", ({},)))[0]
            d["vida"], d["gravado"] = max(0, 100 - a["percent_used"]), a["total_data_written"]
        except (GLib.Error, KeyError):
            pass
    elif (ata := o.get("org.freedesktop.UDisks2.Drive.Ata")) and ata.get("SmartSupported"):
        d["falhando"] = ata.get("SmartFailing")
    return d


def _disco_raiz() -> str:
    """Nome do disco físico onde está a raiz (atravessa LUKS e LVM)."""
    fonte = rodar("findmnt", "-no", "SOURCE", "/").split("[")[0].strip()
    l = [x.split() for x in rodar("lsblk", "-srno", "NAME,TYPE", fonte).splitlines()] if fonte else []
    return next((x[0] for x in l if len(x) > 1 and x[1] == "disk"), "")


def _cifrado() -> str:
    fonte = rodar("findmnt", "-no", "SOURCE", "/").split("[")[0].strip()
    return "LUKS, com senha no início" if fonte and "crypt" in rodar("lsblk", "-srno", "TYPE", fonte).split() else "sem criptografia"


def _wifi() -> str:
    for l in rodar("nmcli", "-t", "-f", "IN-USE,SIGNAL", "dev", "wifi", "list", "--rescan", "no").splitlines():
        if l.startswith("*"):
            return f"sinal {l.split(':')[1]}%"
    return "desconectado"


def _bluetooth() -> str:
    from gi.repository import GLib
    try:
        objs = _chamar("org.bluez", "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")[0]
    except GLib.Error:
        return "indisponível"
    if not any(o.get("org.bluez.Adapter1", {}).get("Powered") for o in objs.values()):
        return "desligado"
    n = [d.get("Alias", "aparelho") for o in objs.values() if (d := o.get("org.bluez.Device1")) and d.get("Connected")]
    return ", ".join(n) if n else "ligado, nenhum aparelho"


def _usb() -> str:
    n = []
    for d in (SYS / "bus/usb/devices").glob("*"):
        if ler(d / "bDeviceClass") not in (None, "09") and ler(d / "removable") == "removable":
            n.append(ler(d / "product") or ler(d / "manufacturer") or "aparelho sem nome")
    return ", ".join(n) if n else "nenhum aparelho"


def _digital() -> str:
    from gi.repository import GLib
    try:
        c = _chamar("net.reactivated.Fprint", "/net/reactivated/Fprint/Manager", "net.reactivated.Fprint.Manager", "GetDefaultDevice")[0]
        return dbus_props("net.reactivated.Fprint", c, "net.reactivated.Fprint.Device").get("name", "presente")
    except GLib.Error:
        return "não encontrado"


def _tela() -> str:
    r = []
    for s in sorted((SYS / "class/drm").glob("card*-*")):
        if ler(s / "status") == "connected" and (modos := ler(s / "modes")):
            r.append(modos.splitlines()[0].replace("x", " × "))
    return ", ".join(r) or "—"


def aparelho() -> str:
    v, n = ler(SYS / "class/dmi/id/product_version", ""), ler(SYS / "class/dmi/id/product_name", "")
    return v if "think" in v.lower() or "idea" in v.lower() else n or v or "Este computador"


_FIXO: dict = {}


def hardware(m: Medida, picos: dict | None = None) -> list:
    """[(seção, ícone, [(rótulo, valor)])]. Demora na primeira vez: chame fora da linha da tela."""
    f, picos = _FIXO, picos or {}
    if not f:
        so = _os()
        cpu = ler("/proc/cpuinfo", "")
        ids = set(re.findall(r"physical id\s*: (\d+).*?core id\s*: (\d+)", cpu, re.S))
        ini = rodar("systemd-analyze", "time")
        t = re.search(r"= ((?:\d+min )?[\d.]+m?s)", ini)
        rpm = rodar("rpm", "-qa", "--qf", ".", limite=30)
        flat = rodar("flatpak", "list", "--columns=application")
        f.update(versao=f"{so.get('NAME', 'Linux').replace(' Linux', '')} {so.get('VERSION_ID', '')}".strip(), kernel=os.uname().release,
                 cpu=re.sub(r"\(R\)|\(TM\)| CPU.*| with .*| Processor", "", (re.search(r"model name\s*: (.*)", cpu) or ["", "—"])[1]).strip(),
                 nucleos=len(ids) or None, linhas=os.cpu_count(), inicio=_segundos(t[1]) if t else "—",
                 pacotes=", ".join(x for x in (f"{num(len(rpm), 0)} RPM" if rpm else "", f"{len(flat.split())} Flatpak" if flat else "") if x) or "—",
                 mods=_modulos(), gpu=_pci(r"vga|3d controller|display"), wifi=_pci(r"network controller|wireless"), cifra=_cifrado(),
                 digital=_digital())
    s = _smart()
    b = bateria_detalhes()
    zr = ler(SYS / "block/zram0/mm_stat")
    vel = {v for _, v in f["mods"] if v}
    mem = [("Total", f"{mem_instalada(m.mem_total) / 1024 ** 3:.0f} GB")]
    mem += [(f"Módulo {i + 1}", f"{t // 1024 ** 3} GB") for i, (t, _) in enumerate(f["mods"])]
    mem += [("Velocidade", " e ".join(sorted(vel)) + " MT/s" if vel else "—"),
            ("Compactada (zram)", bytes_txt(int(zr.split()[0])) + " em uso" if zr else "desligada")]
    pt, atg = picos.get("temp"), picos.get("calor", 0)
    amb = {"umbriel": "Noctalia com Umbriel"}.get(os.environ.get("XDG_CURRENT_DESKTOP", "").lower(), os.environ.get("XDG_CURRENT_DESKTOP") or "—")
    vida = f"{s['vida']}% de vida útil" if "vida" in s else {True: "com falha", False: "boa"}.get(s.get("falhando"), "não informada")
    return [
        ("Sistema", [("Versão", f["versao"]), ("Kernel", f["kernel"]), ("Ambiente", amb), ("Ligado há", tempo_txt(m.ligado)),
                     ("Início do sistema", f["inicio"]), ("Pacotes", f["pacotes"])]),
        ("Processador", [("Modelo", f["cpu"]), ("Núcleos e linhas", f"{f['nucleos'] or '—'} núcleos, {f['linhas']} linhas"),
                         ("Frequência agora", f"{num(m.ghz)} GHz" if m.ghz else "—"),
                         ("Temperatura", graus(m.temp) + (f", pico de {pt:.0f} °C hoje" if pt else "")),
                         ("Ventoinha", m.ventoinha_txt()),
                         ("Limite de calor", {0: "não atingido hoje", 1: "atingido 1 vez hoje"}.get(atg, f"atingido {atg} vezes hoje"))]),
        ("Memória", mem),
        ("Bateria", b or [("Bateria", "este aparelho não tem")]),
        ("Disco", [("Modelo", s.get("modelo") or "—"), ("Saúde", vida), ("Temperatura", graus(m.disco_temp)),
                   ("Total gravado", bytes_txt(s.get("gravado"))), ("Ocupado", f"{m.disco_pct:.0f}%, {bytes_txt(m.disco_livre)} livres"),
                   ("Criptografia", f["cifra"])]),
        ("Vídeo, rede e aparelhos", [("Placa de vídeo", f["gpu"]), ("Tela", _tela()), ("Wi-Fi", f"{f['wifi']}, {_wifi()}"),
                                     ("Bluetooth", _bluetooth()), ("USB", _usb()), ("Leitor de digital", f["digital"])]),
    ]


def _segundos(t: str) -> str:
    m = re.match(r"(?:(\d+)min )?([\d.]+)(m?s)", t)
    s = int(m[1] or 0) * 60 + float(m[2]) / (1000 if m[3] == "ms" else 1)
    return f"{s:.0f} s" if s < 120 else f"{s // 60:.0f} min {s % 60:.0f} s"


def bateria_detalhes() -> list:
    b = next((p for p in (SYS / "class/power_supply").glob("*") if ler(p / "type") == "Battery" and ler(p / "scope") != "Device"), None)
    if not b:
        return []
    ch, or_ = (ler_int(b / "energy_full") or ler_int(b / "charge_full")), (ler_int(b / "energy_full_design") or ler_int(b / "charge_full_design"))
    w, v, ci, lim = (ler_int(b / x) for x in ("power_now", "voltage_now", "cycle_count", "charge_control_end_threshold"))
    ac = any(ler_int(p / "online") == 1 for p in (SYS / "class/power_supply").glob("*") if ler(p / "type") == "Mains")
    return [("Saúde", f"{min(100, 100 * ch / or_):.0f}% da capacidade original" if ch and or_ else "—"), ("Ciclos de carga", str(ci) if ci else "—"),
            ("Consumo agora", "nenhum, na tomada" if ac and not w else f"{num(w / 1e6)} W" if w is not None else "—"),
            ("Tensão", f"{num(v / 1e6)} V" if v else "—"), ("Parar de carregar em", f"{lim}%" if lim else "—"),
            ("Carregador", "conectado" if ac else "desconectado")]


def relatorio(secoes) -> str:
    t = [f"Constelação — {aparelho()}", tr(time.strftime("Relatório de %d/%m/%Y, %H:%M")), ""]
    for nome, linhas in secoes:
        nome = tr(nome)
        t += [nome, "-" * len(nome)] + [f"{tr(a):<22} {tr(b)}" for a, b in linhas] + [""]
    return "\n".join(t)


def pasta_documentos() -> Path:
    d = rodar("xdg-user-dir", "DOCUMENTS").strip()
    return Path(d) if d and Path(d).is_dir() else Path.home()


def relatorio_salvar(secoes) -> Path:
    p = pasta_documentos() / time.strftime("Constelação %Y-%m-%d %Hh%M.txt")
    p.write_text(relatorio(secoes))
    return p
