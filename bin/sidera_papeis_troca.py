"""Troca automática dos Papéis da Vésper: por data, junto com a roupa dela ou por horário, nesta ordem de força.

Nada fica rodando: o systemd chama `sidera_papeis_troca.py agora` nas horas marcadas e quando a Vésper muda de opção. Cada regra tem uma
chave; só há troca quando a chave muda. Por isso, um papel escolhido à mão fica até a próxima mudança.
"""
import copy
import datetime as dt
import json
import re
import shlex
import sys
import time
from pathlib import Path

import sidera_comum as sc
import sidera_papeis as sp
import sidera_papeis_livre as spl
import sidera_papeis_vivo as spv

NOMES = {"data": "Por data", "roupa": "Junto com a roupa da Vésper", "horario": "Por horário"}
FABRICA = {"data": {"ligada": False, "regras": [{"de": "20/12", "ate": "26/12", "qual": "natal"}]},
           "roupa": {"ligada": False, "qual": "luar"},
           "horario": {"ligada": False, "regras": [{"hora": "06:00", "qual": "luar"}, {"hora": "18:00", "qual": "moldura"}]},
           "ultimo": "", "antes": {}}
UNIDADE = "sidera-papel-troca"
VESPER_OPCOES = sc.CFG / "sidera-vesper" / "opcoes.json"


def conf(d: dict | None = None) -> dict:
    t = (d or sp._conf())["troca"]
    return copy.deepcopy(FABRICA) | {k: v for k, v in t.items() if k in FABRICA}


def ligada(c: dict | None = None) -> bool:
    c = c or conf()
    return any(c[k]["ligada"] for k in NOMES)


def papeis() -> list[tuple[str, str]]:
    """(id, nome) do que uma regra pode usar: os modelos e os guardados em Meus."""
    return sp.modelos() + spl.meus()


# ================================================================ regras
def data(texto: str) -> str:
    """"5/1" → "05/01". ValueError se o dia não existe."""
    m = re.fullmatch(r"\s*(\d{1,2})\s*/\s*(\d{1,2})\s*", texto)
    if not m:
        raise ValueError("escreva a data como 24/12")
    try:
        return f"{dt.date(2024, int(m[2]), int(m[1])):%d/%m}"          # 2024 tem 29/02
    except ValueError:
        raise ValueError(f"o dia {texto.strip()} não existe") from None


def hora(texto: str) -> str:
    """"6", "6h30" ou "06:30" → "06:30"."""
    m = re.fullmatch(r"\s*(\d{1,2})\s*(?:[:h]\s*(\d{2})?)?\s*", texto)
    if not m or int(m[1]) > 23 or int(m[2] or 0) > 59:
        raise ValueError("escreva a hora como 18:30")
    return f"{int(m[1]):02}:{int(m[2] or 0):02}"


def _dia(t: str) -> tuple[int, int]:
    return int(t[3:]), int(t[:2])


def comando_vesper() -> list[str] | None:
    """O comando da companheira, tirado do serviço dela. None = não instalada."""
    for pasta in (spv.UNIDADES, Path("/etc/systemd/user"), Path("/usr/lib/systemd/user")):
        try:
            m = re.search(r"^ExecStart=(.+?)\s+servico\s*$", (pasta / "sidera-vesper.service").read_text(), re.M)
        except OSError:
            continue
        if m and Path((c := shlex.split(m[1]))[0]).is_file():
            return c
    return None


def roupa_agora() -> dict | None:
    """{"roupa", "cabelo"} da Vésper neste momento, se os papéis têm essa roupa."""
    c = comando_vesper()
    ok, out = sc.run(*c, "roupa") if c else (False, "")
    try:
        r = json.loads(out.strip().splitlines()[-1]) if ok and out.strip() else {}
    except ValueError:
        return None
    if not isinstance(r, dict) or r.get("roupa") not in sp.catalogo()["roupas"]:
        return None
    return {"roupa": r["roupa"], "cabelo": r.get("cabelo") if r.get("cabelo") in dict(sp.CABELOS) else "longo"}


