"""Classe mãe de todas as páginas."""

from __future__ import annotations

from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import tkinter as tk

    from app.database import Database
    from app.llm import LocalLLM
    from app.root import Root


class BasePage(ttk.Frame):
    """Contrato das páginas.

    Subclasses implementam `build()` (monta os widgets) e, opcionalmente,
    `on_show()` / `on_hide()`, chamados pelo `Root` ao trocar de página.
    """

    #: Texto do botão de navegação exibido pelo Root.
    nav_label: str = "Página"

    def __init__(self, parent: tk.Misc, controller: Root) -> None:
        super().__init__(parent, padding=16)
        self.controller = controller
        self.build()

    def build(self) -> None:
        raise NotImplementedError

    def on_show(self) -> None:
        """Chamado toda vez que a página se torna visível."""

    def on_hide(self) -> None:
        """Chamado quando outra página assume o lugar desta."""

    # Atalhos para os serviços compartilhados mantidos pelo Root.
    @property
    def db(self) -> Database:
        return self.controller.db

    @property
    def llm(self) -> LocalLLM:
        return self.controller.llm

    def navigate(self, page_name: str) -> None:
        self.controller.show_page(page_name)
