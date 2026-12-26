#!/usr/bin/env python3
"""Testes dos Papéis da Vésper que não precisam de sessão gráfica. Uso: testes.py   (os de tela: ferramentas/sessao-teste/telas.py)
Sem a arte da Vésper por perto, são pulados."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="sidera-papeis-")      # nada da configuração de verdade é lido nem escrito
os.environ["SIDERA_SEM_COMMIT"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "bin"))
from PIL import Image, ImageChops, ImageStat  # noqa: E402

import sidera_papeis as sp  # noqa: E402
import sidera_papeis_livre as spl  # noqa: E402
import sidera_papeis_troca as spt  # noqa: E402
import sidera_papeis_vivo as spv  # noqa: E402

TELAS = ((1920, 1080), (1080, 1920), (3440, 1440), (1366, 768))


def media(a, b) -> float:
    return max(ImageStat.Stat(ImageChops.difference(a.convert("RGB"), b.convert("RGB"))).mean)


@unittest.skipUnless(sp.roupas(), "falta a arte da Vésper")
class Papeis(unittest.TestCase):
    def test_toda_roupa_com_toda_expressao(self):
        """Trocar a expressão só mexe no rosto: corpo, contorno e cabelo ficam iguais."""
        for roupa, _ in sp.roupas():
            for cabelo in ("longo", "curto"):
                base = sp.figura({"roupa": roupa, "cabelo": cabelo, "expressao": "neutra", "acessorios": []})
                for cara, _ in sp.expressoes():
                    for pisca in (False, True):
                        c = {"roupa": roupa, "cabelo": cabelo, "expressao": cara, "acessorios": [], "pisca": pisca}
                        if pisca and not sp.piscada(c):
                            continue
                        with self.subTest(roupa=roupa, cabelo=cabelo, cara=cara, pisca=pisca):
                            im = sp.figura(c)
                            self.assertEqual(im.size, base.size)
                            caixa = ImageChops.difference(im.convert("RGB"), base.convert("RGB")).getbbox()
                            contorno = ImageChops.difference(im.getchannel("A"), base.getchannel("A")).histogram()
                            self.assertLess(sum(contorno[40:]), 20)        # na Nerd, até 11 pixels sob o queixo; não se vê
                            if cara != "neutra" or pisca:
                                self.assertIsNotNone(caixa)
                                self.assertTrue(caixa[0] > 280 and caixa[2] < 760 and caixa[3] < 640, caixa)

    def test_modelos_em_outras_telas(self):
        for ident, _ in sp.modelos():
            for W, H in TELAS:
                with self.subTest(modelo=ident, tela=(W, H)):
                    self.assertEqual(sp.montar(sp.modelo(ident, True), W, H).size, (W, H))

    def test_animacao_comeca_igual_ao_parado(self):
        """No instante zero, as partes somadas são a imagem parada (fora a poeira que a animação acrescenta)."""
        for ident, _ in sp.modelos():
            for nivel in ("leve", "completa"):
                p, tela = sp.modelo(ident, True), Image.new("RGBA", (1920, 1080))

                def por(im, x, y, tela=tela):
                    tela.alpha_composite(im.crop((max(0, -x), max(0, -y), min(im.width, 1920 - x), min(im.height, 1080 - y))), (max(0, x), max(0, y)))
                for parte in spv.cena(p, 1920, 1080, nivel):
                    if "im" in parte:
                        por(parte["im"], parte["x"], parte["y"])
                    elif parte["parte"] == "estrelas":
                        for e in parte["lista"]:
                            por(*e[:3])
                with self.subTest(modelo=ident, nivel=nivel):
                    self.assertLess(media(tela, sp.montar(p, 1920, 1080)), .05)

    def test_projeto_guarda_e_reabre(self):
        ident = spl.gravar(spl.de_modelo("luar"))
        self.assertIn(ident, dict(spl.meus()))
        e = spl.Edicao(spl.abrir(ident), 1920, 1080, ident)
        self.assertEqual([c["tipo"] for c in e.camadas], [c["tipo"] for c in spl.de_modelo("luar")["camadas"]])
        spl.apagar(ident)

    def test_arquivo_que_sumiu(self):
        """Uma imagem apagada vira aviso, sem travar nem perder o projeto."""
        foto = Path(tempfile.mkdtemp()) / "foto.png"
        Image.new("RGB", (800, 600), "#335577").save(foto)
        p = spl.de_modelo("minha_imagem")
        next(c for c in p["camadas"] if c["tipo"] == "imagem")["arquivo"] = str(foto)
        ident = spl.gravar(p)
        foto.unlink()
        faltas: list = []
        sp.montar(spl.abrir(ident), 640, 360, faltas=faltas)
        self.assertTrue(faltas)
        spl.apagar(ident)

    def test_cabelo_curto_antigo(self):
        c = spl.validar({"nome": "v", "camadas": [{"tipo": "vesper", "roupa": "cabelo_curto"}]})["camadas"][0]
        self.assertEqual((c["roupa"], c["cabelo"]), ("vestido", "curto"))


class Troca(unittest.TestCase):
    def setUp(self):
        self.c = spt.conf()
        self.velho, spt.roupa_agora = spt.roupa_agora, lambda: {"roupa": "sueter", "cabelo": "curto"}

    def tearDown(self):
        spt.roupa_agora = self.velho

    def qual(self, mes, dia, hora=12):
        return spt.decidir(self.c, dt.datetime(2026, mes, dia, hora))[1]

    def test_desligada_de_fabrica(self):
        self.assertFalse(spt.ligada())
        self.assertEqual(spv.conf()["nivel"], "parado")

    def test_horario(self):
        self.c["horario"]["ligada"] = True
        self.assertEqual([self.qual(5, 1, h) for h in (3, 6, 17, 18)], ["moldura", "luar", "luar", "moldura"])

    def test_ordem_de_forca(self):
        for k in spt.NOMES:
            self.c[k]["ligada"] = True
        self.assertEqual(self.qual(12, 25), "natal")
        self.assertTrue(spt.decidir(self.c, dt.datetime(2026, 5, 1, 20))[0].startswith("roupa sueter curto") or not sp.roupas())

    def test_vira_o_ano(self):
        self.c["data"] = {"ligada": True, "regras": [{"de": "28/12", "ate": "02/01", "qual": "duas"}]}
        self.assertEqual([self.qual(*d) for d in ((12, 27), (12, 28), (1, 2), (1, 3))], ["", "duas", "duas", ""])

    def test_recusa_data_e_hora_erradas(self):
        for fn, ruim in ((spt.data, "31/02"), (spt.data, "x"), (spt.hora, "25:00"), (spt.hora, "")):
            with self.subTest(valor=ruim), self.assertRaises(ValueError):
                fn(ruim)


class Arte(unittest.TestCase):
    @unittest.skipUnless(sp.roupas(), "falta a arte da Vésper")
    def test_pacote_da_arte_basta(self):
        """O que vai no pacote sidera-arte-vesper dá as mesmas opções que a pasta inteira."""
        import subprocess
        d = Path(tempfile.mkdtemp())
        subprocess.run([sys.executable, str(Path(__file__).parents[1] / "pacotes/arte_vesper.py"), str(sp.pasta_arte()), str(d)], check=True, stdout=subprocess.DEVNULL)
        ver = "import json, sidera_papeis as sp; print(json.dumps([sp.catalogo(), [c for c, _ in sp.expressoes() if sp.piscada({'expressao': c})]], sort_keys=True))"
        saida = [subprocess.run([sys.executable, "-c", ver], env=os.environ | {"SIDERA_ARTE_VESPER": str(x), "PYTHONPATH": sys.path[0]}, capture_output=True, text=True, check=True).stdout
                 for x in (sp.pasta_arte(), d)]
        self.assertEqual(json.loads(saida[0]), json.loads(saida[1]))


if __name__ == "__main__":
    unittest.main()
