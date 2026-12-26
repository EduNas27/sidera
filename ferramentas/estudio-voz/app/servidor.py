"""Estúdio de Voz da Vésper: página e fila. Os modelos rodam em processos próprios (motor_*.py)."""
import asyncio
import json
import os
import random
import re
import shutil
import signal
import tempfile
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

AUDIOS = Path(os.environ.get("AUDIOS", "/audios"))
FICHAS = AUDIOS / ".fichas"
FALAS = Path(tempfile.gettempdir()) / "falas"
OCIOSO = int(os.environ.get("OCIOSO", "300"))
QUALIDADES = {"rapida": 5, "normal": 10, "alta": 20}
RAM_VOX, RAM_FALA = 11.5, 2.5  # GB que precisam estar livres para carregar cada motor
NOME = re.compile(r"^[^/\\\0.][^/\\\0]{0,120}\.wav$")


def ram_livre() -> float:
    for linha in Path("/proc/meminfo").read_text().splitlines():
        if linha.startswith("MemAvailable"):
            return int(linha.split()[1]) / 1048576
    return 0.0


class Motor:
    """Um processo com um modelo carregado. Morre no Cancelar e depois de 5 minutos parado."""

    def __init__(self, arquivo: str):
        self.arquivo, self.proc, self.pronto = arquivo, None, False
        self.usado = 0.0
        self.passo = 0
        self.registro: list[str] = []

    @property
    def vivo(self) -> bool:
        return self.proc is not None and self.proc.returncode is None

    async def ligar(self) -> None:
        if self.vivo and self.pronto:
            return
        await self.desligar()
        self.registro.clear()
        self.proc = await asyncio.create_subprocess_exec(
            "python", self.arquivo, cwd=Path(__file__).parent, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, start_new_session=True, limit=2**20)
        self.leitor = asyncio.create_task(self._ler_registro(self.proc))
        await self.resposta()
        self.pronto = True

    async def _ler_registro(self, proc) -> None:
        resto = ""
        while bloco := await proc.stderr.read(4096):
            *linhas, resto = re.split(r"[\r\n]", resto + bloco.decode(errors="replace"))
            for linha in linhas:
                if m := re.search(r"\| (\d+)/\d+ \[", linha):
                    self.passo = int(m[1])
                elif linha.strip():
                    self.registro = (self.registro + [linha])[-30:]

    async def resposta(self) -> dict:
        linha = await self.proc.stdout.readline()
        if not linha:
            await self.proc.wait()
            await self.leitor
            motivo = "faltou memória" if self.proc.returncode == -signal.SIGKILL else \
                (self.registro[-1] if self.registro else f"código {self.proc.returncode}")
            self.pronto = False
            raise RuntimeError(f"O motor parou: {motivo}")
        self.usado = time.time()
        return json.loads(linha)

    async def pedir(self, pedido: dict) -> None:
        self.passo = 0
        self.usado = time.time()
        self.proc.stdin.write((json.dumps(pedido, ensure_ascii=False) + "\n").encode())
        await self.proc.stdin.drain()

    async def desligar(self) -> None:
        self.pronto = False
        if self.vivo:
            os.killpg(self.proc.pid, signal.SIGKILL)
            await self.proc.wait()


vox, voz_rapida = Motor("motor_vox.py"), Motor("motor_fala.py")
trava = asyncio.Lock()  # uma geração por vez
fila: list[dict] = []
falas: dict[str, dict] = {}
chegou = asyncio.Event()
ESPERANDO, FIM = ("fila", "carregando", "gerando"), ("pronta", "cancelada", "erro")


# --- fichas (descrição, texto e semente de cada voz)
def ficha_de(nome: str) -> Path:
    return FICHAS / (nome[:-4] + ".json")


def ler_ficha(nome: str) -> dict:
    try:
        return json.loads(ficha_de(nome).read_text())
    except (OSError, ValueError):
        return {}


def gravar_ficha(nome: str, ficha: dict) -> None:
    FICHAS.mkdir(exist_ok=True)
    tmp = ficha_de(nome).with_suffix(".tmp")
    tmp.write_text(json.dumps(ficha, ensure_ascii=False, indent=1))
    tmp.replace(ficha_de(nome))


