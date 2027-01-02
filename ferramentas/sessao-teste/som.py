#!/usr/bin/env python3
"""Mede a resposta do equalizador: toca dez tons e compara o que chega na saída. Chamado pela som.sh."""
import json
import os
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np

if os.environ.get("SIDERA_SOM_DIRETO") != "1":
    sys.exit("rode pela som.sh")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "bin"))
import sidera_som as ss  # noqa: E402

D, TAXA, erros = Path(sys.argv[1]), 48000, []


def confere(nome, ok, extra=""):
    print(("ok    " if ok else "FALHA ") + nome, extra)
    ok or erros.append(nome)


def onda(arq, amp):
    t = np.arange(TAXA * 3) / TAXA
    x = sum(np.sin(2 * np.pi * f * t + i) for i, f in enumerate(ss.FAIXAS)) * amp
    with wave.open(str(arq), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(TAXA)
        w.writeframes(np.repeat((x * 32767).astype("<i2"), 2).tobytes())


def grava(saida) -> np.ndarray:
    """O que chega na saída enquanto a onda toca na saída padrão."""
    arq = D / "g.wav"
    arq.unlink(missing_ok=True)
    toca = subprocess.Popen(["pw-play", str(D / "tons.wav")])
    time.sleep(.5)
    g = subprocess.Popen(["pw-record", "--target", "0", "-P", "{ node.name = medidor }", "--rate", str(TAXA), "--channels", "2", str(arq)])
    for c in ("FL", "FR"):                                 # ligado à mão: o WirePlumber poria o gravador antes do filtro
        for _ in range(20):
            if subprocess.run(["pw-link", f"{saida}:monitor_{c}", f"medidor:input_{c}"], capture_output=True).returncode == 0:
                break
            time.sleep(.05)
    time.sleep(1.5)
    g.send_signal(2)
    g.wait()
    toca.wait()
    with wave.open(str(arq)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2)[:, 0] / 32768
    return x[-TAXA:]


def db(x) -> np.ndarray:
    s = np.abs(np.fft.rfft(x * np.hanning(len(x)))) / (len(x) / 4)
    return np.array([20 * np.log10(max(1e-7, s[max(0, f - 2):f + 3].max())) for f in ss.FAIXAS])


def padrao(nome):
    nos = json.loads(subprocess.run(["pw-dump"], capture_output=True, text=True).stdout)
    n = next(o["id"] for o in nos if o.get("info", {}) and o["info"].get("props", {}).get("node.name") == nome and o["type"].endswith("Node"))
    subprocess.run(["wpctl", "set-default", str(n)], check=True)
    time.sleep(.6)


onda(D / "tons.wav", .02)
padrao("caixa")
direto = grava("caixa")
ref = db(direto)
confere("som: desligado, sem filtro", not ss._no_vivo() and np.ptp(ref) < .1, f"{ref.min():.2f}..{ref.max():.2f} dB")
confere("som: liga", ss.mudar(ligado=True, ajuste="plano")[0])
confere("som: Plano não muda nada", np.abs(db(grava("caixa")) - ref).max() < .15)
for aj in ("graves", "vocal", "noite"):
    ok, msg = ss.mudar(ajuste=aj)
    g = ss.ganhos()
    quero = np.array([ss.resposta(g, f) for f in ss.FAIXAS]) + ss.ganho_geral(g)
    veio = db(grava("caixa")) - ref
    confere(f"som: {aj}", ok and np.abs(veio - quero).max() < .5, f"erro máximo {np.abs(veio - quero).max():.2f} dB, geral {ss.ganho_geral(g)} dB, pico {veio.max():+.1f}")
padrao("fone")
g = ss.ganhos()
quero = np.array([ss.resposta(g, f) for f in ss.FAIXAS]) + ss.ganho_geral(g)
veio = db(grava("fone")) - ref
confere("som: segue a troca para o fone", np.abs(veio - quero).max() < .5, f"erro máximo {np.abs(veio - quero).max():.2f} dB")
confere("som: a caixa fica muda", np.abs(grava("caixa")).max() < 1e-3)
padrao("caixa")
veio = db(grava("caixa")) - ref
confere("som: e volta para a caixa", np.abs(veio - quero).max() < .5)
ss.mudar(faixas=[12] * 10)
onda(D / "tons.wav", .095)                                  # quase no máximo
x = grava("caixa")
confere("som: tudo em +12 não passa do máximo", np.abs(x).max() < .999, f"pico {np.abs(x).max():.3f}, geral {ss.ganho_geral([12] * 10)} dB")
onda(D / "tons.wav", .02)
confere("som: salvar e apagar", ss.salvar("Meu fone")[0] and ss.estado()["ajuste"] == "Meu fone" and ss.apagar("Meu fone")[0] and ss.ganhos() == [12.0] * 10)
confere("som: não salva por cima de um pronto", not ss.salvar("Rock")[0])
confere("som: desliga", ss.mudar(ligado=False)[0])
time.sleep(.5)
confere("som: desligado volta ao direto", not ss._no_vivo() and np.abs(db(grava("caixa")) - ref).max() < .05)
toca = subprocess.Popen(["pw-play", "-P", "{ node.name = musica }", str(D / "tons.wav")])
time.sleep(.5)
onde = []
for liga in (True, False, True, False):                     # ligar e desligar com música tocando
    ss.mudar(ligado=liga)
    time.sleep(.25)
    elos = subprocess.run(["pw-link", "-l"], capture_output=True, text=True).stdout
    onde.append(f"musica:output_FL\n  |-> {ss.NO if liga else 'caixa'}:playback_FL" in elos)
confere("som: música tocando não fica muda ao ligar e desligar", all(onde) and toca.poll() is None, str(onde))
toca.wait()
sys.exit(f"{len(erros)} falha(s)" if erros else 0)
