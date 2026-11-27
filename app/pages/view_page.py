"""Página de visualização: biblioteca de brainstorms salvos."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from app import config
from app.database import Entry
from app.pages.base_page import BasePage
from app.widgets import EntryView, format_date

_ALL_TAGS = "Todas as tags"
_ALL_KINDS = "Todos os tipos"


class ViewPage(BasePage):
    nav_label = "Biblioteca"

    def build(self) -> None:
        self._entries: dict[str, Entry] = {}
        self._kind_by_label = {spec["label"]: key for key, spec in config.KINDS.items()}

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self._build_filters()
        self._build_body()

    def _build_filters(self) -> None:
        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        ttk.Label(bar, text="Buscar:").pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        ttk.Entry(bar, textvariable=self.search_var, width=28).pack(
            side="left", padx=(4, 12)
        )

        self.tag_var = tk.StringVar(value=_ALL_TAGS)
        self.tag_combo = ttk.Combobox(
            bar, textvariable=self.tag_var, state="readonly", width=18
        )
        self.tag_combo.pack(side="left", padx=(0, 8))
        self.tag_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        self.kind_var = tk.StringVar(value=_ALL_KINDS)
        kind_combo = ttk.Combobox(
            bar,
            textvariable=self.kind_var,
            values=[_ALL_KINDS, *self._kind_by_label],
            state="readonly",
            width=16,
        )
        kind_combo.pack(side="left")
        kind_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        self.count_var = tk.StringVar()
        ttk.Label(bar, textvariable=self.count_var, foreground="#6b6b76").pack(
            side="right"
        )

    def _build_body(self) -> None:
        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.grid(row=1, column=0, sticky="nsew")

        left = ttk.Frame(paned)
        right = ttk.Frame(paned)
        paned.add(left, weight=2)
        paned.add(right, weight=3)

        columns = (
            ("title", "Título", 210, True),
            ("kind", "Tipo", 90, False),
            ("tags", "Tags", 130, False),
            ("date", "Criado em", 115, False),
        )
        self.tree = ttk.Treeview(
            left, columns=[c[0] for c in columns], show="headings", selectmode="browse"
        )
        for key, label, width, stretch in columns:
            self.tree.heading(key, text=label)
            self.tree.column(key, width=width, anchor="w", stretch=stretch)
        tree_scroll = ttk.Scrollbar(left, command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._on_select())

        right.rowconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)
        self.detail = EntryView(right)
        self.detail.grid(row=0, column=0, sticky="nsew", padx=(12, 0))
        self.delete_btn = ttk.Button(
            right, text="Excluir item", command=self._on_delete
        )
        self.delete_btn.grid(row=1, column=0, sticky="e", padx=(12, 0), pady=(8, 0))

    def on_show(self) -> None:
        self._reload_tag_options()
        self.refresh()

    def _reload_tag_options(self) -> None:
        tags = self.db.list_tags()
        self.tag_combo.configure(values=[_ALL_TAGS, *tags])
        if self.tag_var.get() not in (_ALL_TAGS, *tags):
            self.tag_var.set(_ALL_TAGS)

    def _tag_filter(self) -> str | None:
        value = self.tag_var.get()
        return None if value == _ALL_TAGS else value

    def _kind_filter(self) -> str | None:
        return self._kind_by_label.get(self.kind_var.get())

    def _selected_id(self) -> str | None:
        selection = self.tree.selection()
        return selection[0] if selection else None

    def refresh(self) -> None:
        selected = self._selected_id()
        entries = self.db.list_entries(
            search=self.search_var.get().strip(),
            tag=self._tag_filter(),
            kind=self._kind_filter(),
        )
        self._entries = {str(entry.id): entry for entry in entries}

        self.tree.delete(*self.tree.get_children())
        for entry in entries:
            self.tree.insert(
                "",
                "end",
                iid=str(entry.id),
                values=(
                    entry.title,
                    config.kind_label(entry.kind),
                    ", ".join(entry.tags),
                    format_date(entry.created_at),
                ),
            )
        self.count_var.set(f"{len(entries)} item(ns)")

        if selected in self._entries:
            self.tree.selection_set(selected)
        else:
            self.detail.clear("Selecione um item para ver os detalhes.")
            self.delete_btn.state(["disabled"])

    def _on_select(self) -> None:
        entry_id = self._selected_id()
        if entry_id is None or entry_id not in self._entries:
            return
        self.detail.show(self._entries[entry_id])
        self.delete_btn.state(["!disabled"])

    def _on_delete(self) -> None:
        entry_id = self._selected_id()
        if entry_id is None:
            return
        entry = self._entries[entry_id]
        if messagebox.askyesno(
            "Excluir item", f"Excluir “{entry.title}”?\nIsso não pode ser desfeito."
        ):
            self.db.delete_entry(entry.id)
            self.refresh()