def audio(nome: str) -> Path:
    if not NOME.match(nome) or not (AUDIOS / nome).is_file():
        raise HTTPException(404, "Essa voz não existe mais.")
    return AUDIOS / nome


def gerando() -> bool:
    return any(i["estado"] in ESPERANDO for i in fila)


def reservado(nome: str) -> bool:
    return nome == "vesper.wav" or nome.startswith("vesper-anterior-")


# --- fila das vozes
def estimar(fala: str) -> int:
    """Passos esperados: uns 0,37 por letra (medido: 205 letras, 75 passos). Serve só para a barra."""
    return max(12, int(len(fala) * 0.37))


async def trabalhar() -> None:
    while True:
        item = next((i for i in fila if i["estado"] == "fila"), None)
        if item is None:
            chegou.clear()
            await chegou.wait()
            continue
        async with trava:
            if item["estado"] != "fila":
                continue
            try:
                item.update(estado="carregando", inicio=time.time())
                if not vox.pronto:
                    if ram_livre() < RAM_VOX:
                        await voz_rapida.desligar()
                        await asyncio.sleep(1)
                    if ram_livre() < RAM_VOX - 1.5:
                        raise RuntimeError(f"Pouca memória: {ram_livre():.0f} GB livres e preciso de uns "
                                           f"{RAM_VOX - 1.5:.0f}. Feche alguns programas e tente de novo.")
                    await vox.ligar()
                item.update(estado="gerando", gerando=time.time())
                await vox.pedir({**{k: item[k] for k in ("descricao", "fala", "semente", "passos")},
                                 "saida": str(AUDIOS / item["arquivo"])})
                r = await vox.resposta()
                if r["tipo"] == "erro":
                    raise RuntimeError(r["motivo"])
                gravar_ficha(item["arquivo"], {
                    "nome": item["nome"], "favorito": False, "criada": int(time.time()), "duracao": r["duracao"],
                    "levou": r["segundos"], **{k: item[k] for k in ("descricao", "fala", "semente", "qualidade")}})
                item.update(estado="pronta", fim=time.time())
            except Exception as e:
                if item["estado"] != "cancelada":
                    item.update(estado="erro", motivo=str(e), fim=time.time())
            finally:
                if item["estado"] != "pronta":
                    (AUDIOS / (item["arquivo"] + ".parte")).unlink(missing_ok=True)


async def descansar() -> None:
    while True:
        await asyncio.sleep(min(15, OCIOSO / 3))
        if not trava.locked():
            for m in (vox, voz_rapida):
                if m.vivo and time.time() - m.usado > OCIOSO:
                    await m.desligar()


@asynccontextmanager
async def vida(_):
    AUDIOS.mkdir(exist_ok=True)
    for sobra in AUDIOS.glob("*.parte"):
        sobra.unlink()
    FALAS.mkdir(exist_ok=True)
    tarefas = [asyncio.create_task(trabalhar()), asyncio.create_task(descansar())]
    yield
    for t in tarefas:
        t.cancel()
    await vox.desligar()
    await voz_rapida.desligar()


