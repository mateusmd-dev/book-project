"""Widgets reutilizáveis entre as páginas."""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from tkinter import font as tkfont
from tkinter import ttk

from app import config
from app.database import Entry


def format_date(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return iso


def ordered_concept(entry: Entry) -> list[tuple[str, str]]:
    """Seções do conceito como (rótulo, texto), na ordem definida em config."""
    known = config.KINDS.get(entry.kind, {}).get("sections", [])
    result: list[tuple[str, str]] = []
    seen: set[str] = set()
    for key, label, _hint in known:
        seen.add(key)
        if entry.concept.get(key):
            result.append((label, entry.concept[key]))
    for key, text in entry.concept.items():  # chaves extras (config alterada depois)
        if key not in seen and text:
            result.append((key.replace("_", " ").capitalize(), text))
    return result


class EntryView(ttk.Frame):
    """Exibe (somente leitura) um brainstorm: título, tags e conceito."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self._fonts = self._make_fonts()

        self.text = tk.Text(
            self,
            wrap="word",
            state="disabled",
            relief="flat",
            highlightthickness=1,
            highlightbackground="#c9c9d1",
            padx=12,
            pady=10,
            cursor="arrow",
            width=40,
            height=10,
        )
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=scrollbar.set)
        self.text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self._configure_tags()

    # ---------------------------------------------------------------- API
    def clear(self, message: str = "") -> None:
        self._set_content(lambda insert: insert(message, "muted"))

    def show(self, entry: Entry) -> None:
        def render(insert) -> None:
            insert(entry.title + "\n", "title")
            insert(f"{config.kind_label(entry.kind)} · {format_date(entry.created_at)}\n", "meta")
            if entry.tags:
                for tag in entry.tags:
                    insert(f" {tag} ", "chip")
                    insert("  ", "body")
                insert("\n", "body")
            for label, text in ordered_concept(entry):
                insert(label + "\n", "heading")
                insert(text + "\n", "body")
            insert("Descrição original\n", "heading")
            insert(entry.raw_text + "\n", "muted")

        self._set_content(render)

    # ---------------------------------------------------------- internos
    def _set_content(self, render) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        render(lambda content, tag: self.text.insert("end", content, tag))
        self.text.configure(state="disabled")
        self.text.yview_moveto(0)

    @staticmethod
    def _make_fonts() -> dict[str, tkfont.Font]:
        base = tkfont.nametofont("TkDefaultFont")
        size = abs(int(base.cget("size"))) or 10

        def variant(**options) -> tkfont.Font:
            font = base.copy()
            font.configure(**options)
            return font

        return {
            "title": variant(size=size + 7, weight="bold"),
            "heading": variant(size=size + 1, weight="bold"),
            "meta": variant(size=max(size - 1, 8)),
            "body": variant(size=size + 1),
        }

    def _configure_tags(self) -> None:
        fonts, text = self._fonts, self.text
        text.tag_configure("title", font=fonts["title"], spacing3=4)
        text.tag_configure("meta", font=fonts["meta"], foreground="#6b6b76", spacing3=8)
        text.tag_configure("chip", font=fonts["meta"], background="#e6e8f0", foreground="#2f3350")
        text.tag_configure("heading", font=fonts["heading"], foreground="#2f3350", spacing1=10)
        text.tag_configure("body", font=fonts["body"], spacing3=2)
        text.tag_configure("muted", font=fonts["body"], foreground="#8a8a94")
