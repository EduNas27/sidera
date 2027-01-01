"""Aba Automático: a ISO se renova sozinha quando sai algo novo. A lógica está em renovar.py."""
import datetime as dt
import time

from gi.repository import Adw, GLib, Gtk

import montador as m
import renovar
from tela_nuvem import em_thread


class Renovar:
    def renovar(self):
        cx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        est = renovar.estado()
        self.arrumando_auto = False

        self.g_novo_auto = Adw.PreferencesGroup(title="O que saiu de novo")
        self.b_procurar = Gtk.Button(label="Procurar", valign=Gtk.Align.CENTER)
        self.b_procurar.connect("clicked", lambda *_: self.procurar_novo())
        self.g_novo_auto.set_header_suffix(self.b_procurar)
        self.linhas_auto = []
        cx.append(self.g_novo_auto)

        self.b_renovar = Gtk.Button(label="Renovar agora", halign=Gtk.Align.CENTER, css_classes=["suggested-action", "pill"])
        self.b_renovar.connect("clicked", lambda *_: self.renovar_agora())
        cx.append(self.b_renovar)

        g = Adw.PreferencesGroup(title="Sozinho", description="Só gera na tomada, com internet sem limite e 25 GB livres. Nunca envia nem publica")
        modos, cada = list(renovar.MODOS), list(renovar.CADA)
        self.r_modo = Adw.ComboRow(title="Quando sair algo novo", model=Gtk.StringList.new(list(renovar.MODOS.values())), selected=modos.index(est["modo"]))
        self.r_modo.connect("notify::selected", lambda w, _p: self.mudar_modo(modos[w.get_selected()]))
        g.add(self.r_modo)
        self.r_cada = Adw.ComboRow(title="Procurar", model=Gtk.StringList.new([x[0] for x in renovar.CADA.values()]), selected=cada.index(est["cada"]), sensitive=est["modo"] != "desligado")
        self.r_cada.connect("notify::selected", lambda w, _p: renovar.mudar(cada=cada[w.get_selected()]))
        g.add(self.r_cada)
        self.r_guardar = Adw.ComboRow(title="Guardar as últimas", subtitle="As automáticas mais antigas são apagadas. As que você gerou ficam", model=Gtk.StringList.new([str(x) for x in renovar.GUARDAR]), selected=renovar.GUARDAR.index(est["guardar"]))
        self.r_guardar.connect("notify::selected", lambda w, _p: renovar.mudar(guardar=renovar.GUARDAR[w.get_selected()]))
        g.add(self.r_guardar)
        self.l_resultado = Adw.ActionRow(title="Última renovação", css_classes=["property"], subtitle_selectable=True)
        g.add(self.l_resultado)
        cx.append(g)

        self.g_fedora = Adw.PreferencesGroup(title="Versão do Fedora")
        self.l_fedora = Adw.ActionRow()
        self.b_fedora = Gtk.Button(valign=Gtk.Align.CENTER)
        self.b_fedora.connect("clicked", lambda *_: self.trocar_fedora())
        self.l_fedora.add_suffix(self.b_fedora)
        self.g_fedora.add(self.l_fedora)
        cx.append(self.g_fedora)
        self.mostrar_novo()
        return cx

    def mostrar_novo(self):
        est = renovar.estado()
        n, fed = est["novo"], est["novo"].get("fedora") or {}
        for r in self.linhas_auto:
            self.g_novo_auto.remove(r)
        self.linhas_auto = []

        def linha(titulo, sub, icone=None, itens=()):
            r = (Adw.ExpanderRow if itens else Adw.ActionRow)(title=GLib.markup_escape_text(titulo), subtitle=GLib.markup_escape_text(sub))
            if icone:
                r.add_prefix(Gtk.Image(icon_name=icone))
            for x in itens:
                r.add_row(Adw.ActionRow(title=GLib.markup_escape_text(x)))
            self.g_novo_auto.add(r)
            self.linhas_auto.append(r)
        if est["buscou"]:
            self.g_novo_auto.set_description(f"Procurei em {dt.datetime.fromtimestamp(est['buscou']):%d/%m às %H:%M}" + (f", comparando com a geração {n['geracao']}" if n.get("geracao") else ""))
        if not n:
            linha("Ainda não procurei", "Clique em Procurar para comparar a última ISO com o que há hoje")
        else:
            if fed:
                linha(f"Fedora {fed['n']}", "Já saiu, mas ainda falta: " + ", ".join(fed["falta"]) if fed["falta"] else "Pronto para uma ISO de teste, à parte da principal", "software-update-available-symbolic")
            if n["versoes"] or n["sidera"]:
                linha("Sidera", " · ".join(n["versoes"]) or f"{len(n['sidera'])} mudança{'s' if len(n['sidera']) != 1 else ''}", "software-update-available-symbolic", n["sidera"][:30])
            for g, nome, _ in renovar.GRUPOS:
                ps = [x for x in n["pacotes"] if x["grupo"] == g]
                if ps:
                    linha(nome, f"{len(ps)} pacote{'s' if len(ps) > 1 else ''}" if g == "resto" or len(ps) > 1 else f"{ps[0]['de']} → {ps[0]['para']}", "software-update-available-symbolic",
                          [f"{x['nome']}  {x['de']} → {x['para']}" for x in ps[:60]] + ([f"e mais {len(ps) - 60}"] if len(ps) > 60 else []))
            if not self.linhas_auto:
                linha("Tudo em dia" if n["geracao"] else "Ainda não há ISO para comparar", "A última ISO já tem o que há de mais novo" if n["geracao"] else "Renovar agora gera a primeira", "emblem-ok-symbolic")
        self.l_resultado.set_subtitle(GLib.markup_escape_text(est["resultado"] or "Nenhuma ainda"))
        outro = renovar.de_teste(self.e)
        self.l_fedora.set_title(f"A ISO principal usa o Fedora {self.e['fedora']}")
        if outro:
            self.l_fedora.set_subtitle(f"Há uma ISO de teste com o Fedora {outro}. Ligue-a num PC antes de trocar")
            self.b_fedora.set_label(f"Passar para o {outro}")
        else:
            self.l_fedora.set_subtitle("Quando sair outro, ele vira uma ISO de teste à parte. Você decide quando trocar")
            self.b_fedora.set_label(f"Voltar ao {m.PADRAO['fedora']}")
        self.b_fedora.set_visible(bool(outro) or self.e["fedora"] != m.PADRAO["fedora"])

    def olhar_renovar(self, gerando):
        """Chamado a cada segundo pela janela: quem gera pode ser o relógio, fora daqui."""
        self.b_renovar.set_sensitive(not gerando)
        quando = renovar.estado()
        v = (quando["buscou"], quando["resultado"])
        if v != getattr(self, "visto_auto", v):
            self.mostrar_novo()
            self.listar_prontas()
        self.visto_auto = v

    def procurar_novo(self):
        self.b_procurar.set_sensitive(False)
        self.b_procurar.set_label("Procurando…")

        def pronto(r):
            self.b_procurar.set_sensitive(True)
            self.b_procurar.set_label("Procurar")
            if isinstance(r, Exception):
                self.aviso(str(r) if isinstance(r, ValueError) else "Não consegui procurar; veja a internet")
            self.mostrar_novo()
        e = dict(self.e)
        em_thread(lambda: renovar.procurar(e), pronto)

    def renovar_agora(self):
        self.b_renovar.set_sensitive(False)
        ok, msg = renovar.comecar()
        self.aviso("Procurando. Se houver algo novo, a geração começa em seguida" if ok else msg)

    def mudar_modo(self, modo):
        if self.arrumando_auto:
            return
        antes, cada = renovar.estado()["modo"], list(renovar.CADA)[self.r_cada.get_selected()]

        def pronto(r):
            if isinstance(r, Exception):
                self.aviso(str(r))
                self.arrumando_auto = True
                self.r_modo.set_selected(list(renovar.MODOS).index(antes))
                self.arrumando_auto = False
            self.r_cada.set_sensitive(renovar.estado()["modo"] != "desligado")
        em_thread(lambda: renovar.agendar(modo, cada), pronto)

    def trocar_fedora(self):
        alvo = renovar.de_teste(self.e) or m.PADRAO["fedora"]
        d = Adw.AlertDialog(heading=f"Usar o Fedora {alvo} na ISO principal?", body="Vale a partir da próxima geração. Só troque depois de ligar e instalar a ISO de teste num PC. Dá para voltar.")
        d.add_response("nao", "Cancelar")
        d.add_response("sim", f"Usar o Fedora {alvo}")
        d.set_response_appearance("sim", Adw.ResponseAppearance.SUGGESTED)

        def fim(_d, r):
            if r != "sim":
                return
            try:
                self.e |= renovar.adotar(alvo)
            except ValueError as ex:
                return self.aviso(str(ex))
            self.mostrar_novo()
            self.aviso(f"A próxima ISO usa o Fedora {alvo}")
        d.connect("response", fim)
        self.dialogo = d
        d.present(self)
