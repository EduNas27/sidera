"""A janela do sidera-iso. A lógica está toda em montador.py."""
import datetime as dt
import threading
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

import montador as m  # noqa: E402
from tela_editar import Editar  # noqa: E402
from tela_nuvem import Nuvem  # noqa: E402
from tela_renovar import Renovar  # noqa: E402

CSS = """
window { font-family: Outfit, sans-serif; background: #0A0E1A; color: #DCE6FF; }
headerbar, .rodape { background: #0E1426; }
.rodape { padding: 12px 18px; border-top: 1px solid rgba(143,184,255,.14); }
list.boxed-list, .boxed-list { background: #1A2238; box-shadow: none; }
.sugestao, button.suggested-action { background: #4F8CFF; color: #0A0E1A; }
progressbar progress { background: #4F8CFF; }
switch:checked { background: #4F8CFF; }
dialog sheet, popover contents { background: #0E1426; }
.comandos { background: #1A2238; border-radius: 12px; padding: 10px; }
.comandos textview, .comandos text { background: transparent; }
"""


def em_thread(fn, pronto=None):
    def corpo():
        try:
            r = fn()
        except Exception as e:  # noqa: BLE001 — vira aviso na janela
            r = e
        if pronto:
            GLib.idle_add(lambda: pronto(r) and False)
    threading.Thread(target=corpo, daemon=True).start()


def botao(icone, dica, fn, *classes):
    b = Gtk.Button(icon_name=icone, tooltip_text=dica, valign=Gtk.Align.CENTER, css_classes=["flat", *classes])
    b.connect("clicked", lambda *_: fn())
    return b


