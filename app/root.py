"""Controlador Root: janela principal, serviços compartilhados e navegação."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from app import config
from app.database import Database
from app.llm import LocalLLM
from app.pages import BasePage, InputPage, ViewPage


class Root(tk.Tk):
    """Janela principal. Cria as páginas uma vez e alterna entre elas."""

    #: nome -> classe da página. A ordem define a ordem dos botões de navegação.
    PAGES: dict[str, type[BasePage]] = {"input": InputPage, "view": ViewPage}
    START_PAGE = "input"

    def __init__(self, db: Database | None = None, llm: LocalLLM | None = None) -> None:
        super().__init__()
        config.ensure_dirs()

        # Serviços compartilhados (acessados pelas páginas via `controller`).
        self.db = db or Database(config.DB_PATH)
        self.llm = llm or LocalLLM()

        self.title(config.APP_TITLE)
        self.geometry("1100x720")
        self.minsize(900, 560)

        self._nav_buttons: dict[str, ttk.Button] = {}
        self._build_nav()

        container = ttk.Frame(self)
        container.pack(fill="both", expand=True)
        container.rowconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)

        self.pages: dict[str, BasePage] = {}
        for name, page_cls in self.PAGES.items():
            page = page_cls(container, self)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[name] = page

        self.current_page: str | None = None
        self.show_page(self.START_PAGE)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_nav(self) -> None:
        nav = ttk.Frame(self, padding=(16, 10))
        nav.pack(fill="x")
        for name, page_cls in self.PAGES.items():
            button = ttk.Button(
                nav, text=page_cls.nav_label, command=lambda n=name: self.show_page(n)
            )
            button.pack(side="left", padx=(0, 8))
            self._nav_buttons[name] = button
        ttk.Separator(self, orient="horizontal").pack(fill="x")

    def show_page(self, name: str) -> None:
        """Traz a página `name` para frente, avisando a anterior e a nova."""
        if name not in self.pages:
            raise KeyError(f"Página desconhecida: {name!r}")
        if self.current_page is not None:
            self.pages[self.current_page].on_hide()

        page = self.pages[name]
        page.tkraise()
        self.current_page = name
        for button_name, button in self._nav_buttons.items():
            button.state(["disabled"] if button_name == name else ["!disabled"])
        page.on_show()

    def _on_close(self) -> None:
        self.db.close()
        self.destroy()
