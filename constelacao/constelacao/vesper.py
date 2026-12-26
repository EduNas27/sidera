"""O que a Vésper sente e diz, a partir das leituras. Sem IA: regras simples, na ordem de urgência."""
from __future__ import annotations

import time
from collections import deque
from pathlib import Path

ARTE = Path(__file__).resolve().parent.parent / "arte"
NUMEROS = {5: "Cinco", 6: "Seis", 7: "Sete", 8: "Oito", 9: "Nove", 10: "Dez", 11: "Onze", 12: "Doze", 13: "Treze", 14: "Quatorze", 15: "Quinze"}


class Humor:
    def __init__(self, hist):
        self.h = hist
        self.cpus = deque(maxlen=15)
        self.feliz_ate = self.surpresa_ate = 0.0
        self.carregando = None
        self.pesado = 0
        self.quem = None
        self.calar: dict[str, float] = {}         # assunto → até quando ela não insiste

    def deixar(self, assunto, segundos=1800):
        self.calar[assunto] = time.time() + segundos

    def ver(self, m, c, lista) -> dict:
        """{'cara', 'fala', 'acoes': [(texto, ação, alvo)], 'assunto'}"""
        t = time.time()
        quieta = lambda a: self.calar.get(a, 0) > t  # noqa: E731
        apps = [p for p in lista if not p.parte and p.nome != "Constelação"]
        cpu = max(apps, key=lambda p: p.cpu, default=None)
        mem = max(apps, key=lambda p: p.mem, default=None)
        # acontecimentos que duram um pouco
        if self.carregando and m.bat_estado == "Full":
            self.feliz_ate, self.quem = t + 300, "bateria"
        self.carregando = m.bat_estado == "Charging"
        if m.cpu > 70:
            self.pesado += 1
        else:
            if self.pesado > 60 and m.cpu < 30:
                self.feliz_ate, self.quem = t + 60, "tarefa"
            if m.cpu < 30:
                self.pesado = 0
        if len(self.cpus) > 5 and m.cpu > 60 and sum(list(self.cpus)[:5]) / 5 < 25 and cpu and cpu.cpu > 20:
            self.surpresa_ate, self.quem = t + 12, cpu.nome
        self.cpus.append(m.cpu)

        def fala(cara, texto, acoes=(), assunto=""):
            return {"cara": cara, "fala": texto, "acoes": list(acoes), "assunto": assunto}

        if m.descarregando and m.bat is not None and m.bat <= c["bat"] and not quieta("bat"):
            n = NUMEROS.get(int(m.bat), f"{m.bat:.0f}")
            return fala("sonolenta", f"{n} por cento… estou quase dormindo junto. Traz o carregador antes que eu apague?",
                        [("Escurecer a tela", "escurecer", None), ("Me lembrar em 10 min", "lembrar", None)], "bat")
        if m.temp is not None and m.temp >= c["calor"] and not quieta("calor"):
            if cpu and cpu.cpu > 8:
                ac = ([(f"Pausar o {cpu.nome}", "pausar", cpu)] if cpu.pode else []) + [("Usar o perfil Economia", "economia", None), ("Deixar assim", "deixar", None)]
                if self.h.reincidente(cpu.nome) >= 3:
                    return fala("brava", f"{m.temp:.0f} graus, e é o {cpu.nome} de novo. Terceira vez em um dia. Me deixa resolver?", ac, "calor")
                return fala("preocupada", f"{m.temp:.0f} graus. O {cpu.nome} está pedindo demais do notebook, e de mim também. Posso acalmar as coisas?", ac, "calor")
            return fala("preocupada", f"{m.temp:.0f} graus, e nenhum programa explica sozinho. A saída de ar está livre?",
                        [("Usar o perfil Economia", "economia", None), ("Deixar assim", "deixar", None)], "calor")
        if m.mem_pct >= c["mem"] and mem and not quieta("mem"):
            ac = [("Ver programas", "programas", mem)] + [("Deixar assim", "deixar", None)]
            return fala("preocupada", f"A memória está em {m.mem_pct:.0f}%, e o {mem.nome} é quem mais ocupa. Se encher, tudo fica lento.", ac, "mem")
        if t < self.surpresa_ate:
            return fala("surpresa", f"Opa, o {self.quem} acordou de repente. Foi você?", [("Ver programas", "programas", cpu)])
        if t < self.feliz_ate:
            return fala("feliz", "Bateria cheia! Pode levar o notebook para onde quiser." if self.quem == "bateria" else "Terminou! Foi um trabalho pesado, e o notebook aguentou bem.")
        h = time.localtime(t).tm_hour
        ver = [("Ver programas", "programas", None)]
        if m.descarregando:
            ver.append(("Economizar bateria", "economia", None))
        ativo = cpu.nome if cpu and cpu.cpu > 1.5 and not cpu.sistema else None
        so = f"Só o {ativo} está acordado" if ativo else "Está tudo quieto"
        if 2 <= h < 5:
            return fala("sonolenta", f"{so}… e você, a essa hora. Não quer descansar um pouco?", ver)
        if m.cpu > 50:
            return fala("calma", f"O {ativo or 'sistema'} está trabalhando bastante, mas está tudo sob controle.", ver)
        return fala("calma", f"Tudo em paz por aqui. {so}" + ("… e você, a essa hora." if h >= 23 or h < 2 else "."), ver)


def agir(acao, alvo, humor: Humor, assunto="") -> tuple[bool, str] | None:
    """Faz o que a pessoa escolheu. None = a tela é que resolve (trocar de página, lembrete)."""
    from . import nucleo, programas
    if assunto and acao in ("deixar", "economia", "pausar", "lembrar", "escurecer"):
        humor.deixar(assunto, 600 if acao == "lembrar" else 1800 if acao == "deixar" else 180)
    if acao == "economia":
        ok, t = nucleo.perfil_definir("power-saver")
        return ok, "Pronto, perfil Economia. Eu fico de olho no resto." if ok else t
    if acao == "pausar":
        ok, t = programas.sinal(alvo, "pausar")
        return ok, t + (" Para voltar, é só escolher Continuar em Programas." if ok else "")
    if acao == "escurecer":
        return nucleo.brilho_reduzir()
    if acao == "deixar":
        return True, "Tudo bem, não insisto por meia hora. Eu fico de olho no resto."
    return None
