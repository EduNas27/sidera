"""Baixa os modelos para o volume (só na primeira vez). Nenhum deles pede conta."""
import json
import sys
from pathlib import Path

RAIZ = Path("/modelos")
VOX, KOKORO, OPENVOICE = RAIZ / "VoxCPM2", RAIZ / "kokoro", RAIZ / "openvoice"
PRONTO = RAIZ / "pronto-v1"
VERSAO_VOX = "7936080b41163874f38610f46f438e2c0757f9fd"


def baixar() -> None:
    from huggingface_hub import snapshot_download
    print("Baixando o VoxCPM2 (4,96 GB)…", flush=True)
    origem = Path(snapshot_download("openbmb/VoxCPM2", revision=VERSAO_VOX))
    VOX.mkdir(exist_ok=True)
    for f in origem.iterdir():
        if f.name != "config.json" and not (VOX / f.name).exists():
            (VOX / f.name).symlink_to(f.resolve())
    # Processador comum é lento em bfloat16: float32 usa mais memória e roda melhor.
    cfg = json.loads((origem / "config.json").read_text())
    cfg["dtype"] = "float32"
    (VOX / "config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2))
    print("Baixando o Kokoro e o OpenVoice (460 MB)…", flush=True)
    snapshot_download("hexgrad/Kokoro-82M", local_dir=KOKORO,
                      allow_patterns=["config.json", "kokoro-v1_0.pth", "voices/pf_dora.pt", "voices/af_bella.pt"])
    snapshot_download("myshell-ai/OpenVoiceV2", local_dir=OPENVOICE, allow_patterns=["converter/*"])
    PRONTO.touch()


if __name__ == "__main__":
    if not PRONTO.exists():
        baixar()
    print("Modelos prontos.", flush=True)
    sys.exit(0)
