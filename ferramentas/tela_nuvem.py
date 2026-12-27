"""Aba Nuvem: contas e pastas para onde a ISO vai, o que fazer quando ela fica pronta e o envio em andamento."""
import datetime as dt
import threading

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

import montador as m
import nuvem
from tela_editar import icone


def em_thread(fn, pronto):
    def corpo():
        try:
            r = fn()
        except Exception as e:  # noqa: BLE001 — vira aviso na janela
            r = e
        GLib.idle_add(lambda: pronto(r) and False)
    threading.Thread(target=corpo, daemon=True).start()


class Nuvem:
    def nuvem(self):
        cx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        self.g_envio = Adw.PreferencesGroup(title="Envio", visible=False)
        self.l_envio = Adw.ActionRow()
        self.b_envio = Gtk.Button(valign=Gtk.Align.CENTER)
        self.b_envio.connect("clicked", lambda *_: self.mexer_envio())
        self.l_envio.add_suffix(self.b_envio)
        self.g_envio.add(self.l_envio)
        self.barra_envio = Gtk.ProgressBar(margin_top=10)
        self.g_envio.add(self.barra_envio)
        cx.append(self.g_envio)
        self.estado_envio = None

        g = Adw.PreferencesGroup(title="Quando a ISO ficar pronta", description="Ela sempre fica neste PC, em ISOs prontas. Aqui você escolhe se ela também é enviada")
        self.r_destino = Adw.ComboRow(title="Depois de gerar")
        self.r_destino.connect("notify::selected", self.mudar_destino)
        g.add(self.r_destino)
        self.r_limite = Adw.ComboRow(title="Velocidade do envio", subtitle="Um limite deixa internet para o resto da casa",
                                     model=Gtk.StringList.new([f"Até {x} MB/s" if x else "Sem limite" for x in nuvem.LIMITES]), selected=nuvem.LIMITES.index(nuvem.config()["limite"]))
        self.r_limite.connect("notify::selected", lambda w, _p: nuvem.limitar(nuvem.LIMITES[w.get_selected()]))
        g.add(self.r_limite)
        cx.append(g)

        self.g_destinos = Adw.PreferencesGroup(title="Destinos", description="Suas contas e pastas. As chaves de acesso ficam só neste PC, na sua conta")
        b = Gtk.Button(label="Adicionar", valign=Gtk.Align.CENTER, css_classes=["suggested-action"])
        b.connect("clicked", lambda *_: self.adicionar_destino())
        self.g_destinos.set_header_suffix(b)
        cx.append(self.g_destinos)
        self.linhas_destinos = []
        self.listar_destinos()
        return cx

    def listar_destinos(self):
        for r in self.linhas_destinos:
            self.g_destinos.remove(r)
        self.linhas_destinos = []
        for d in nuvem.destinos():
            r = Adw.ActionRow(title=GLib.markup_escape_text(d["nome"]), subtitle=GLib.markup_escape_text(f"{nuvem.TIPOS[d['tipo']]['nome']} · {d.get('host', d.get('bucket', ''))} {d['pasta']}".replace("·  ", "· ")))
            r.add_suffix(icone("view-refresh-symbolic", "Conferir a conexão", lambda d=d, r=r: self.testar_destino(d)))
            r.add_suffix(icone("user-trash-symbolic", "Remover", lambda d=d: self.remover_destino(d)))
            self.linhas_destinos.append(r)
        if not self.linhas_destinos:
            self.linhas_destinos.append(Adw.ActionRow(title="Nenhum ainda", subtitle="OneDrive, Google Drive, Dropbox, MEGA, S3, servidor, disco externo…"))
        for r in self.linhas_destinos:
            self.g_destinos.add(r)
        self.mostrar_destino()

    def mostrar_destino(self):
        lista = nuvem.destinos()
        self.arrumando = True
        self.r_destino.set_model(Gtk.StringList.new(["Deixar só neste PC", *(f"Enviar para {d['nome']}" for d in lista)]))
        self.r_destino.set_selected(next((i for i, d in enumerate(lista, 1) if d["id"] == self.e["destino"]), 0))
        self.arrumando = False

    def mudar_destino(self, w, _p):
        if self.arrumando:
            return
        i, lista = w.get_selected(), nuvem.destinos()
        self.guardar(destino=lista[i - 1]["id"] if 0 < i <= len(lista) else "")

    def testar_destino(self, d):
        self.aviso(f"Conferindo {d['nome']}…")
        em_thread(lambda: nuvem.experimentar(d), lambda r: self.aviso(f"{d['nome']}: {r}" if isinstance(r, Exception) else f"{d['nome']} conectado" + (f", {m.tamanho(r)} livres" if r else "")))

    def remover_destino(self, d):
        j = Adw.AlertDialog(heading=f"Remover {d['nome']}?", body="O programa esquece a chave de acesso. O que já foi enviado continua lá.")
        j.add_response("nao", "Cancelar")
        j.add_response("sim", "Remover")
        j.set_response_appearance("sim", Adw.ResponseAppearance.DESTRUCTIVE)

        def fim(_d, r):
            if r == "sim":
                if nuvem.enviando().get("destino") == d["id"]:
                    return self.aviso("há uma ISO indo para lá agora; cancele o envio antes")
                nuvem.remover(d["id"])
                self.e = m.escolhas()
                self.listar_destinos()
                self.listar_prontas()
        j.connect("response", fim)
        j.present(self)

    # ---- adicionar
    def adicionar_destino(self):
        tipos = list(nuvem.TIPOS)
        j = Adw.Dialog(title="Adicionar destino", content_width=520, content_height=560)
        self.dialogo = j
        cx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=18, margin_bottom=18, margin_start=18, margin_end=18)
        j.g = None
        g = Adw.PreferencesGroup()
        j.tipo = Adw.ComboRow(title="Serviço", model=Gtk.StringList.new([t["nome"] for t in nuvem.TIPOS.values()]))
        j.nome = Adw.EntryRow(title="Nome aqui no programa (opcional)")
        g.add(j.tipo)
        g.add(j.nome)
        cx.append(g)
        j.lugar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        cx.append(j.lugar)
        j.frase = Gtk.Label(wrap=True, xalign=0, visible=False)
        cx.append(j.frase)
        j.ok = Gtk.Button(label="Conectar", css_classes=["suggested-action", "pill"], halign=Gtk.Align.CENTER)
        cx.append(j.ok)
        j.conexao = None
        t = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=cx, hscrollbar_policy=Gtk.PolicyType.NEVER))
        t.add_top_bar(Adw.HeaderBar())
        j.set_child(t)

        def campos(*_):
            if j.g:
                j.lugar.remove(j.g)
            tipo = nuvem.TIPOS[tipos[j.tipo.get_selected()]]
            dica = tipo.get("dica", "")
            j.g = Adw.PreferencesGroup(description=" ".join(x for x in (dica, "Ao conectar, o navegador abre para você entrar na conta. O programa não vê a sua senha." if tipo.get("login") else "") if x))
            if tipo.get("ajuda"):
                b = icone("help-about-symbolic", "Como criar o ID (página do rclone, em inglês)", lambda: Gtk.UriLauncher.new(tipo["ajuda"]).launch(self, None, None))
                j.g.set_header_suffix(b)
            j.campos = {}
            for chave, nome, forma in tipo["campos"]:
                if isinstance(forma, list):
                    r = Adw.ComboRow(title=nome, model=Gtk.StringList.new(["Outro" if x == "Other" else x for x in forma]))
                    r.valor = lambda r=r, f=forma: f[r.get_selected()]
                elif "senha" in forma:
                    r = Adw.PasswordEntryRow(title=nome + (" (opcional)" if "talvez" in forma else ""))
                    r.valor = r.get_text
                else:
                    r = Adw.EntryRow(title=nome + (" (opcional)" if forma == "talvez" and "(" not in nome else ""))
                    r.valor = r.get_text
                    if forma == "pasta":
                        r.add_suffix(icone("folder-open-symbolic", "Escolher a pasta", lambda r=r: self.pasta_do_campo(r)))
                    elif chave == "pasta" and "host" not in j.campos:
                        r.set_text("Sidera ISOs")
                j.campos[chave] = r
                j.g.add(r)
            j.lugar.append(j.g)
            j.frase.set_visible(False)
        campos()
        j.tipo.connect("notify::selected", campos)
        j.ok.connect("clicked", lambda *_: self.conectar_destino(j, tipos[j.tipo.get_selected()]))
        j.connect("closed", lambda *_: j.conexao and j.conexao.cancelar())
        j.present(self)

    def pasta_do_campo(self, r):
        def fim(dlg, res):
            try:
                r.set_text(dlg.select_folder_finish(res).get_path())
            except GLib.Error:
                pass
        Gtk.FileDialog(title="Escolher a pasta").select_folder(self, None, fim)

    def conectar_destino(self, j, tipo):
        def dizer(t, erro=False):
            j.frase.set_label(t)
            j.frase.set_css_classes(["error"] if erro else [])
            j.frase.set_visible(bool(t))
        if j.conexao:
            return j.conexao.cancelar()
        valores = {k: r.valor() for k, r in j.campos.items()}
        try:
            nuvem._limpar_campos(tipo, valores)
            c = nuvem.Conexao(tipo, j.nome.get_text(), valores)
        except ValueError as ex:
            return dizer(str(ex), True)
        login = nuvem.TIPOS[tipo].get("login")
        falta = tipo not in nuvem.SEM_RCLONE and not nuvem.rclone()
        dizer("Baixando o rclone do Fedora (33 MB), só para a sua conta…" if falta else "Entre na sua conta no navegador que abriu." if login else "Conectando…")
        j.conexao = c
        j.tipo.set_sensitive(False)
        j.lugar.set_sensitive(False)
        j.ok.set_label("Cancelar")

        def fazer():
            if falta:
                nuvem.baixar_rclone()
                if c.desistiu:
                    raise ValueError("Conexão cancelada")
                if login:
                    GLib.idle_add(lambda: dizer("Entre na sua conta no navegador que abriu.") and False)
            return c.conectar()

        def pronto(r):
            j.conexao = None
            if isinstance(r, Exception):
                j.tipo.set_sensitive(True)
                j.lugar.set_sensitive(True)
                j.ok.set_label("Conectar")
                return dizer(str(r), True)
            j.close()
            self.listar_destinos()
            self.listar_prontas()
            self.aviso(f"{r['nome']} conectado")
        em_thread(fazer, pronto)

    # ---- enviar e acompanhar
    def botao_enviar(self, n):
        lista = nuvem.destinos()
        if not lista:
            return icone("send-to-symbolic", "Enviar para a nuvem", lambda: (self.pilha.set_visible_child_name("nuvem"), self.aviso("Adicione um destino primeiro")))
        menu, grupo = Gio.Menu(), Gio.SimpleActionGroup()
        for i, d in enumerate(lista):
            a = Gio.SimpleAction.new(f"d{i}", None)
            a.connect("activate", lambda *_x, d=d: self.enviar(n, d["id"]))
            grupo.add_action(a)
            menu.append(d["nome"], f"envio.d{i}")
        b = Gtk.MenuButton(icon_name="send-to-symbolic", tooltip_text="Enviar para…", valign=Gtk.Align.CENTER, css_classes=["flat"], menu_model=menu)
        b.insert_action_group("envio", grupo)
        return b

    def enviar(self, n, ident):
        ok, msg = nuvem.comecar(n, ident)
        self.aviso(msg)
        if ok:
            self.pilha.set_visible_child_name("nuvem")

    def mexer_envio(self):
        a = nuvem.andamento()
        if nuvem.enviando():
            return self.aviso(nuvem.cancelar()[1])
        self.enviar(a["n"], a["destino"])

    def olhar_envio(self):
        a = nuvem.andamento()
        est = a["estado"]
        if est == "nada" and self.estado_envio in (None, "nada"):
            return
        if est == "gerando":
            v = a.get("velocidade") or 0
            falta = ""
            if v and a["pct"] < 99:
                g = next((g for g in self.tamanhos if g[0] == a["n"]), None)
                seg = g[1] * (1 - a["pct"] / 100) / v if g else 0
                falta = f" · faltam {round(seg / 60) or 1} min" if seg else ""
            self.l_envio.set_subtitle(f"{a['pct']:.0f}%" + (f" · {v / 1e6:.1f} MB/s".replace(".", ",") if v else "") + falta)
            self.l_envio.set_title(GLib.markup_escape_text(f"Geração {a['n']}: {a['texto']}"))
            self.barra_envio.set_fraction(a["pct"] / 100)
        if est == self.estado_envio:
            return
        antes, self.estado_envio = self.estado_envio, est
        self.g_envio.set_visible(est != "nada" and not (antes is None and est in ("pronta", "cancelada")))
        self.barra_envio.set_visible(est == "gerando")
        self.b_envio.set_visible(est != "pronta")
        self.b_envio.set_label("Cancelar" if est == "gerando" else "Enviar de novo")
        if est != "gerando" and est != "nada":
            self.l_envio.set_title(GLib.markup_escape_text({"pronta": f"{a['texto']} está em {a['nome']}", "cancelada": "Envio cancelado"}.get(est, f"Não chegou a {a['nome']}")))
            self.l_envio.set_subtitle(GLib.markup_escape_text({"pronta": "O link, se o serviço criar, está em ISOs prontas", "falhou": a.get("erro", ""), "interrompida": "O envio parou no meio"}.get(est, "A ISO continua neste PC")))
        if antes is not None and est == "pronta":
            self.listar_prontas()

    def linhas_envios(self, linha, n):
        """Dentro de cada ISO pronta: onde ela já está, com o link."""
        for ident, v in nuvem.envios(n).items():
            r = Adw.ActionRow(title=GLib.markup_escape_text(f"Em {v['nome']}"), subtitle=GLib.markup_escape_text(f"{v['arquivo']} · {dt.datetime.fromisoformat(v['quando']):%d/%m/%Y %H:%M}"))
            d = nuvem.destino(ident)
            if v.get("link"):
                r.add_suffix(icone("edit-copy-symbolic", "Copiar o link de download", lambda u=v["link"]: self.copiar(u)))
            elif d and nuvem.TIPOS[d["tipo"]].get("link"):
                b = Gtk.Button(label="Criar link", valign=Gtk.Align.CENTER)
                b.connect("clicked", lambda _b, d=d: self.criar_link(n, d))
                r.add_suffix(b)
            linha.add_row(r)

    def copiar(self, texto):
        Gdk.Display.get_default().get_clipboard().set(texto)
        self.aviso("Link copiado")

    def criar_link(self, n, d):
        j = Adw.AlertDialog(heading="Criar um link de download?", body=f"Quem tiver o link consegue baixar esta ISO de {d['nome']}, sem entrar em conta nenhuma." + (" Ele vence em 7 dias." if d["tipo"] == "s3" else ""))
        j.add_response("nao", "Cancelar")
        j.add_response("sim", "Criar link")
        j.set_response_appearance("sim", Adw.ResponseAppearance.SUGGESTED)

        def pronto(r):
            if isinstance(r, Exception):
                return self.aviso(str(r))
            self.copiar(r)
            self.listar_prontas()
        j.connect("response", lambda _j, r: r == "sim" and em_thread(lambda: nuvem.link(n, d["id"]), pronto))
        j.present(self)