def decidir(c: dict, agora: dt.datetime) -> tuple[str, str, dict | None]:
    """(chave, papel, roupa) da regra que vale agora. Chave vazia = nenhuma."""
    existe = dict(papeis())
    if c["data"]["ligada"]:
        hoje = (agora.month, agora.day)
        for r in c["data"]["regras"]:
            de, ate = _dia(r["de"]), _dia(r["ate"])
            if r["qual"] in existe and (de <= hoje <= ate if de <= ate else hoje >= de or hoje <= ate):      # 28/12 a 02/01 vira o ano
                return f"data {r['de']}-{r['ate']} {r['qual']}", r["qual"], None
    if c["roupa"]["ligada"] and c["roupa"]["qual"] in existe and (v := roupa_agora()):
        return f"roupa {v['roupa']} {v['cabelo']} {c['roupa']['qual']}", c["roupa"]["qual"], v
    regras = sorted((r for r in c["horario"]["regras"] if r["qual"] in existe), key=lambda r: r["hora"])
    if c["horario"]["ligada"] and regras:
        r = next((r for r in reversed(regras) if r["hora"] <= f"{agora:%H:%M}"), regras[-1])                 # antes da primeira, vale a última de ontem
        return f"horario {r['hora']} {r['qual']}", r["qual"], None
    return "", "", None


def _vestida(qual: str, v: dict | None) -> dict:
    """O papel da regra; com `v`, a primeira Vésper dele veste a roupa dela."""
    p = sp.projeto(qual)
    p["id"] = qual
    ela = sp._camada(p["camadas"], "vesper")
    if v and ela:
        if ela["roupa"] != v["roupa"]:
            ela.pop("acessorios", None)
        ela |= v
    return p


def aplicar(agora: dt.datetime | None = None) -> sc.Resultado:
    """Troca o papel se a regra que vale mudou desde a última vez."""
    c = conf()
    chave, qual, v = decidir(c, agora or dt.datetime.now()) if ligada(c) else ("", "", None)
    if chave == c["ultimo"]:
        return True, "Nada mudou."
    antes = c["antes"]
    if chave:
        atuais = sp._papeis_agora([n for n, *_ in sp.telas()])
        try:
            ok, out = sp.usar(_vestida(qual, v), sozinho=True)
        except (OSError, ValueError, KeyError) as e:
            ok, out = False, str(e)
        if not ok:
            return False, out
        if not c["ultimo"]:
            antes = atuais                              # o que a pessoa tinha, para devolver quando nenhuma regra valer
        msg = f"Papel de parede trocado: {out}."
    else:
        msg = "Nenhuma regra vale agora."
        em_uso, posto = sp._papeis_agora([n for n, *_ in sp.telas()]), sp._conf()["troca"].get("posto") or {}
        intacto = all(em_uso.get(n, a) == a for n, a in posto.items())            # a pessoa não trocou à mão
        if ligada(c) and antes and intacto and all(Path(p).is_file() for p in antes.values()):
            ok, out = sp._repor(antes)
            if not ok:
                return False, out
            msg = "Nenhuma regra vale agora: voltou o papel de antes."
        antes = {}
    with sp._trava():
        d = sp._conf()
        d["troca"] |= {"ultimo": chave, "antes": antes, "posto": sp._papeis_agora([n for n, *_ in sp.telas()]) if chave else {}}
        sp._gravar(d)
    return True, msg


# ================================================================ mudar as regras
def _unidades(c: dict) -> sc.Resultado:
    """O temporizador e o vigia da roupa, só com o que está ligado."""
    if not ligada(c):
        for n in (f"{UNIDADE}.timer", f"{UNIDADE}.path", f"{UNIDADE}.service"):
            spv.unidade(n, None)
        return True, ""
    horas = {"00:00"} if c["data"]["ligada"] else set()
    horas |= {r["hora"] for r in c["horario"]["regras"]} if c["horario"]["ligada"] else set()
    quando = "".join(f"OnCalendar=*-*-* {h}:02\n" for h in sorted(horas)) + ("OnCalendar=*-*-* *:00:02\n" if c["roupa"]["ligada"] else "")
    sessao = "PartOf=graphical-session.target\nAfter=graphical-session.target\n"
    fim = "\n[Install]\nWantedBy=graphical-session.target\n"
    ok, out = spv.unidade(f"{UNIDADE}.service", f"[Unit]\nDescription=Sidera: troca automática do papel da Vésper\n{sessao}\n[Service]\nType=oneshot\n"
                          f"ExecStart={spv.programa('sidera_papeis_troca.py', 'agora')}\nNice=10\n{fim}", ligar=False)
    if ok and not spv._TESTE:
        ok, out = sc.run("systemctl", "--user", "enable", f"{UNIDADE}.service")                              # roda também ao entrar na sessão
    if ok:
        novo = f"[Unit]\nDescription=Sidera: horas da troca automática do papel\n{sessao}\n[Timer]\n{quando}AccuracySec=5s\n{fim}"
        arq = spv.UNIDADES / f"{UNIDADE}.timer"
        mudou = arq.exists() and arq.read_text() != novo
        ok, out = spv.unidade(arq.name, novo)
        if ok and mudou and not spv._TESTE:
            ok, out = sc.run("systemctl", "--user", "restart", arq.name)                                     # sem isso, valeriam as horas antigas
    if ok:
        ok, out = spv.unidade(f"{UNIDADE}.path", f"[Unit]\nDescription=Sidera: a Vésper mudou de roupa\n{sessao}\n[Path]\nPathChanged={VESPER_OPCOES}\n{fim}"
                              if c["roupa"]["ligada"] else None)
    return ok, out


