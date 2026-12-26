#!/usr/bin/env python3
"""Testes sem tela: leituras, programas (com processos de mentira), avisos, histórico e humores da Vésper."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

tmp = tempfile.mkdtemp(prefix="constelacao-teste.")
os.environ.update(XDG_CONFIG_HOME=tmp + "/cfg", XDG_STATE_HOME=tmp + "/est")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from constelacao import historico as hi, nucleo as n, vesper  # noqa: E402
from constelacao.programas import Programa, Programas, sinal, vivo  # noqa: E402


def medida(**k):
    return n.Medida(**{**dict(quando=time.time(), cpu=5, linhas=[5] * 8, temp=45, mem_usada=20, mem_total=100, bat=70, bat_estado="Discharging", bat_w=7), **k})


class Leituras(unittest.TestCase):
    def test_textos(self):
        self.assertEqual(n.num(4700, 0), "4.700")
        self.assertEqual(n.num(1.25), "1,2")
        self.assertEqual(n.bytes_txt(6.8 * 1024 ** 3), "6,8 GB")
        self.assertEqual(n.taxa_txt(0), "0")
        self.assertEqual(n.tempo_txt(17400), "4 h 50 min")
        self.assertEqual(n._segundos("1min 2.5s"), "62 s")

    def test_leitor(self):
        l = n.Leitor()
        time.sleep(.3)
        m = l.ler()
        self.assertEqual(len(m.linhas), os.cpu_count())
        self.assertTrue(all(0 <= x <= 100 for x in m.linhas))
        self.assertGreater(m.mem_total, m.mem_usada)


class Processos(unittest.TestCase):
    def test_pausar_continuar_encerrar(self):
        falso = Path(tmp, "programa-falso")
        if not falso.exists():
            falso.write_bytes(Path("/usr/bin/sleep").read_bytes())
            falso.chmod(0o755)
        f = subprocess.Popen([falso, "60"])
        ps = Programas()
        ps.ler(rede=False)
        p = next(p for p in ps.lista if p.nome == "programa-falso")
        estado = lambda: Path(f"/proc/{f.pid}/stat").read_text().rsplit(")", 1)[1].split()[0]  # noqa: E731
        self.assertTrue(sinal(p, "pausar")[0])
        time.sleep(.1)
        self.assertEqual(estado(), "T")
        ps.ler(rede=False)
        self.assertTrue(next(p for p in ps.lista if p.nome == "programa-falso").pausado)
        self.assertTrue(sinal(p, "continuar")[0])
        time.sleep(.1)
        self.assertEqual(estado(), "S")
        sinal(p, "pausar")
        self.assertTrue(sinal(p, "encerrar")[0])         # pausado também precisa fechar
        self.assertEqual(f.wait(3), -15)
        self.assertFalse(vivo(p))
        self.assertFalse(sinal(p, "encerrar")[0])

    def test_protegidos(self):
        for nome in ("Umbriel", "Noctalia", "PipeWire"):
            self.assertFalse(sinal(Programa(nome, pids=[(os.getpid(), 1)]), "encerrar")[0])
        self.assertFalse(sinal(Programa("x", pids=[(1, 1)], meu=False), "encerrar")[0])
        self.assertFalse(sinal(Programa("x", pids=[(1, 1)], sessao=True), "encerrar")[0])
        self.assertFalse(sinal(Programa("eu", pids=[(os.getpid(), 1)]), "encerrar")[0])
        f = subprocess.Popen(["sleep", "30"])
        self.assertFalse(sinal(Programa("outro", pids=[(f.pid, 123)]), "encerrar")[0])    # pid reaproveitado
        self.assertIsNone(f.poll())
        f.kill()
        f.wait()

    def test_arvore_sem_lacos(self):
        ps = Programas()
        ps.ler()
        todos = ps.arvore(sistema=True)
        self.assertEqual(len(todos), len(ps.lista))           # ninguém some nem repete
        self.assertEqual(ps.arvore(busca="nada-com-este-nome"), [])


class Avisos(unittest.TestCase):
    def setUp(self):
        self.h = hi.Historico(Path(tempfile.mkdtemp(dir=tmp), "h.db"))
        self.c = dict(hi.PADRAO)

    def test_calor_so_depois_de_8s_e_uma_vez(self):
        v, t = hi.Vigia(self.h), time.time()
        self.assertEqual(v.ver(medida(quando=t, temp=90), self.c, "Blender"), [])
        self.assertEqual(v.ver(medida(quando=t + 9, temp=91), self.c, "Blender"), [("calor", 91, "Blender")])
        self.assertEqual(v.ver(medida(quando=t + 20, temp=92), self.c, "Blender"), [])
        outro = hi.Vigia(self.h)                                          # janela e serviço juntos: só um avisa
        outro.ver(medida(quando=t, temp=90), self.c)
        self.assertEqual(outro.ver(medida(quando=t + 9, temp=90), self.c), [])

    def test_bateria_so_fora_da_tomada(self):
        v = hi.Vigia(self.h)
        self.assertEqual(v.ver(medida(bat=8, bat_estado="Charging"), self.c), [])
        self.assertEqual(v.ver(medida(bat=8), self.c), [("bat", 8, None)])

    def test_historico(self):
        t = (time.time() // 60 - 5) * 60
        for i in range(5):
            self.h.juntar(medida(quando=t + i * 60, cpu=10 * i))
        s = self.h.serie(t - 60, t + 600)
        self.assertEqual([r[1] for r in s], [0, 10, 20, 30])
        for p, *_ in hi.PERIODOS:
            a, b = hi.janela(p)
            self.assertLess(a, time.time())
            self.assertAlmostEqual(hi.janela(p, 1)[1], a, delta=3601)

    def test_config_estragada(self):
        hi.CONFIG.parent.mkdir(parents=True, exist_ok=True)
        hi.CONFIG.write_text('{"calor": "quente", "mem": 80')
        self.assertEqual(hi.config(), hi.PADRAO)
        self.assertEqual(hi.config_definir(mem=80)["mem"], 80)
        hi.CONFIG.write_text('{"calor": "quente", "mem": 80}')
        self.assertEqual((hi.config()["calor"], hi.config()["mem"]), (85, 80))


class Vesper(unittest.TestCase):
    def setUp(self):
        self.h = hi.Historico(Path(tempfile.mkdtemp(dir=tmp), "h.db"))
        self.u, self.c = vesper.Humor(self.h), dict(hi.PADRAO)
        self.b = Programa("Blender", cpu=70, mem=8 << 30, pids=[(1, 1)])

    def test_caras(self):
        ver = lambda **k: self.u.ver(medida(**k), self.c, [self.b])  # noqa: E731
        r = ver(temp=91, cpu=94)
        self.assertEqual((r["cara"], [a[0] for a in r["acoes"]]), ("preocupada", ["Pausar o Blender", "Usar o perfil Economia", "Deixar assim"]))
        self.assertEqual(ver(bat=8, temp=91)["cara"], "sonolenta")          # bateria vem antes do calor
        self.assertEqual(ver(mem_usada=95)["assunto"], "mem")
        for _ in range(3):
            self.h.db.execute("INSERT INTO avisos VALUES(?,?,?,?)", (int(time.time()), "calor", 91, "Blender"))
        self.assertEqual(ver(temp=91)["cara"], "brava")
        self.u.deixar("calor")
        self.assertNotIn(ver(temp=91)["cara"], ("brava", "preocupada"))

    def test_surpresa_e_feliz(self):
        calma = Programa("Blender", cpu=1, pids=[(1, 1)])
        for _ in range(8):
            self.u.ver(medida(cpu=5), self.c, [calma])
        self.assertEqual(self.u.ver(medida(cpu=80), self.c, [self.b])["cara"], "surpresa")
        u = vesper.Humor(self.h)
        u.ver(medida(bat=99, bat_estado="Charging"), self.c, [])
        self.assertEqual(u.ver(medida(bat=100, bat_estado="Full"), self.c, [])["cara"], "feliz")

    def test_arte(self):
        for c in ("calma", "feliz", "surpresa", "preocupada", "brava", "sonolenta"):
            self.assertTrue((vesper.ARTE / f"{c}.webp").is_file())


class NoTerminal(unittest.TestCase):
    def test_todas_as_telas_em_todos_os_tamanhos(self):
        from constelacao.terminal import Terminal, quebra
        t = Terminal()
        t.medir(1)
        t.secoes = n.hardware(t.m)
        for tela in ("geral", "programas", "historico", "hardware"):
            t.tela = tela
            for w, h in ((20, 5), (44, 12), (80, 24), (100, 30), (120, 32), (160, 45), (240, 67)):
                for v in (True, False):
                    t.conf["vesper"] = v
                    ls = t.montar(w, h).linhas()
                    self.assertEqual(len(ls), h)
                    import re
                    self.assertTrue(all(len(re.sub(r"\x1b\[[\d;]*m", "", l)) == w for l in ls))
        self.assertTrue(all(len(x) <= 10 for x in quebra("/um/caminho/muito/comprido mesmo", 10)))

    def test_nome_malicioso(self):
        from constelacao.terminal import limpo
        self.assertNotIn("\x1b", limpo("a\x1b]52;c;x\x07b"))


class Maquina(unittest.TestCase):
    UDEV = "\n".join(["MEMORY_DEVICE_0_SIZE=17179869184", "MEMORY_DEVICE_0_MANUFACTURER=Kingston", "MEMORY_DEVICE_0_PART_NUMBER=KF2666C16S4/16G",
                      "MEMORY_DEVICE_0_TYPE=DDR4", "MEMORY_DEVICE_1_SIZE=8589934592", "MEMORY_DEVICE_1_MANUFACTURER=Unknown",
                      "MEMORY_DEVICE_1_MODULE_MANUFACTURER_ID=Bank 2, Hex 0x94", "MEMORY_DEVICE_2_SIZE=0"])

    def test_pentes(self):
        from constelacao import maquina
        r = maquina.pentes(self.UDEV)
        self.assertEqual([(m["marca"], m["gb"]) for m in r], [("Kingston Fury", 16), ("SMART Modular", 8)])
        self.assertEqual(maquina.pentes(""), [])

    def test_plantas(self):
        """Tudo dentro do aparelho, e nenhuma peça em cima de outra."""
        from constelacao import maquina
        for pl in (maquina.L14, maquina.COMUM):
            bs = [pl[k] for k in ("cpu", "gpu", "rede", "disco", "bat")] + pl["mem"]
            for i, (a, b, c, d) in enumerate(bs):
                self.assertTrue(-1 <= a < c <= 1 and 0 <= b < d <= 1, (pl["nome"], i))
                for e, f, g, h in bs[i + 1:]:
                    self.assertFalse(a < g - 1e-9 and e < c - 1e-9 and b < h - 1e-9 and f < d - 1e-9, (pl["nome"], i, (e, f, g, h)))


if __name__ == "__main__":
    import shutil
    try:
        unittest.main(verbosity=1, warnings="ignore")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
