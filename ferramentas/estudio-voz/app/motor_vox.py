"""Processo do VoxCPM2: lê pedidos (uma linha JSON) e responde em linhas JSON. Cancelar = encerrar este processo."""
import json
import os
import sys
import time

saida = os.fdopen(os.dup(1), "w", buffering=1)
os.dup2(2, 1)  # o que as bibliotecas imprimirem vai para o registro, não para o protocolo


def dizer(**d):
    saida.write(json.dumps(d, ensure_ascii=False) + "\n")


import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
import torch  # noqa: E402
from voxcpm import VoxCPM  # noqa: E402

import modelos  # noqa: E402

torch.set_num_threads(int(os.environ.get("FIOS", "6")))
modelo = VoxCPM.from_pretrained(str(modelos.VOX), load_denoiser=False, optimize=False, device="cpu")
taxa = modelo.tts_model.sample_rate
dizer(tipo="pronto")

for linha in sys.stdin:
    p = json.loads(linha)
    try:
        torch.manual_seed(p["semente"])
        np.random.seed(p["semente"])
        t = time.time()
        texto = f"({p['descricao']}){p['fala']}" if p["descricao"] else p["fala"]
        audio = modelo.generate(text=texto, cfg_value=2.0, inference_timesteps=p["passos"])
        tmp = p["saida"] + ".parte"
        sf.write(tmp, audio, taxa, format="WAV")
        os.replace(tmp, p["saida"])
        dizer(tipo="feito", segundos=round(time.time() - t, 1), duracao=round(len(audio) / taxa, 1))
    except Exception as e:  # um pedido ruim não derruba o motor
        dizer(tipo="erro", motivo=f"{type(e).__name__}: {e}")