class Janela(Editar, Nuvem, Renovar, Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Sidera ISO", default_width=860, default_height=780)
        self.e, self.chaves, self.mexendo, self.estado = m.escolhas(), {}, False, ""
        self.pilha = Adw.ViewStack(vexpand=True)
        self.pilha.add_titled_with_icon(self.rolagem(self.montar()), "montar", "Montar", "view-list-symbolic")
        self.pilha.add_titled_with_icon(self.rolagem(self.editar()), "editar", "Editar", "document-edit-symbolic")
        self.pilha.add_titled_with_icon(self.rolagem(self.nuvem()), "nuvem", "Nuvem", "folder-remote-symbolic")
        self.pilha.add_titled_with_icon(self.rolagem(self.renovar()), "automatico", "Automático", "view-refresh-symbolic")
        self.prontas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        self.pilha.add_titled_with_icon(self.rolagem(self.prontas), "prontas", "ISOs prontas", "media-optical-symbolic")
        topo = Adw.HeaderBar(title_widget=Adw.ViewSwitcher(stack=self.pilha, policy=Adw.ViewSwitcherPolicy.WIDE))
        self.avisos = Adw.ToastOverlay(child=self.pilha)
        tudo = Adw.ToolbarView(content=self.avisos)
        tudo.add_top_bar(topo)
        tudo.add_bottom_bar(self.rodape())
        self.set_content(tudo)
        self.listar_prontas()
        self.olhar()
        self.conferir()
        GLib.timeout_add(1000, self.olhar)

    @staticmethod
    def rolagem(filho):
        for lado in ("top", "bottom", "start", "end"):
            getattr(filho, f"set_margin_{lado}")(18)
        return Gtk.ScrolledWindow(child=Adw.Clamp(child=filho, maximum_size=680), hscrollbar_policy=Gtk.PolicyType.NEVER)

    def aviso(self, texto):
        self.avisos.dismiss_all()
        self.avisos.add_toast(Adw.Toast(title=GLib.markup_escape_text(texto), timeout=5))

    # ---- montar
    def montar(self):
        cx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        self.g_novo = Adw.PreferencesGroup(title="Desde a última ISO")
        self.l_novo = Adw.ExpanderRow(title="Conferindo…")
        self.g_novo.add(self.l_novo)
        self.linhas_novo = []
        cx.append(self.g_novo)
        grupos = {}
        for p in m.pecas():
            if p["grupo"] not in grupos:
                grupos[p["grupo"]] = Adw.PreferencesGroup(title=p["grupo"])
                cx.append(grupos[p["grupo"]])
            r = Adw.SwitchRow(title=p["nome"], subtitle=p["dica"], active=p["id"] not in self.e["desligadas"])
            r.connect("notify::active", lambda w, _p, i=p["id"]: self.trocar(i, w.get_active()))
            self.chaves[p["id"]] = r
            grupos[p["grupo"]].add(r)
        self.g_mais = Adw.PreferencesGroup(title="A mais", description="Pacote do Fedora ou do Terra (gimp), Flatpak (org.gimp.GIMP) ou um arquivo .rpm")
        self.g_mais.set_header_suffix(botao("document-open-symbolic", "Escolher um arquivo .rpm", self.escolher_rpm))
        self.campo = Adw.EntryRow(title="Nome do pacote ou do Flatpak", show_apply_button=True)
        self.campo.connect("apply", lambda *_: self.por_mais(self.campo.get_text()))
        self.g_mais.add(self.campo)
        self.linhas_mais = []
        cx.append(self.g_mais)
        self.listar_mais()
        g = Adw.PreferencesGroup(title="Geração")
        opcoes = list(m.COMPACTAR)
        self.r_compactar = r = Adw.ComboRow(title="Compactação", model=Gtk.StringList.new(list(m.COMPACTAR.values())), selected=opcoes.index(self.e["compactar"]))
        r.connect("notify::selected", lambda w, _p: self.guardar(compactar=opcoes[w.get_selected()]))
        g.add(r)
        n = Adw.EntryRow(title="Nota desta versão (opcional)", text=self.e["nota"])
        n.connect("changed", lambda w: self.guardar(nota=w.get_text().strip()))
        g.add(n)
        cx.append(g)
        return cx

    def guardar(self, **novo):
        self.e |= novo
        m.guardar(self.e)

    def trocar(self, ident, sim):
        if self.mexendo:
            return
        junto = m.ligar(self.e, ident, sim)
        self.guardar()
        self.mexendo = True
        for i in junto:
            self.chaves[i].set_active(sim)
        self.mexendo = False
        if junto:
            self.aviso(f"{'Ligada' if sim else 'Desligada'} junto: {', '.join(self.chaves[i].get_title() for i in junto)}")
        self.conferir()

    def listar_mais(self):
        for r in self.linhas_mais:
            self.g_mais.remove(r)
        self.linhas_mais = []
        for x in self.e["extras"]:
            tipo = m.tipo_extra(x)
            r = Adw.ActionRow(title=GLib.markup_escape_text(Path(x).name if tipo == "rpm" else x), subtitle={"rpm": "Arquivo .rpm", "flatpak": "Flatpak do Flathub", "pacote": "Pacote"}[tipo])
            r.add_suffix(botao("user-trash-symbolic", "Tirar da ISO", lambda x=x: self.tirar_mais(x)))
            self.g_mais.add(r)
            self.linhas_mais.append(r)

    def por_mais(self, texto):
        texto = texto.strip()
        if not texto:
            return
        self.campo.set_sensitive(False)
        self.aviso("Procurando…")

        def pronto(r):
            self.campo.set_sensitive(True)
            if isinstance(r, Exception):
                return self.aviso(str(r))
            self.campo.set_text("")
            self.guardar(extras=list(dict.fromkeys([*self.e["extras"], r])))
            self.listar_mais()
            self.conferir()
        em_thread(lambda: m.conferir_extra(texto), pronto)

    def tirar_mais(self, x):
        self.guardar(extras=[y for y in self.e["extras"] if y != x])
        self.listar_mais()
        self.conferir()

    def escolher_rpm(self):
        f = Gtk.FileFilter(name="Pacotes RPM")
        f.add_suffix("rpm")
        d = Gtk.FileDialog(title="Escolher um pacote", default_filter=f)

        def fim(dlg, res):
            try:
                self.por_mais(dlg.open_finish(res).get_path())
            except GLib.Error:
                pass
        d.open(self, None, fim)

    def conferir(self):
        def pronto(r):
            if isinstance(r, Exception):
                return self.aviso(str(r))
            (erros, avisos), n, v = r
            self.erros = [x for x in erros if "sendo gerada" not in x]
            for w in self.linhas_novo:
                self.l_novo.remove(w)
            q = len(n["mudancas"])
            self.l_novo.set_title(f"{q} mudança{'s' if q != 1 else ''} no Sidera" if n["antes"] else "Primeira ISO feita por aqui")
            self.l_novo.set_subtitle(GLib.markup_escape_text(" · ".join(f"{nome} {v[k]}" for k, nome in (("sidera", "Sidera"), ("constelacao", "Constelação"), ("musica", "Música")) if v[k])))
            self.linhas_novo = [Adw.ActionRow(title=GLib.markup_escape_text(t), icon_name=i) for t, i in
                                [(x, "dialog-error-symbolic") for x in self.erros] + [(x, "dialog-warning-symbolic") for x in avisos] + [(x, None) for x in n["mudancas"][:30]]]
            for w in self.linhas_novo:
                self.l_novo.add_row(w)
            if self.erros or avisos:
                self.l_novo.set_expanded(True)
            self.estado = ""
            self.olhar()
        e = dict(self.e)
        em_thread(lambda: (m.conferir(e, completa=False), m.novidades(), m.versoes()), pronto)

    # ---- rodapé
    def rodape(self):
        self.erros = []
        cx = Gtk.Box(spacing=16, css_classes=["rodape"])
        meio = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, hexpand=True, valign=Gtk.Align.CENTER)
        self.frase = Gtk.Label(xalign=0, wrap=True, max_width_chars=60)
        self.barra = Gtk.ProgressBar(visible=False)
        meio.append(self.frase)
        meio.append(self.barra)
        cx.append(meio)
        self.b_registro = Gtk.Button(label="Ver registro", valign=Gtk.Align.CENTER, visible=False)
        self.b_registro.connect("clicked", lambda *_: Gtk.FileLauncher.new(Gio.File.new_for_path(str(m.REGISTRO))).launch(self, None, None))
        cx.append(self.b_registro)
        self.b_gerar = Gtk.Button(label="Gerar ISO", valign=Gtk.Align.CENTER, css_classes=["suggested-action", "pill"])
        self.b_gerar.connect("clicked", lambda *_: self.gerar())
        cx.append(self.b_gerar)
        return cx

    def olhar(self):
        self.olhar_envio()
        a = m.andamento()
        gerando = a["estado"] == "gerando"
        self.olhar_renovar(gerando)
        if gerando:
            minutos = int(time.time() - a["comeco"]) // 60
            self.frase.set_label(f"{a['texto']} · {a['pct']:.0f}% · {minutos} min")
            self.barra.set_fraction(a["pct"] / 100)
        if a["estado"] == self.estado:
            return True
        if self.estado == "gerando":
            self.listar_prontas()
            self.conferir()
        self.estado = a["estado"]
        self.barra.set_visible(gerando)
        self.b_registro.set_visible(a["estado"] in ("falhou", "interrompida"))
        self.b_gerar.set_sensitive(gerando or not self.erros)
        self.b_gerar.set_label("Cancelar" if gerando else "Gerar ISO")
        (self.b_gerar.remove_css_class if gerando else self.b_gerar.add_css_class)("suggested-action")
        if not gerando:
            self.frase.set_label(self.erros[0] if self.erros else {"pronta": f"Pronta: {a.get('iso', '')}", "falhou": "Não deu certo: " + (a.get("erro") or "").split("\n")[0][:160], "cancelada": "Cancelada. A ISO anterior continua no lugar.",
                                 "interrompida": "A última geração foi interrompida no meio."}.get(a["estado"], "Leva uns 20 minutos. Pode fechar a janela enquanto gera."))
        return True

    def gerar(self):
        if m.rodando():
            d = Adw.AlertDialog(heading="Cancelar a geração?", body="O que foi feito até aqui se perde. A ISO anterior continua no lugar.")
            d.add_response("nao", "Continuar gerando")
            d.add_response("sim", "Cancelar")
            d.set_response_appearance("sim", Adw.ResponseAppearance.DESTRUCTIVE)
            d.connect("response", lambda _d, r: r == "sim" and self.aviso(m.cancelar()[1]))
            return d.present(self)
        self.b_gerar.set_sensitive(False)
        self.frase.set_label("Conferindo os pacotes…")

        def pronto(r):
            self.estado = ""
            if isinstance(r, Exception) or not r[0]:
                self.b_gerar.set_sensitive(True)
                self.frase.set_label(str(r if isinstance(r, Exception) else r[1]))
        e = dict(self.e)

        def fazer():
            erros, _ = m.conferir(e)
            return (False, erros[0]) if erros else m.comecar(e)
        em_thread(fazer, pronto)

    # ---- prontas
    def listar_prontas(self):
        while (f := self.prontas.get_first_child()):
            self.prontas.remove(f)
        lista = m.historico()
        self.tamanhos = [(x["n"], x["tamanho"]) for x in lista]
        if not lista:
            return self.prontas.append(Adw.StatusPage(icon_name="media-optical-symbolic", title="Nenhuma ISO ainda", description="Escolha as peças em Montar e clique em Gerar ISO."))
        g = Adw.PreferencesGroup(title="ISOs prontas", description=f"{m.tamanho(sum(x['tamanho'] for x in lista))} em {m.SAIDA}")
        g.set_header_suffix(botao("folder-open-symbolic", "Abrir a pasta", lambda: Gtk.FileLauncher.new(Gio.File.new_for_path(str(m.SAIDA))).launch(self, None, None)))
        nomes = {p["id"]: p["nome"] for p in m.pecas()}
        for i, x in enumerate(lista):
            d = x["dados"]
            quando = dt.datetime.fromisoformat(d["quando"])
            r = Adw.ExpanderRow(title=f"Geração {x['n']}" + (" · a mais nova" if i == 0 else ""),
                                subtitle=GLib.markup_escape_text(" · ".join(t for t in (f"{quando:%d/%m/%Y %H:%M}", m.tamanho(x["tamanho"]), d.get("nota", "")) if t)))
            r.add_suffix(self.botao_enviar(x["n"]))
            r.add_suffix(botao("media-playback-start-symbolic", "Testar na máquina virtual", lambda n=x["n"]: self.aviso(m.testar(n)[1])))
            r.add_suffix(botao("drive-removable-media-symbolic", "Gravar num pendrive", lambda a=x["arquivo"]: self.pendrive(a)))
            r.add_suffix(botao("user-trash-symbolic", "Mandar para a lixeira", lambda x=x: self.apagar(x)))
            mud = m.mudou(x["n"])
            for titulo, texto in (("Versões", " · ".join([f"{k} {v}" for k, v in d.get("versoes", {}).items()] + [f"Fedora {d.get('fedora', '45')}"])), ("NÃO use esta ISO" if d.get("problemas") else "Conferida", "; ".join(d.get("problemas", [])) or ("Arquivo, pacotes e imagem certos. Falta ligar num PC" if d.get("conferida") else "")), ("Ficou de fora", ", ".join(nomes.get(k, k) for k in d.get("desligadas", []))),
                                  ("A mais", ", ".join(Path(k).name for k in d.get("extras", []))), (f"Entrou desde a {mud.get('antes')}", ", ".join(mud.get("entrou", []))), ("Saiu", ", ".join(mud.get("saiu", []))),
                                  (f"Atualizou ({len(mud.get('atualizou', []))})", "\n".join(mud.get("atualizou", [])[:40]))):
                if texto:
                    r.add_row(Adw.ActionRow(title=titulo, subtitle=GLib.markup_escape_text(texto), css_classes=["property"], subtitle_selectable=True))
            self.linhas_envios(r, x["n"])
            o = Adw.ActionRow(title="Testar em outro PC", subtitle="Junta a ISO, as máquinas virtuais prontas e o guia numa pasta", activatable=True)
            o.add_suffix(Gtk.Image(icon_name="computer-symbolic"))
            o.connect("activated", lambda _r, n=x["n"]: self.outro_pc(n))
            r.add_row(o)
            if d.get("receita"):
                u = Adw.ActionRow(title="Usar estas escolhas", subtitle="Volta Montar e Editar para como estavam nesta geração", activatable=True)
                u.add_suffix(Gtk.Image(icon_name="edit-undo-symbolic"))
                u.connect("activated", lambda _r, e=d["receita"]: self.usar_receita(e))
                r.add_row(u)
            g.add(r)
        self.prontas.append(g)

    def outro_pc(self, n):
        d = Adw.AlertDialog(heading="Testar em outro PC", body="Uma pasta com tudo: copie para o outro PC e siga o LEIA.md.")
        g = Adw.PreferencesGroup(title="Máquinas virtuais prontas", description="Linux com virt-manager: bash sidera-vm.sh seguido do nome")
        for nome, oque in (("live", "Só experimentar, sem disco"), ("uefi", "Instalar num PC comum"), ("seguro", "Instalar com Secure Boot"), ("bios", "Instalar num PC antigo")):
            g.add(Adw.ActionRow(title=nome, subtitle=oque))
        g.add(Adw.ActionRow(title="Outro programa (Windows, VirtualBox)", subtitle="4 GB de memória, 4 processadores, disco de 40 GB, UEFI. A tabela completa está no LEIA.md"))
        d.set_extra_child(g)
        d.add_response("nao", "Cancelar")
        d.add_response("guia", "Ler o guia")
        d.add_response("sim", "Escolher a pasta…")
        d.set_response_appearance("sim", Adw.ResponseAppearance.SUGGESTED)

        def fim(_d, r):
            if r == "guia":
                Gtk.FileLauncher.new(Gio.File.new_for_path(str(m.RAIZ / "docs/testar-em-outro-pc.md"))).launch(self, None, None)
            elif r == "sim":
                Gtk.FileDialog(title="Onde pôr a pasta do teste").select_folder(self, None, escolhida)

        def escolhida(dlg, res):
            try:
                pasta = dlg.select_folder_finish(res).get_path()
            except GLib.Error:
                return
            self.aviso("Copiando a ISO…")
            em_thread(lambda: m.outro_pc(n, pasta), lambda r: self.aviso(str(r) if isinstance(r, Exception) else f"Pronto: {r[1]}" if r[0] else r[1]))
        d.connect("response", fim)
        self.dialogo = d
        d.present(self)

    def pendrive(self, arq):
        """Quem grava é o Fedora Media Writer: ele mostra os pendrives e confirma antes de apagar."""
        app = next((a for a in Gio.AppInfo.get_all() if "mediawriter" in (a.get_id() or "").lower()), None)
        if not app:
            return self.aviso("Instale o Fedora Media Writer para gravar o pendrive")
        Gdk.Display.get_default().get_clipboard().set(str(m.SAIDA / arq))
        app.launch([], None)
        self.aviso("No Media Writer: Selecionar arquivo .iso. O caminho já está copiado")

    def apagar(self, x):
        d = Adw.AlertDialog(heading=f"Mandar a geração {x['n']} para a lixeira?", body=f"{m.tamanho(x['tamanho'])}. O espaço só volta quando você esvaziar a lixeira.")
        d.add_response("nao", "Cancelar")
        d.add_response("sim", "Mandar para a lixeira")
        d.set_response_appearance("sim", Adw.ResponseAppearance.DESTRUCTIVE)

        def fim(_d, r):
            if r == "sim":
                self.aviso(m.apagar(x["n"])[1])
                self.listar_prontas()
        d.connect("response", fim)
        d.present(self)


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id="local.sidera.Iso")

    def do_activate(self):
        if (j := self.get_active_window()):
            return j.present()
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 700)
        Janela(self).present()


def abrir() -> int:
    return App().run([])
