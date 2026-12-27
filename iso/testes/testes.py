#!/usr/bin/env python3
"""Testes do programa sidera-iso, sem gerar ISO: python3 testes/testes.py"""
import hashlib
import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ferramentas"))
import montador as m  # noqa: E402


def nomes(texto, tag="package"):
    return [e.get("name") for e in ET.fromstring(texto).iter(tag)]


class Testes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        p = Path(self.tmp.name)
        m.CONF, m.SAIDA, m.ISO, m.ANDAMENTO = p / "conf/e.json", p, p / "Sidera.iso", p / "andamento.json"
        self.e = m.escolhas()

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
        nova("um", "a|(none)|1|1|x|\nb|(none)|1|1|x|\n")
        self.assertEqual(m.guardar_atual()["n"], 1)
        self.assertEqual(m.guardar_atual()["n"], 1)
        nova("dois", "a|(none)|2|1|x|\nc|(none)|1|1|x|\n")
        self.assertEqual(m.guardar_atual({"nota": "x"})["dados"]["nota"], "x")
        self.assertEqual(m.mudou(2), {"antes": 1, "entrou": ["c"], "saiu": ["b"], "atualizou": ["a 1-1 → 2-1"]})
        (m.SAIDA / "geracao-2.iso").unlink()               # apagada: o número não se repete
        nova("tres", "a|(none)|3|1|x|\n")
        self.assertEqual(m.guardar_atual()["n"], 3)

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


if __name__ == "__main__":
    unittest.main()
