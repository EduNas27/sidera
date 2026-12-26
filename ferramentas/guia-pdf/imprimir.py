#!/usr/bin/env python3
"""Imprime um HTML local em PDF A4 pelo WebKitGTK 6 (sem diálogo).

Uso: imprimir.py entrada.html saida.pdf [LARGURAxALTURA em mm]   (sem medida: A4)"""
import sys
from pathlib import Path

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("WebKit", "6.0")
from gi.repository import GLib, Gtk, WebKit  # noqa: E402

entrada, saida = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
medida = [float(n) for n in sys.argv[3].split("x")] if len(sys.argv) > 3 else None
app = Gtk.Application(application_id="local.sidera.Pdf")


def ativar(app):
    win = Gtk.ApplicationWindow(application=app, default_width=900, default_height=1200)
    view = WebKit.WebView()
    s = view.get_settings()
    s.set_property("print-backgrounds", True)
    s.set_property("allow-file-access-from-file-urls", True)
    win.set_child(view)
    win.present()

    def carregado(v, ev):
        if ev != WebKit.LoadEvent.FINISHED:
            return
        def imprimir():
            ps = Gtk.PrintSettings()
            ps.set(Gtk.PRINT_SETTINGS_OUTPUT_URI, saida.as_uri())
            ps.set(Gtk.PRINT_SETTINGS_OUTPUT_FILE_FORMAT, "pdf")
            ps.set_printer("Print to File")
            setup = Gtk.PageSetup()
            setup.set_paper_size(Gtk.PaperSize.new_custom("slide", "slide", *medida, Gtk.Unit.MM) if medida
                                 else Gtk.PaperSize.new(Gtk.PAPER_NAME_A4))
            for lado in ("top", "bottom", "left", "right"):
                getattr(setup, f"set_{lado}_margin")(0, Gtk.Unit.MM)
            op = WebKit.PrintOperation.new(v)
            op.set_print_settings(ps)
            op.set_page_setup(setup)
            op.connect("finished", lambda *_: GLib.timeout_add(500, app.quit))
            op.connect("failed", lambda _o, e: (print("falhou:", e), app.quit()))
            op.print_()
            return False
        GLib.timeout_add(1500, imprimir)   # fontes e imagens

    view.connect("load-changed", carregado)
    view.load_uri(entrada.as_uri())


app.connect("activate", ativar)
app.run([])
if not saida.exists():
    sys.exit(f"não gerou {saida}")
print(saida)
