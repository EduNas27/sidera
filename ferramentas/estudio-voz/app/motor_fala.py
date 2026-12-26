"""Processo da fala rápida: Kokoro fala em português; o OpenVoice troca o timbre pelo da voz escolhida."""
import json
import os
import re
import sys
import time

saida = os.fdopen(os.dup(1), "w", buffering=1)
os.dup2(2, 1)


def dizer(**d):
    saida.write(json.dumps(d, ensure_ascii=False) + "\n")


import librosa  # noqa: E402
import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
import torch  # noqa: E402
from kokoro import KModel, KPipeline  # noqa: E402
from openvoice.mel_processing import spectrogram_torch  # noqa: E402
from openvoice.models import SynthesizerTrn  # noqa: E402

import modelos  # noqa: E402

torch.set_num_threads(int(os.environ.get("FIOS", "6")))
torch.set_grad_enabled(False)

K = modelos.KOKORO
kokoro = KModel(repo_id="hexgrad/Kokoro-82M", config=str(K / "config.json"), model=str(K / "kokoro-v1_0.pth")).eval()
falante = KPipeline(lang_code="p", repo_id="hexgrad/Kokoro-82M", model=kokoro)
# Kokoro Voz 3: 60% pf_dora + 40% af_bella, velocidade 0,92
voz3 = 0.6 * torch.load(K / "voices/pf_dora.pt", weights_only=True) + \
       0.4 * torch.load(K / "voices/af_bella.pt", weights_only=True)
VELOCIDADE = 0.92

cfg = json.loads((modelos.OPENVOICE / "converter/config.json").read_text())
D = cfg["data"]
conversor = SynthesizerTrn(0, D["filter_length"] // 2 + 1, n_speakers=D["n_speakers"], **cfg["model"]).eval()
conversor.load_state_dict(torch.load(modelos.OPENVOICE / "converter/checkpoint.pth", map_location="cpu",
                                     weights_only=True)["model"], strict=False)


def espectro(onda: np.ndarray) -> torch.Tensor:
    return spectrogram_torch(torch.from_numpy(onda).float()[None], D["filter_length"], D["sampling_rate"],
                             D["hop_length"], D["win_length"], center=False)


def timbre(onda: np.ndarray) -> torch.Tensor:
    return conversor.ref_enc(espectro(onda).transpose(1, 2)).unsqueeze(-1)


def falar(texto: str) -> np.ndarray:
    partes = [r.audio.numpy() for r in falante(texto, voice=voz3, speed=VELOCIDADE) if r.audio is not None]
    return np.concatenate(partes) if partes else np.zeros(2400, dtype=np.float32)


def para_22k(onda: np.ndarray) -> np.ndarray:
    return librosa.resample(onda, orig_sr=24000, target_sr=D["sampling_rate"])


origem = timbre(para_22k(falar("Boa noite. Esta é a minha voz de sempre, falando com calma. Hoje o dia foi longo, "
                               "mas a noite está bonita e eu tenho tempo para conversar com você.")))
timbres: dict[tuple, torch.Tensor] = {}
dizer(tipo="pronto")

for linha in sys.stdin:
    p = json.loads(linha)
    try:
        t = time.time()
        alvo = None
        if p["voz"]:
            chave = (p["voz"], os.path.getmtime(p["voz"]))
            if chave not in timbres:
                timbres[chave] = timbre(librosa.load(p["voz"], sr=D["sampling_rate"])[0])
            alvo = timbres[chave]
        frases = [f for f in re.split(r"(?<=[.!?…])\s+|\n+", p["texto"]) if re.search(r"\w", f)]
        tudo, taxa = [], 24000
        for n, frase in enumerate(frases):
            onda = falar(frase)
            if alvo is not None:
                x, taxa = espectro(para_22k(onda)), D["sampling_rate"]
                onda = conversor.voice_conversion(x, torch.LongTensor([x.size(-1)]), sid_src=origem, sid_tgt=alvo,
                                                  tau=0.3)[0][0, 0].numpy()
            sf.write(f"{p['pasta']}/{n}.wav", onda, taxa)
            tudo.append(onda)
            dizer(tipo="parte", n=n, de=len(frases), segundos=round(time.time() - t, 2))
        inteiro = np.concatenate(tudo)
        sf.write(f"{p['pasta']}/tudo.wav", inteiro, taxa)
        dizer(tipo="feito", segundos=round(time.time() - t, 2), duracao=round(len(inteiro) / taxa, 1))
    except Exception as e:
        dizer(tipo="erro", motivo=f"{type(e).__name__}: {e}")
