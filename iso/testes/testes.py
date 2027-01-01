#!/usr/bin/env python3
"""Testes do programa sidera-iso, sem gerar ISO: python3 testes/testes.py"""
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unittest
import unittest.mock
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ferramentas"))
import montador as m  # noqa: E402
import nuvem as nv  # noqa: E402


def nomes(texto, tag="package"):
    return [e.get("name") for e in ET.fromstring(texto).iter(tag)]


class Testes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        p = Path(self.tmp.name)
        m.CONF, m.SAIDA, m.ISO, m.ANDAMENTO = p / "conf/e.json", p, p / "Sidera.iso", p / "andamento.json"
        self.e = m.escolhas()
        m.avisar = lambda *_: None

    def tearDown(self):
        self.tmp.cleanup()

    def test_tudo_ligado_e_a_receita_inteira(self):
        base = set(nomes((m.RAIZ / "receita/sidera.xml").read_text()))
        self.assertEqual(set(nomes(m.receita(self.e, []))), base | {n for p in m.pecas() for n in p["pacotes"]})

    def test_cada_peca_sai_e_nao_volta(self):
        for p in m.pecas():
            e = m.escolhas()
            m.ligar(e, p["id"], False)
            t = m.receita(e, [])
            for n in p["pacotes"]:
                self.assertNotIn(n, nomes(t), n)
                self.assertIn(n, nomes(t, "ignore"), n)

    def test_tudo_desligado(self):
        for p in m.pecas():
            m.ligar(self.e, p["id"], False)
        t = nomes(m.receita(self.e, []))
        self.assertIn("sidera", t)
        self.assertFalse(set(t) & {n for p in m.pecas() for n in p["pacotes"]})

    def test_dependencias(self):
        self.assertEqual(m.ligar(self.e, "firefox", False), ["pagina"])
        self.assertEqual(m.ligar(self.e, "pagina", True), ["firefox"])
        self.assertEqual(self.e["desligadas"], [])

    def test_a_mais(self):
        t = nomes(m.receita(self.e, ["gimp", "gimp"]))
        self.assertEqual(t.count("gimp"), 1)
        for x, tipo in (("gimp", "pacote"), ("org.gimp.GIMP", "flatpak"), ("/x/a.rpm", "rpm"), ("gtk+3.0", "pacote")):
            self.assertEqual(m.tipo_extra(x), tipo)
        for x in ("a b", "$(id)", "", '"/><x', "-rf", "a;b"):
            self.assertRaises(ValueError, m.tipo_extra, x)

    def test_base_nao_entra_como_a_mais(self):
        for x in ("kitty", "gdm", "firefox"):
            self.assertRaises(ValueError, m.conferir_extra, x)

    def test_escolhas_estragadas(self):
        m.CONF.parent.mkdir()
        for lixo in ("{", "[]", '{"desligadas": ["naoexiste", "btop"], "compactar": "x"}'):
            m.CONF.write_text(lixo)
            e = m.escolhas()
            self.assertEqual(e["compactar"], "menor")
        self.assertEqual(e["desligadas"], ["btop"])

    def test_geracoes(self):
        def nova(texto, pac):
            m.ISO.write_text(texto)
            m.ISO.with_suffix(".iso.sha256").write_text(hashlib.sha256(texto.encode()).hexdigest() + "  Sidera.iso\n")
            m.ISO.with_suffix(".pacotes.txt").write_text(pac)
            m.ISO.with_suffix(".fontes.txt").write_text(texto)
        nova("um", "a|(none)|1|1|x|\nb|(none)|1|1|x|\n")
        self.assertEqual(m.guardar_atual()["n"], 1)
        self.assertEqual(m.guardar_atual()["n"], 1)
        nova("dois", "a|(none)|2|1|x|\nc|(none)|1|1|x|\n")
        self.assertEqual(m.guardar_atual({"nota": "x"})["dados"]["nota"], "x")
        self.assertEqual(m.mudou(2), {"antes": 1, "entrou": ["c"], "saiu": ["b"], "atualizou": ["a 1-1 → 2-1"]})
        (m.SAIDA / "geracao-2.iso").unlink()               # apagada: o número não se repete
        nova("tres", "a|(none)|3|1|x|\n")
        self.assertEqual(m.guardar_atual()["n"], 3)
        self.assertEqual((m.SAIDA / "geracao-3.fontes.txt").read_text(), "tres")     # cada geração com o seu código-fonte

    def test_outro_pc(self):
        m.SAIDA.mkdir(parents=True, exist_ok=True)
        (m.SAIDA / "geracao-7.iso").write_bytes(b"iso")
        (m.SAIDA / "geracao-7.iso.sha256").write_text(hashlib.sha256(b"iso").hexdigest() + "  geracao-7.iso\n")
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(m.outro_pc(8, t)[0])
            self.assertFalse(m.outro_pc(7, t + "/nada")[0])
            ok, onde = m.outro_pc(7, t)
            self.assertTrue(ok)
            self.assertEqual(sorted(a.name for a in Path(onde).iterdir()), ["LEIA.md", "Sidera-g7.iso", "Sidera-g7.iso.sha256", "sidera-vm.sh"])
            subprocess.run(["sha256sum", "-c", "--quiet", "Sidera-g7.iso.sha256"], cwd=onde, check=True)

    def test_fases(self):
        o = m.Geracao.onde
        self.assertEqual(o("x system: [ 50/100] Installing kitty"), ("instalar", .5))
        self.assertEqual(o("x system: [1275/1277] Installing bolt"), ("configurar", None))
        self.assertIsNone(o("|- - EXEC: [cp ./config.sh /obra/image/config.sh]"))
        self.assertEqual(o("- EXEC: [mkfs.erofs --file"), ("compactar", None))

    def test_andamento_de_processo_morto(self):
        m.ANDAMENTO.write_text(json.dumps({"estado": "gerando", "pid": 1, "pct": 5}))
        self.assertEqual(m.andamento()["estado"], "interrompida")

    def test_config_usa_a_lista_de_flatpaks(self):
        t = (m.RAIZ / "receita/config-sidera.sh").read_text()
        self.assertRegex(t, r"flathub \$SIDERA_FLATPAKS")
        self.assertFalse(re.search(r"install .*Bazaar", t))

    # ---- editar
    def test_nome_da_edicao(self):
        for x in ("Andrômeda", "Pégaso 2", "Nuvem-de-Oort"):
            self.assertEqual(m.nome_edicao(f"  {x} "), x)
        for x in ("", "a/b", 'x"', "$(id)", "%{id}", "a\nb;c", "x" * 25, "日本", "-x", "a--b", "a_b"):
            self.assertRaises(ValueError, m.nome_edicao, x)
        self.assertEqual(m.nome_arquivo({"n": 3, "dados": {"receita": {"edicao": "Pégaso Azul"}}}), "Sidera-45-Pegaso-Azul-g3")
        self.assertEqual(m.nome_arquivo({"n": 3, "dados": {}}), "Sidera-45-Andromeda-g3")

    def test_opcoes_chegam_ao_bash(self):
        self.e |= {"edicao": "Pégaso Azul", "teclado": "intl", "comandos": "echo 'oi' \"$HOME\"\n# fim"}
        t = m.opcoes(self.e) + 'printf "%s|" "$SIDERA_EDICAO" "$SIDERA_CODENOME" "$SIDERA_XKB" "$SIDERA_XKB_VARIANTE" "$SIDERA_FLATPAKS"; echo "$SIDERA_COMANDOS" | base64 -d'
        r = subprocess.run(["bash", "-euc", t], capture_output=True, text=True).stdout
        self.assertEqual(r, f"Pégaso Azul|pegaso-azul|us|intl|{m.BAZAAR}|" + self.e["comandos"])

    def test_padrao_nao_muda_a_iso_de_sempre(self):
        t = m.opcoes(self.e)
        for x in ("KEYTABLE=br-abnt2", "XKB=br\n", "XKB_MODELO=abnt2", "DESKTOP=br,us", "DESKTOP_VARIANTE=,intl", "FUSO=America/Sao_Paulo", "CODINOME=Andromeda", "COMANDOS=''"):
            self.assertIn(f"SIDERA_{x}", t)
        m.sobrepor(self.e, m.SAIDA / "raiz")
        self.assertFalse((m.SAIDA / "raiz").exists())

    def test_teclado_nos_arquivos_de_verdade(self):
        """As linhas de config-sidera.sh sobre as cópias dos arquivos do Sidera."""
        cfg = (m.RAIZ / "receita/config-sidera.sh").read_text()
        for tec, (_, _, lay, _, mod, dlay, dvar) in m.TECLADOS.items():
            a, b, c = (m.SAIDA / x for x in ("umbriel", "greeter", "livesys"))
            a.write_text((m.SIDERA / "config/umbriel/sidera.toml").read_text().replace("@", ""))
            b.write_text((m.SIDERA / "sistema/greeter.toml").read_text())
            c.write_text(next(x for x in cfg.splitlines() if "xkb-layout=br" in x and "printf" in x) + "\n")
            linhas = [x for x in cfg.replace("\\\n", " ").splitlines() if re.match(r"\s*sed -i \"(/\^\\\[|s/xkb)", x)]
            self.assertEqual(len(linhas), 3)
            t = "\n".join(linhas).replace("/usr/share/sidera/config/umbriel/sidera.toml", str(a)).replace("/var/lib/noctalia-greeter/greeter.toml", str(b)).replace("/usr/libexec/livesys/sessions.d/livesys-sidera", str(c))
            subprocess.run(["bash", "-euc", m.opcoes(self.e | {"teclado": tec}) + t], check=True)
            k = tomllib.loads(a.read_text())["input"]["keyboard"]
            self.assertEqual((k["layout"], k["variant"], k["model"]), (dlay, dvar, mod))
            self.assertEqual(tomllib.loads(b.read_text())["keyboard"]["layout"], lay)
            r = subprocess.run(["bash", "-c", c.read_text().replace("/etc/kmscon/kmscon.conf", "/dev/stdout")], capture_output=True, text=True).stdout.splitlines()
            self.assertEqual(r[:2], [f"xkb-layout={lay}", f"xkb-model={mod}"])
            self.assertEqual(r[2:], ["xkb-variant=intl"] if tec == "intl" else [])

    def test_pastas(self):
        p = m.SAIDA / "minha"
        (p / "etc").mkdir(parents=True)
        (p / "etc").chmod(0o700)
        (p / "etc/a.conf").write_text("x")
        (p / "etc/a.conf").chmod(0o600)
        self.assertEqual(m.conferir_pasta(str(p), True), ([], []))
        m.sobrepor(self.e | {"pasta_sistema": str(p), "pasta_pessoa": str(p)}, m.SAIDA / "raiz")
        self.assertEqual(oct((m.SAIDA / "raiz/etc").stat().st_mode)[-3:], "755")
        self.assertEqual(oct((m.SAIDA / "raiz/etc/a.conf").stat().st_mode)[-3:], "644")
        self.assertTrue((m.SAIDA / "raiz/etc/skel/etc/a.conf").is_file())
        (p / "bin").mkdir()
        self.assertTrue(m.conferir_pasta(str(p), True)[0])              # /bin é um atalho no Fedora
        (p / ".ssh").mkdir()
        self.assertIn("senha", m.conferir_pasta(str(p), False)[0][0])
        self.assertTrue(m.conferir_pasta(str(Path.home()), False)[0])

    def test_papel(self):
        from gi.repository import GdkPixbuf
        for w, h, serve in ((1920, 1080, True), (800, 600, False), (5000, 2000, True)):
            a = str(m.SAIDA / "p.jpg")
            q = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, w, h)
            q.fill(0x203040FF)
            q.savev(a, "jpeg", [], [])
            if not serve:
                self.assertRaises(ValueError, m.conferir_papel, a)
                continue
            m.sobrepor(self.e | {"papel": m.conferir_papel(a)}, m.SAIDA / "raiz")
            r = GdkPixbuf.Pixbuf.new_from_file(str(m.SAIDA / "raiz" / m.PAPEL_NA_ISO))
            self.assertEqual(r.get_width(), min(w, 3840))
        self.assertTrue((m.SIDERA / "imagens/Wallpapers/sidera.png").is_file())

    def test_comandos_e_receitas(self):
        self.assertRaises(ValueError, m.conferir_comandos, "if true; then")
        m.conferir_comandos("systemctl enable x")
        m.guardar_perfil("Mínima 1", self.e | {"desligadas": ["btop"], "nota": "n"})
        self.assertEqual(m.perfis()["Mínima 1"]["desligadas"], ["btop"])
        self.assertEqual(m.perfis()["Mínima 1"]["nota"], "")
        self.assertRaises(ValueError, m.guardar_perfil, "../..", self.e)
        m.apagar_perfil("Mínima 1")
        self.assertEqual(m.perfis(), {})
        self.assertEqual(m.limpar({"fuso": "Marte/Base", "teclado": 3, "edicao": None, "extras": [1, "gimp"]}), m.PADRAO | {"extras": ["gimp"]})

    # ---- nuvem
    def geracao(self, tam=3_000_000):
        dado = os.urandom(tam)
        (m.SAIDA / "geracao-1.iso").write_bytes(dado)
        (m.SAIDA / "geracao-1.iso.sha256").write_text(hashlib.sha256(dado).hexdigest() + "  geracao-1.iso\n")
        (m.SAIDA / "geracao-1.pacotes.txt").write_text("a|(none)|1|1|x|\n")
        return dado

    def conferir_envio(self, d, onde, dado):
        self.assertEqual(nv.enviar(1, d["id"]), 0)
        self.assertEqual((onde / "Sidera-45-Andromeda-g1.iso").read_bytes(), dado)
        subprocess.run(["sha256sum", "-c", "--quiet", "Sidera-45-Andromeda-g1.iso.sha256"], cwd=onde, check=True)
        self.assertEqual(sorted(a.name for a in onde.iterdir()), [f"Sidera-45-Andromeda-g1.{x}" for x in ("iso", "iso.sha256", "pacotes.txt")])
        self.assertEqual(nv.andamento()["estado"], "pronta")
        self.assertIn(d["id"], nv.envios(1))
        self.assertEqual([g["n"] for g in m.historico()], [1])          # os arquivos do envio não viram geração

    def test_pasta_local(self):
        dado, onde = self.geracao(), m.SAIDA / "disco externo"
        onde.mkdir()
        self.assertRaises(ValueError, nv.Conexao, "local", "", {"pasta": str(m.SAIDA)})
        d = nv.Conexao("local", "HD", {"pasta": str(onde)}).conectar()
        self.conferir_envio(d, onde, dado)
        (onde / "Sidera-45-Andromeda-g1.iso").unlink()
        (onde / "Sidera-45-Andromeda-g1.iso.parcial").write_bytes(dado[:1_000_000])      # parou no meio
        self.conferir_envio(d, onde, dado)
        (onde / "Sidera-45-Andromeda-g1.iso").unlink()
        (onde / "Sidera-45-Andromeda-g1.iso.parcial").write_bytes(b"x" * 1_000_000)      # começo estragado
        self.conferir_envio(d, onde, dado)
        self.assertRaises(ValueError, nv.Conexao, "local", "HD", {"pasta": str(onde)})
        m.guardar(self.e | {"destino": d["id"]})
        nv.remover(d["id"])
        self.assertEqual((nv.destinos(), m.escolhas()["destino"]), ([], ""))
        self.assertTrue((onde / "Sidera-45-Andromeda-g1.iso").is_file())

    def test_servidor_ssh(self):
        """Um "ssh" de mentira que roda aqui mesmo: vale para os comandos e para o rsync."""
        dado, onde, b = self.geracao(), m.SAIDA / "vps" / "minha entrada", m.SAIDA / "bin"
        b.mkdir()
        (b / "ssh").write_text(f'#!/usr/bin/bash\nwhile [[ $1 == -* ]]; do [[ $1 == -o ]] && shift; shift; done\nshift; mkdir -p "{m.SAIDA}/vps"; cd "{m.SAIDA}/vps"; exec bash -c "$*"\n')
        (b / "ssh").chmod(0o755)
        antes = os.environ["PATH"]
        os.environ["PATH"] = f"{b}:{antes}"
        try:
            for ruim in ({"host": "-oProxyCommand=x", "pasta": "a"}, {"host": "vps", "pasta": "a;id"}, {"host": "vps", "pasta": "$(id)"}, {"host": "a b", "pasta": ""}):
                self.assertRaises(ValueError, nv.Conexao, "ssh", "", ruim)
            d = nv.Conexao("ssh", "Site", {"host": "vps", "pasta": "minha entrada"}).conectar()
            self.conferir_envio(d, onde, dado)
        finally:
            os.environ["PATH"] = antes

    def servir(self, *args):
        porta = 18000 + os.getpid() % 2000
        p = subprocess.Popen([nv.rclone(), "serve", *args[:1], *args[1:], "--addr", f"127.0.0.1:{porta}"], stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (p.terminate(), p.wait()))
        for _ in range(100):
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", porta)) == 0:
                    break
            time.sleep(.05)
        return porta

    @unittest.skipUnless(nv.rclone(), "sem rclone")
    def test_s3(self):
        dado, onde = self.geracao(12_000_000), m.SAIDA / "s3/balde/isos"
        onde.parent.mkdir(parents=True)
        porta = self.servir("s3", str(m.SAIDA / "s3"), "--auth-key", "CHAVE,segredo")
        campos = {"provider": "Other", "bucket": "balde", "access_key_id": "CHAVE", "secret_access_key": "segredo", "endpoint": f"http://127.0.0.1:{porta}", "pasta": "isos"}
        self.assertRaises(ValueError, nv.Conexao("s3", "", campos | {"secret_access_key": "errado"}).conectar)
        self.assertEqual(nv._ini().sections(), [])                      # não sobra chave de conexão que falhou
        d = nv.Conexao("s3", "", campos).conectar()
        self.assertEqual(oct(nv._conf().stat().st_mode)[-3:], "600")
        self.assertNotIn("segredo", (m.CONF.parent / "destinos.json").read_text())
        self.conferir_envio(d, onde, dado)
        self.assertTrue(nv.link(1, d["id"]).startswith("http"))

    @unittest.skipUnless(nv.rclone(), "sem rclone")
    def test_webdav(self):
        dado, onde = self.geracao(), m.SAIDA / "dav/Sidera ISOs"
        onde.parent.mkdir()
        porta = self.servir("webdav", str(m.SAIDA / "dav"), "--user", "eu", "--pass", "uma senha")
        campos = {"url": f"http://127.0.0.1:{porta}", "user": "eu", "pass": "uma senha"}
        self.assertRaises(ValueError, nv.Conexao, "webdav", "", campos | {"url": "http://exemplo.com"})
        with self.assertRaisesRegex(ValueError, "recusou"):
            nv.Conexao("webdav", "", campos | {"pass": "outra"}).conectar()
        d = nv.Conexao("webdav", "", campos).conectar()
        self.assertNotIn("uma senha", nv._conf().read_text())
        self.conferir_envio(d, onde, dado)
        self.assertRaises(ValueError, nv.link, 1, d["id"])

    @unittest.skipUnless(nv.rclone(), "sem rclone")
    def test_login_no_navegador(self):
        """O navegador abre no endereço do serviço; desistir não deixa nada para trás."""
        b, abriu = m.SAIDA / "bin", m.SAIDA / "abriu"
        b.mkdir()
        (b / "xdg-open").write_text(f'#!/usr/bin/bash\ncurl -s -o /dev/null -w "%{{redirect_url}}" "$1" > "{abriu}.tmp"; mv "{abriu}.tmp" "{abriu}"\n')
        (b / "xdg-open").chmod(0o755)
        antes = os.environ["PATH"]
        os.environ["PATH"] = f"{b}:{antes}"
        try:
            for tipo, lugar, escopo in (("onedrive", "login.microsoftonline.com", "Files.ReadWrite"), ("drive", "accounts.google.com", "drive.file"), ("dropbox", "dropbox.com", ""), ("pcloud", "pcloud.com", ""), ("box", "box.com", "")):
                abriu.unlink(missing_ok=True)
                c, r = nv.Conexao(tipo, "", {}), []

                def corpo(c=c, r=r):
                    try:
                        c.conectar()
                    except ValueError as ex:
                        r.append(str(ex))
                t = threading.Thread(target=corpo)
                t.start()
                for _ in range(200):
                    if abriu.exists():
                        break
                    time.sleep(.05)
                c.cancelar()
                t.join(10)
                self.assertEqual(r, ["Conexão cancelada"], tipo)
                self.assertIn(lugar, abriu.read_text())
                self.assertIn(escopo, abriu.read_text())
                self.assertEqual((nv._ini().sections(), nv.destinos()), ([], []))
        finally:
            os.environ["PATH"] = antes

    def test_sem_espaco_e_cancelar(self):
        self.geracao()
        onde = m.SAIDA / "hd"
        onde.mkdir()
        d = nv.Conexao("local", "HD", {"pasta": str(onde)}).conectar()
        with unittest.mock.patch.object(nv, "experimentar", lambda _d: 1000):
            self.assertEqual(nv.enviar(1, d["id"]), 1)
        self.assertIn("livres", nv.andamento()["erro"])
        v = nv.Envio(1, d)
        v.cancelar()
        self.assertRaises(m.Parou, v.tudo)
        self.assertFalse(list(onde.iterdir()))


if __name__ == "__main__":
    unittest.main()
