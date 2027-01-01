#!/usr/bin/env python3
"""Constelação, o monitor de sistema do Sidera.

  constelacao [geral|programas|historico|hardware]   abre a janela
  constelacao terminal [tela]                        abre no terminal
  constelacao relatorio                              escreve o relatório de hardware
  constelacao registrar                              o serviço que anota com a janela fechada
  constelacao idioma [pt|en|es|auto]                 língua dos programas do Sidera; sem nada, mostra as que há
  constelacao registro [ligar|desligar]              liga ou desliga esse serviço; sem nada, diz como está
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

TELAS = ("geral", "programas", "historico", "hardware")


def main(a):
    if a and a[0] in ("-h", "--help", "ajuda"):
        print(__doc__)
    elif a and a[0] in ("-V", "--version"):
        from constelacao import VERSAO
        print("Constelação", VERSAO)
    elif a and a[0] == "relatorio":
        from constelacao import historico, nucleo
        print(nucleo.relatorio(nucleo.hardware(nucleo.Leitor().ler(), historico.Historico().picos_hoje())))
    elif a and a[0] == "registrar":
        from constelacao.historico import registrar
        registrar()
    elif a and a[0] == "registro" and a[1:] in ([], ["ligar"], ["desligar"]):
        from constelacao import historico, lingua
        if not a[1:]:
            print("ligado" if historico.registro_ligado() else "desligado")
            return 0
        ok, msg = historico.registro_definir(a[1] == "ligar")
        print(lingua.tr(msg))
        return 0 if ok else 1
    elif a and a[0] == "idioma" and len(a) < 3:
        from constelacao import lingua
        if a[1:] and not lingua.definir(a[1]):
            print("Línguas: " + ", ".join(c for c, _ in lingua.linguas()) + ", auto", file=sys.stderr)
            return 1
        for c, nome in [*lingua.linguas(), ("auto", "a do sistema")]:
            print("*" if c == lingua.escolhida() else " ", c, nome)
    elif a and a[0] == "terminal":
        from constelacao.terminal import abrir
        return abrir(a[1] if len(a) > 1 and a[1] in TELAS else "geral")
    elif not a or a[0] in TELAS:
        from constelacao.janela import abrir
        return abrir(a[0] if a else "geral")
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)
