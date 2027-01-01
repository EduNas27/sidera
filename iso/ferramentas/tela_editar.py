"""Aba Editar: nome da edição, papel de parede, teclado, fuso, arquivos, comandos e receitas guardadas."""
import zoneinfo
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

import montador as m

BRASIL = ["America/Sao_Paulo", "America/Bahia", "America/Fortaleza", "America/Recife", "America/Belem", "America/Cuiaba", "America/Campo_Grande", "America/Manaus", "America/Porto_Velho", "America/Boa_Vista", "America/Rio_Branco", "America/Noronha"]
FUSOS = BRASIL + sorted(z for z in zoneinfo.available_timezones() if "/" in z and z not in BRASIL and not z.startswith(("Etc/", "posix", "right", "SystemV")))


def icone(nome, dica, fn):
    b = Gtk.Button(icon_name=nome, tooltip_text=dica, valign=Gtk.Align.CENTER, css_classes=["flat"])
    b.connect("clicked", lambda *_: fn())
    return b


class Editar:
    def editar(self):
        self.caixa_editar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.montar_editar()
        return self.caixa_editar

    def montar_editar(self):
        if (velho := self.caixa_editar.get_first_child()):
            self.caixa_editar.remove(velho)
        cx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        self.caixa_editar.append(cx)

        g = Adw.PreferencesGroup(title="Receita", description="Guarde as escolhas de Montar e Editar com um nome, para ter mais de uma ISO")
        nomes = list(m.perfis())
        r = Adw.EntryRow(title="Guardar as escolhas de agora como…", show_apply_button=True)
        r.connect("apply", lambda w: self.guardar_receita(w.get_text()))
        g.add(r)
        for n in nomes:
            a = Adw.ActionRow(title=GLib.markup_escape_text(n), subtitle="Clique para usar", activatable=True)
            a.connect("activated", lambda _r, n=n: self.usar_receita(m.perfis()[n]))
            a.add_suffix(icone("user-trash-symbolic", "Apagar esta receita", lambda n=n: (m.apagar_perfil(n), self.montar_editar())))
            g.add(a)
        cx.append(g)

        g = Adw.PreferencesGroup(title="Identidade")
        r = Adw.EntryRow(title="Nome da edição", text=self.e["edicao"], show_apply_button=True)
        r.connect("apply", self.mudar_edicao)
        g.add(r)
        self.l_nome = Adw.ActionRow(title="Como aparece", css_classes=["property"])
        g.add(self.l_nome)
        cx.append(g)
        self.mostrar_nome()

        g = Adw.PreferencesGroup(title="Papel de parede", description="O do desktop, da tela de bloqueio e da ISO ao abrir. A pessoa troca depois, se quiser")
        self.previa = Gtk.Picture(height_request=210, content_fit=Gtk.ContentFit.COVER, css_classes=["card"], overflow=Gtk.Overflow.HIDDEN, margin_bottom=10)
        g.add(self.previa)
        self.l_papel = Adw.ActionRow()
        self.l_papel.add_suffix(icone("document-open-symbolic", "Escolher uma imagem", self.escolher_papel))
        self.b_papel = icone("edit-undo-symbolic", "Voltar ao do Sidera", lambda: self.mudar_papel(""))
        self.l_papel.add_suffix(self.b_papel)
        g.add(self.l_papel)
        cx.append(g)
        self.mostrar_papel()

        g = Adw.PreferencesGroup(title="Região")
        chaves = list(m.TECLADOS)
        r = Adw.ComboRow(title="Teclado", subtitle="Na tela de boot, no login e no desktop", model=Gtk.StringList.new([t[0] for t in m.TECLADOS.values()]), selected=chaves.index(self.e["teclado"]))
        r.connect("notify::selected", lambda w, _p: self.guardar(teclado=chaves[w.get_selected()]))
        g.add(r)
        fusos = FUSOS if self.e["fuso"] in FUSOS else [self.e["fuso"], *FUSOS]
        r = Adw.ComboRow(title="Fuso horário", subtitle="O instalador sugere este", model=Gtk.StringList.new(fusos), enable_search=True, search_match_mode=Gtk.StringFilterMatchMode.SUBSTRING,
                         expression=Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"), selected=fusos.index(self.e["fuso"]))
        r.connect("notify::selected", lambda w, _p: self.guardar(fuso=fusos[w.get_selected()]))
        g.add(r)
        cx.append(g)

        g = Adw.PreferencesGroup(title="Arquivos seus", description="O conteúdo da pasta entra na ISO. Quem baixar consegue ler: nada de senhas")
        self.l_pastas = {}
        for chave, titulo, dica in (("pasta_pessoa", "Para a pasta pessoal", "Vai para cada conta criada no Sidera"), ("pasta_sistema", "Para o sistema", "A pasta imita a raiz: etc, usr, opt, srv, var")):
            r = Adw.ActionRow(title=titulo, subtitle_selectable=False)
            r.add_suffix(icone("folder-open-symbolic", "Escolher a pasta", lambda c=chave: self.escolher_pasta(c)))
            r.tirar = icone("user-trash-symbolic", "Não usar", lambda c=chave: self.mudar_pasta(c, ""))
            r.add_suffix(r.tirar)
            r.dica = dica
            self.l_pastas[chave] = r
            g.add(r)
        cx.append(g)
        self.mostrar_pastas()

        g = Adw.PreferencesGroup(title="Comandos no fim", description="Rodam dentro da imagem, como administrador, depois de tudo instalado. Se um falhar, a geração para")
        self.texto = Gtk.TextView(monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False)
        self.texto.get_buffer().set_text(self.e["comandos"])
        self.espera = 0
        self.texto.get_buffer().connect("changed", self.mudar_comandos)
        g.add(Gtk.ScrolledWindow(child=self.texto, min_content_height=110, css_classes=["comandos"]))
        self.l_comandos = Gtk.Label(xalign=0, wrap=True, css_classes=["error"], visible=False, margin_top=6)
        g.add(self.l_comandos)
        cx.append(g)

        g = Adw.PreferencesGroup()
        r = Adw.ActionRow(title="Abrir os arquivos da receita", subtitle="Para o que não está aqui: lista de pacotes, peças e configuração da imagem", activatable=True)
        r.add_suffix(Gtk.Image(icon_name="folder-open-symbolic"))
        r.connect("activated", lambda *_: Gtk.FileLauncher.new(Gio.File.new_for_path(str(m.RAIZ / "receita"))).launch(self, None, None))
        g.add(r)
        cx.append(g)

    # ---- receitas
    def guardar_receita(self, nome):
        try:
            m.guardar_perfil(nome, self.e)
        except ValueError as ex:
            return self.aviso(str(ex))
        self.aviso("Receita guardada")
        GLib.idle_add(lambda: self.montar_editar() and False)

    def usar_receita(self, e):
        """Troca todas as escolhas de uma vez. A nota desta versão fica."""
        antes = dict(self.e)
        self.aplicar(m.limpar(e) | {"nota": self.e["nota"]})
        t = Adw.Toast(title="Escolhas trocadas", button_label="Desfazer", timeout=8)
        t.connect("button-clicked", lambda *_: self.aplicar(antes))
        self.avisos.dismiss_all()
        self.avisos.add_toast(t)

    def aplicar(self, e):
        self.e = dict(e)
        m.guardar(self.e)
        self.mexendo = True
        for i, chave in self.chaves.items():
            chave.set_active(i not in self.e["desligadas"])
        self.mexendo = False
        self.r_compactar.set_selected(list(m.COMPACTAR).index(self.e["compactar"]))
        self.listar_mais()
        self.montar_editar()
        self.mostrar_destino()
        self.conferir()

    # ---- identidade e papel
    def mudar_edicao(self, w):
        try:
            nome = m.nome_edicao(w.get_text() or m.PADRAO["edicao"])
        except ValueError as ex:
            return self.aviso(str(ex))
        w.set_text(nome)
        self.guardar(edicao=nome)
        self.mostrar_nome()

    def mostrar_nome(self):
        self.l_nome.set_subtitle(GLib.markup_escape_text(f"Sidera {self.e['fedora']} ({self.e['edicao']}) · arquivo Sidera-{self.e['fedora']}-{m.sem_acento(self.e['edicao']).replace(' ', '-')}-gN.iso"))

    def escolher_papel(self):
        f = Gtk.FileFilter(name="Imagens")
        f.add_mime_type("image/*")
        d = Gtk.FileDialog(title="Escolher o papel de parede", default_filter=f)

        def fim(dlg, res):
            try:
                self.mudar_papel(dlg.open_finish(res).get_path())
            except GLib.Error:
                pass
        d.open(self, None, fim)

    def mudar_papel(self, arq):
        try:
            self.guardar(papel=m.conferir_papel(arq) if arq else "")
        except ValueError as ex:
            return self.aviso(str(ex))
        self.mostrar_papel()
        self.conferir()

    def mostrar_papel(self):
        a = self.e["papel"]
        self.previa.set_filename(a or str(m.SIDERA / "imagens/Wallpapers/sidera.png"))
        self.l_papel.set_title(GLib.markup_escape_text(Path(a).name) if a else "O do Sidera")
        self.l_papel.set_subtitle(GLib.markup_escape_text(str(Path(a).parent)) if a else "")
        self.b_papel.set_visible(bool(a))

    # ---- arquivos e comandos
    def escolher_pasta(self, chave):
        def fim(dlg, res):
            try:
                self.mudar_pasta(chave, dlg.select_folder_finish(res).get_path())
            except GLib.Error:
                pass
        Gtk.FileDialog(title="Escolher a pasta").select_folder(self, None, fim)

    def mudar_pasta(self, chave, pasta):
        if pasta and (erros := m.conferir_pasta(pasta, chave == "pasta_sistema")[0]):
            return self.aviso(erros[0])
        self.guardar(**{chave: pasta})
        self.mostrar_pastas()
        self.conferir()

    def mostrar_pastas(self):
        for chave, r in self.l_pastas.items():
            r.set_subtitle(GLib.markup_escape_text(self.e[chave] or r.dica))
            r.tirar.set_visible(bool(self.e[chave]))

    def mudar_comandos(self, b):
        t = b.get_text(b.get_start_iter(), b.get_end_iter(), False)
        self.guardar(comandos=t)
        if self.espera:
            GLib.source_remove(self.espera)

        def depois():
            self.espera = 0
            try:
                m.conferir_comandos(t)
                self.l_comandos.set_visible(False)
            except ValueError as ex:
                self.l_comandos.set_label(str(ex))
                self.l_comandos.set_visible(True)
            self.conferir()
            return False
        self.espera = GLib.timeout_add(900, depois)
