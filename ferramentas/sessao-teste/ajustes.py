#!/usr/bin/env python3
"""Grava e relê cada valor das opções do app, dentro da sessão isolada. Uso: sessao.sh python3 ajustes.py PARTE/TOTAL"""
import os
import sys

if "SIDERA_TESTE" not in os.environ:
    sys.exit("rode pela sessao.sh: fora dela, este teste mudaria a sua configuração")
import sidera_comum as sc  # noqa: E402

assert str(sc.UMBRIEL_SIDERA).startswith(os.environ["SIDERA_TESTE"])
parte, total = map(int, (sys.argv[1] if len(sys.argv) > 1 else "0/1").split("/"))
peso = lambda g: max([2, *[len(i[3]) for i in sc.AJUSTES[g]["itens"] if i[2] == "escolha" and i[0] not in ("familia_kitty", "modelo")]])
grupos = sorted(sc.AJUSTES, key=peso, reverse=True)[parte::total]
falhas = n = 0
for g in grupos:
    itens = [i for i in sc.AJUSTES[g]["itens"] if i[2] != "texto" and i[0] in sc.PADRAO
             and (i[-1][0] != "vesper_fetch" or sc.VESPER_FETCH.is_file())]
    inicio = sc.ajustes_atuais(g)
    for k in [*range(1, peso(g) + 1), None]:                 # None: volta ao padrão
        alvo = {}
        for ident, _, tipo, lo, hi, passo, _ in itens:
            alvo[ident] = (sc.PADRAO[ident] if k is None else bool(k % 2) if tipo == "bool" else lo[k % len(lo)][0] if tipo == "escolha"
                           else sc._num(tipo, hi if k % 2 else lo))
        if g == "central_abas" and not any(alvo.values()):
            alvo["c_aba_media"] = True                       # regra do app: pelo menos uma aba
        ok, msg = sc.aplicar_ajustes(g, alvo)
        if not ok:
            falhas += 1
            print(f"FALHA {g} rodada {k}: {msg[:300]}")
            continue
        sc._LIDO.clear()
        lido = sc.ajustes_atuais(g)
        for ident, v in alvo.items():
            n += 1
            if lido[ident] != v:
                falhas += 1
                print(f"FALHA {ident}: gravei {v!r}, li {lido[ident]!r}")
for v in ("umbriel", "noctalia"):
    ok, out = sc.run(v, "config", "validate")
    print(v, "válido" if ok else f"INVÁLIDO {out[:300]}")
    falhas += not ok
if parte == 0:
    for e in ("leve", "macio", "sidera"):
        ok, msg = sc.estilo_aplicar(e)
        sc._LIDO.clear()
        n += 1
        if not ok or sc.estilo_atual() != e:
            falhas += 1
            print("FALHA estilo", e, msg)
print(f"parte {parte}: {n} valores conferidos, {falhas} falhas ({', '.join(grupos)})")
sys.exit(bool(falhas))