def mudar(tipo: str, **novos) -> sc.Resultado:
    """ligada, qual ou regras de "data", "roupa" ou "horario". Guarda, ajusta o systemd e aplica na hora."""
    if tipo not in NOMES:
        return False, "regra desconhecida"
    try:
        if "regras" in novos:
            novos["regras"] = [({"de": data(r["de"]), "ate": data(r["ate"])} if tipo == "data" else {"hora": hora(r["hora"])}) | {"qual": r["qual"]} for r in novos["regras"]]
            if tipo == "horario" and len({r["hora"] for r in novos["regras"]}) < len(novos["regras"]):
                return False, "já existe uma regra nessa hora"
            novos["regras"].sort(key=lambda r: r.get("hora", ""))
    except ValueError as e:
        return False, str(e)
    if tipo == "roupa" and novos.get("ligada") and not comando_vesper():
        return False, "a companheira Vésper não está instalada"
    with sp._trava():
        d = sp._conf()
        c = conf(d)
        c[tipo] |= novos
        d["troca"] = d["troca"] | {k: c[k] for k in NOMES}
        sp._gravar(d)
    ok, out = _unidades(c)
    if not ok:
        return False, f"não consegui programar a troca: {out}"
    ok, msg = aplicar()
    if ok and ligada(c) and sc.cfg_get("wallpaper.automation.enabled") == "true":
        msg += " Atenção: “Trocar sozinho”, em Papel de parede, também está ligado e vai trocar por cima."
    if ok and not ligada(c):
        msg = "Troca automática desligada. O papel de agora fica." if "ligada" in novos else "Guardado. A troca automática está desligada."
    return ok, msg.replace("Nada mudou.", "Guardado.")


def nova(tipo: str, regras: list[dict]) -> dict:
    """Uma regra para começar: hoje, ou a primeira hora cheia livre depois do meio-dia."""
    if tipo == "data":
        hoje = f"{dt.date.today():%d/%m}"
        return {"de": hoje, "ate": hoje, "qual": sp.modelos()[0][0]}
    usadas = {r["hora"] for r in regras}
    return {"hora": next(h for i in range(24) if (h := f"{(12 + i) % 24:02}:00") not in usadas), "qual": sp.modelos()[0][0]}


def lista() -> list[tuple[str, int, str]]:
    """(tipo, posição, frase) de cada regra de data e de horário, para o menu do terminal."""
    c, nomes = conf(), dict(papeis())
    return ([("data", i, f"{r['de']} a {r['ate']}: {nomes.get(r['qual'], '(apagado)')}") for i, r in enumerate(c["data"]["regras"])]
            + [("horario", i, f"às {r['hora']}: {nomes.get(r['qual'], '(apagado)')}") for i, r in enumerate(c["horario"]["regras"])])


def adicionar(comeco: str, fim: str, qual: str) -> sc.Resultado:
    """"24/12" (com fim, ou um dia só) vira regra de data; "18:30", de horário."""
    tipo = "data" if "/" in comeco else "horario"
    r = {"de": comeco, "ate": fim.strip() or comeco, "qual": qual} if tipo == "data" else {"hora": comeco, "qual": qual}
    return mudar(tipo, regras=[*conf()[tipo]["regras"], r])


def tirar(tipo: str, i: int) -> sc.Resultado:
    return mudar(tipo, regras=[r for j, r in enumerate(conf()[tipo]["regras"]) if j != i])


def estado() -> str:
    c = conf()
    if not ligada(c):
        return "Desligada."
    tipo = c["ultimo"].partition(" ")[0]
    return f"Valendo agora: {NOMES[tipo].lower()}." if tipo in NOMES else "Ligada; nenhuma regra vale agora."


if __name__ == "__main__":
    if sys.argv[1:] != ["agora"]:
        sys.exit("uso: sidera_papeis_troca.py agora")
    for _ in range(20):                                 # ao entrar na sessão, o Noctalia pode ainda não ter subido
        if sc.nmsg("wallpaper-get")[0]:
            break
        time.sleep(1.5)
    certo, frase = aplicar()
    print(frase)
    sys.exit(not certo)
