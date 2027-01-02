#!/usr/bin/env python3
"""Prova a atualização do Sidera por pasta clonada: um GitHub de mentira, com versões de mentira, e uma pasta pessoal própria. Sem internet.

Uso: python3 pasta.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
T = Path(tempfile.mkdtemp(prefix="sidera-pasta."))
falhas = 0


def ok(nome, v, extra=""):
    global falhas
    falhas += not v
    print(("ok    " if v else "FALHA ") + nome + (f"  {extra}" if not v else ""), flush=True)


def git(pasta, *a):
    return subprocess.run(["git", "-C", str(pasta), "-c", "user.name=p", "-c", "user.email=p@p", *a], capture_output=True, text=True, check=True).stdout.strip()


casa, gh, eu = T / "casa", T / "gh", T / "casa/sidera"
casa.mkdir()
os.environ.update(HOME=str(casa), SIDERA_TESTE=str(T), GIT_CONFIG_GLOBAL="/dev/null", **{f"XDG_{k}_HOME": str(casa / v) for k, v in (("CONFIG", ".config"), ("CACHE", ".cache"), ("DATA", ".local/share"), ("STATE", ".local/state"))})
try:
    # o "GitHub": 1.0.0 sem esta tela, 9.0.0 e 9.1.0 com ela
    (gh / "bin").mkdir(parents=True)
    git(T, "init", "-q", "-b", "main", str(gh))
    for d in ("config", "estado", "documentos", "paginas", "ferramentas/pacotes/novidades"):
        (gh / d).mkdir(parents=True)
    (gh / "config/a.toml").write_text("padrao = 1\n")
    (gh / "estado/b.toml").write_text("padrao = 1\n")
    (gh / "documentos/atalhos-sidera.txt").write_text("x\n")
    (gh / "paginas/p").write_text("x")
    (gh / "sai.txt").write_text("sai")
    (gh / ".gitignore").write_text("__pycache__/\n")
    (gh / "instalar.sh").write_text('#!/bin/sh\necho "$1" > "$HOME/instalou"\n')
    (gh / "instalar.sh").chmod(0o755)

    def lancar(v):
        (gh / "versao.txt").write_text(v)
        git(gh, "add", "-A"), git(gh, "commit", "-qm", v), git(gh, "tag", f"sidera-v{v}")
    lancar("1.0.0")
    for p in (RAIZ / "bin").iterdir():
        if p.is_file():
            shutil.copy2(p, gh / "bin" / p.name)
    shutil.copytree(RAIZ / "bin/idiomas", gh / "bin/idiomas")
    (gh / "sistema/atualizacoes").mkdir(parents=True)
    (gh / "ferramentas/pacotes/novidades/sidera.md").write_text("# N\n\n## 9.0.0 (2027-01-01)\n- Antiga.\n")
    lancar("9.0.0")
    git(T, "clone", "-q", "--depth", "1", f"file://{gh}", str(eu))

    sys.path.insert(0, str(eu / "bin"))
    sys.dont_write_bytecode = True
    import sidera_atualizacoes as sa
    import sidera_comum as sc
    import sidera_pasta as sp
    ok("usa a pasta clonada", sp.usa() and sp.PASTA == eu, sp.PASTA)
    tem = sa.tem_servico
    sa.tem_servico = lambda: False                              # como num PC sem o pacote
    ok("sem o serviço: Sidera e apps", sa.linhas() == ["sidera", "apps"])
    sa._apps = lambda: []
    ok("nada buscado ainda", sa.guardado() is None)
    sa.versoes_sidera()
    d = sa.guardado()
    ok("só olhar as versões não vira Tudo em dia", sa.frase(d).startswith("Ainda não procurei") and sa.conta(d, "apps") == "" and sa.apps_velhos(), sa.frase(d))
    sa._apps = lambda: None
    ok("Flathub sem resposta não vira Em dia", sa._ver_apps(True)["quando"] == 0 and not sa.APPS.exists())
    sa._apps = lambda: []
    d = sa.procurar()
    ok("clone raso busca e fica em dia", not d.get("erro") and not sa.total(d) and d["pasta"]["versao"] == "9.0.0" and not d["pasta"]["motivo"], d)

    # a pessoa usa: commits e mudanças só nas configurações
    (eu / "config/a.toml").write_text("minha = 2\n")
    git(eu, "commit", "-qam", "config")
    (eu / "estado/b.toml").write_text("minha = 3\n")
    (gh / "config/a.toml").write_text("padrao = 9\n")
    (gh / "config/novo.toml").write_text("novo\n")
    (gh / "sai.txt").unlink()
    (gh / "bin/novo.py").write_text("")
    (gh / "ferramentas/pacotes/novidades/sidera.md").write_text("# N\n\n## 9.1.0 (2027-02-01)\n- Nova.\n- Outra.\n\n## 9.0.0 (2027-01-01)\n- Antiga.\n")
    lancar("9.1.0")
    d = sa.procurar()
    ok("versão nova aparece na linha Sidera", sa.total(d) == 1 and sa.conta(d, "sidera") == "1 nova" and sa.da_pasta(d, ["sidera"]) == "9.1.0" and not sa.do_servico(d, ["sidera"]), d)
    i = d["novas"]["sidera"][0]
    ok("com as novidades só dela", sa.notas(i) == "9.1.0\n• Nova.\n• Outra." and sa.versoes(i) == "9.0.0 → 9.1.0", sa.notas(i))
    ok("e o pop-up avisa", sa.pode_mostrar(d) and sa.frases_aviso(d) == [("sidera", "Sidera: 1 novidade")])

    (eu / "bin/novo.py").write_text("da pessoa")
    r = sa.atualizar_pasta(d, ["sidera"])
    ok("arquivo da pessoa no caminho: recusa e não apaga", not r[0] and (eu / "bin/novo.py").read_text() == "da pessoa" and (eu / "versao.txt").read_text() == "9.0.0", r)
    (eu / "bin/novo.py").unlink()
    r = sa.atualizar_pasta(d, ["sidera"])
    ok("atualiza", r[0] and (eu / "versao.txt").read_text() == "9.1.0" and (eu / "bin/novo.py").exists() and not (eu / "sai.txt").exists(), r)
    ok("as escolhas ficam, as não gravadas também", (eu / "config/a.toml").read_text() == "minha = 2\n" and (eu / "estado/b.toml").read_text() == "minha = 3\n")
    ok("padrão que não existia chega", (eu / "config/novo.toml").read_text() == "novo\n")
    ok("refaz os programas", (casa / "instalou").read_text().strip() == "--ferramentas")
    ok("só a configuração da pessoa fica sem commit", git(eu, "status", "--porcelain") == "M estado/b.toml", git(eu, "status", "--porcelain"))
    d = sa.guardado()
    ok("e está em dia", not sa.total(d) and d["pasta"]["versao"] == "9.1.0")

    v = sa.versoes_sidera()
    ok("lista as versões", [(x["versao"], x["ultima"], x["sem_volta"]) for x in v["versoes"]] == [("9.1.0", True, False), ("9.0.0", False, False), ("1.0.0", False, True)], v)
    r = sa.trocar_versao(v["versoes"][1])
    d = sa.procurar()
    ok("volta para a 9.0.0", r[0] and (eu / "versao.txt").read_text() == "9.0.0" and (eu / "sai.txt").exists() and d["pasta"]["versao"] == "9.0.0", r)
    ok("e a linha Sidera fica desligada", sa.conf()["SIDERA"] == "desligada" and not sa.total(d))
    r = sa.trocar_versao(v["versoes"][0])
    ok("voltar à última religa a linha", r[0] and (eu / "versao.txt").read_text() == "9.1.0" and sa.conf()["SIDERA"] == "avisar", r)
    ok("config intacta depois de ir e voltar", (eu / "config/a.toml").read_text() == "minha = 2\n" and (eu / "estado/b.toml").read_text() == "minha = 3\n")

    comando = sp.comando_volta()
    ok("avisa que da 1.0.0 só se volta pelo terminal", "reset --keep" in sa.aviso_troca(v["versoes"][2]))
    r = sa.trocar_versao(v["versoes"][2])
    ok("vai para a 1.0.0", r[0] and not (eu / "bin/sidera_pasta.py").exists(), r)
    p = subprocess.run(comando, shell=True, capture_output=True, text=True)
    ok("e o comando mostrado volta", p.returncode == 0 and (eu / "versao.txt").read_text() == "9.1.0" and (eu / "estado/b.toml").read_text() == "minha = 3\n", p.stderr)

    (gh / "mais.txt").write_text("x")
    git(gh, "add", "-A"), git(gh, "commit", "-qm", "depois da 9.1.0")
    git(eu, "stash", "-q"), git(eu, "pull", "-q", "--no-rebase", "origin", "main"), git(eu, "stash", "pop", "-q")
    d = sa.procurar()
    ok("um git pull à mão continua funcionando", not d["pasta"]["motivo"] and d["pasta"]["versao"] == "9.1.0", d["pasta"])
    lancar("9.2.0")
    sa.aplicar(SIDERA="automatica")
    sp.CACHE.write_text('{"quando": 0}')
    sc.nmsg = lambda *a: (False, "")
    sa.avisar()
    ok("em Automática, entra sozinha", (eu / "versao.txt").read_text() == "9.2.0")

    (eu / "versao.txt").write_text("mexi")
    lancar("9.3.0")
    d = sa.procurar()
    ok("código mudado pela pessoa: não toca", d["pasta"]["motivo"] == "sua" and not sa.total(d) and not sp.trocar("9.3.0")[0] and (eu / "versao.txt").read_text() == "mexi")
    git(eu, "commit", "-qam", "meu código")
    ok("nem quando ela já fez o commit", sa.procurar()["pasta"]["motivo"] == "sua")
    shutil.move(gh, T / "fora")
    ok("sem conseguir buscar, diz o erro e mantém o resto", bool(sa.procurar().get("erro")))
    (eu / ".git").rename(T / "git")
    ok("pasta sem git explica", "git clone" in sa.versoes_sidera()["motivo"] and not sp.trocar("9.3.0")[0])
finally:
    shutil.rmtree(T, ignore_errors=True)
print(f"{falhas} falhas")
sys.exit(bool(falhas))