app = FastAPI(lifespan=vida, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def so_daqui(req: Request, seguir):
    """Só este computador, e só esta página: um site aberto no navegador não consegue mandar comandos."""
    if req.headers.get("host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
        return JSONResponse({"detail": "endereço recusado"}, 403)
    if req.method != "GET" and req.headers.get("x-estudio") != "vesper":
        return JSONResponse({"detail": "pedido recusado"}, 403)
    r = await seguir(req)
    r.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self' blob:"
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    if not req.url.path.startswith("/api/audio"):
        r.headers["Cache-Control"] = "no-store"
    return r


class Pedido(BaseModel):
    descricao: str = Field("", max_length=1000)
    fala: str = Field(min_length=2, max_length=600)
    quantidade: int = Field(1, ge=1, le=5)
    qualidade: str = Field("normal", pattern="^(rapida|normal|alta)$")
    semente: int | None = Field(None, ge=1, le=999_999_999)


@app.post("/api/vozes")
async def criar(p: Pedido):
    # os parênteses separam a descrição da fala no modelo: dentro dela não podem aparecer
    descricao = " ".join(re.sub(r"[()（）]", " ", p.descricao).split())
    fala = " ".join(p.fala.split())
    for n in range(p.quantidade):
        semente = p.semente + n if p.semente else random.randrange(1, 1_000_000)
        ident = uuid.uuid4().hex[:8]
        fila.append({"id": ident, "estado": "fila", "criado": time.time(), "descricao": descricao, "fala": fala,
                     "semente": semente, "qualidade": p.qualidade, "passos": QUALIDADES[p.qualidade],
                     "nome": f"Voz {semente}", "arquivo": f"voz_{time.strftime('%Y%m%d-%H%M%S')}_{semente}_{ident[:3]}.wav"})
    chegou.set()
    return {"ok": True}


@app.get("/api/estado")
async def estado():
    agora, itens = time.time(), []
    for i in fila[-30:]:
        d = {k: i.get(k) for k in ("id", "estado", "nome", "semente", "qualidade", "motivo", "arquivo")}
        ini = i.get("inicio")
        d["decorrido"] = round((i.get("fim") or agora) - ini) if ini else 0
        d["progresso"] = 100 if i["estado"] == "pronta" else 0
        if i["estado"] == "gerando":
            passou, total = agora - i["gerando"], estimar(i["fala"])
            d["progresso"] = min(97, round(100 * vox.passo / total))
            if vox.passo >= 4 and vox.passo < total:
                d["falta"] = round(passou / vox.passo * (total - vox.passo))
        itens.append(d)
    return {"fila": itens, "ram": round(ram_livre(), 1), "vox": vox.pronto, "fala": voz_rapida.pronto}


@app.post("/api/vozes/{ident}/cancelar")
async def cancelar(ident: str):
    item = next((i for i in fila if i["id"] == ident), None)
    if not item or item["estado"] not in ESPERANDO:
        raise HTTPException(404, "Essa geração já terminou.")
    rodando = item["estado"] != "fila"
    item.update(estado="cancelada", fim=time.time())
    if rodando:
        await vox.desligar()
    return {"ok": True}


@app.post("/api/fila/limpar")
async def limpar():
    fila[:] = [i for i in fila if i["estado"] in ESPERANDO]
    return {"ok": True}


# --- minhas vozes
@app.get("/api/vozes")
async def listar():
    vozes = []
    for f in AUDIOS.glob("*.wav"):
        if not reservado(f.name) and not f.name.startswith("."):
            ficha = ler_ficha(f.name)
            vozes.append({"arquivo": f.name, "nome": f.stem, "favorito": False, "criada": int(f.stat().st_mtime),
                          **ficha, "tamanho": f.stat().st_size})
    vozes.sort(key=lambda v: (not v["favorito"], -v["criada"]))
    escolhida = {}
    if (AUDIOS / "vesper.wav").is_file():
        escolhida = {"nome": "Voz da Vésper", **ler_ficha("vesper.wav")}
    return {"vozes": vozes, "vesper": escolhida}


class Mudanca(BaseModel):
    nome: str | None = Field(None, min_length=1, max_length=80)
    favorito: bool | None = None


@app.patch("/api/vozes/{nome}")
async def mudar(nome: str, m: Mudanca):
    audio(nome)
    base = {"nome": nome[:-4], "favorito": False, "criada": int(audio(nome).stat().st_mtime)}
    gravar_ficha(nome, {**base, **ler_ficha(nome), **m.model_dump(exclude_none=True)})
    return {"ok": True}


@app.delete("/api/vozes/{nome}")
async def excluir(nome: str):
    if reservado(nome):
        raise HTTPException(400, "A voz da Vésper não se apaga por aqui.")
    audio(nome).unlink()
    ficha_de(nome).unlink(missing_ok=True)
    return {"ok": True}


@app.post("/api/vozes/{nome}/vesper")
async def usar(nome: str):
    origem, destino = audio(nome), AUDIOS / "vesper.wav"
    if reservado(nome):
        raise HTTPException(400, "Escolha uma das suas vozes.")
    tmp = AUDIOS / ".vesper.parte"
    shutil.copyfile(origem, tmp)
    if destino.exists():
        antiga = f"vesper-anterior-{time.strftime('%Y%m%d-%H%M%S')}.wav"
        destino.rename(AUDIOS / antiga)
        if ficha_de("vesper.wav").exists():
            ficha_de("vesper.wav").rename(ficha_de(antiga))
    tmp.rename(destino)
    gravar_ficha("vesper.wav", {"nome": nome[:-4], **ler_ficha(nome), "origem": nome})
    return {"ok": True}


@app.get("/api/audio/{nome}")
async def tocar(nome: str, baixar: bool = False):
    f = audio(nome)
    titulo = re.sub(r'[/\\\0"]', "-", ler_ficha(nome).get("nome") or f.stem) + ".wav"
    return FileResponse(f, media_type="audio/wav", filename=titulo if baixar else None)


# --- testar fala
class Fala(BaseModel):
    voz: str = ""  # vazio = Kokoro Voz 3
    texto: str = Field(min_length=1, max_length=2000)


async def ligar_fala() -> None:
    if not voz_rapida.pronto:
        if ram_livre() < RAM_FALA + 2:  # sem folga para os dois modelos: sai o grande
            await vox.desligar()
            await asyncio.sleep(1)
        await voz_rapida.ligar()


@app.post("/api/aquecer")
async def aquecer():
    """A aba Testar fala chama ao abrir, para a primeira fala não esperar o modelo carregar."""
    if not gerando() and not trava.locked():
        async with trava:
            await ligar_fala()
    return {"ok": voz_rapida.pronto}


async def rodar_fala(ident: str, voz: str, texto: str) -> None:
    f = falas[ident]
    async with trava:
        try:
            await ligar_fala()
            f["carregou"] = round(time.time() - f["inicio"], 2)
            await voz_rapida.pedir({"voz": voz, "texto": texto, "pasta": str(FALAS / ident)})
            while (r := await voz_rapida.resposta())["tipo"] == "parte":
                f["partes"], f["total"] = r["n"] + 1, r["de"]
                f.setdefault("primeira", r["segundos"])
            if r["tipo"] == "erro":
                raise RuntimeError(r["motivo"])
            f.update(estado="pronta", segundos=r["segundos"], duracao=r["duracao"])
        except Exception as e:
            f.update(estado="erro", motivo=str(e))


@app.post("/api/falar")
async def falar(p: Fala):
    if gerando():
        raise HTTPException(409, "Há uma geração em andamento. Espere terminar ou cancele na aba Criar voz.")
    voz = str(audio(p.voz)) if p.voz else ""
    if not re.search(r"\w", p.texto):
        raise HTTPException(422, "Escreva alguma coisa para ela falar.")
    for velha in list(falas)[:-6]:
        shutil.rmtree(FALAS / velha, ignore_errors=True)
        falas.pop(velha)
    ident = uuid.uuid4().hex
    (FALAS / ident).mkdir(parents=True)
    falas[ident] = {"estado": "falando", "inicio": time.time(), "partes": 0, "total": 0}
    falas[ident]["tarefa"] = asyncio.create_task(rodar_fala(ident, voz, p.texto))
    return {"id": ident}


@app.get("/api/falar/{ident}")
async def ver_fala(ident: str):
    if ident not in falas:
        raise HTTPException(404, "Fala não encontrada.")
    return {k: v for k, v in falas[ident].items() if k != "tarefa"}


@app.get("/api/falar/{ident}/{parte}.wav")
async def parte_fala(ident: str, parte: str):
    f = FALAS / ident / f"{parte}.wav"
    if ident not in falas or not re.fullmatch(r"\d+|tudo", parte) or not f.is_file():
        raise HTTPException(404, "Áudio não encontrado.")
    return FileResponse(f, media_type="audio/wav")


app.mount("/", StaticFiles(directory=Path(__file__).parent / "pagina", html=True))
