"""Página de entrada: escreve o rascunho, gera o brainstorm e gerencia as tags."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from app import config
from app.pages.base_page import BasePage
from app.widgets import EntryView

_POLL_MS = 100


class InputPage(BasePage):
    nav_label = "Novo brainstorm"

    def build(self) -> None:
        self._busy = False
        self._results: queue.Queue = queue.Queue()
        self._kind_by_label = {spec["label"]: key for key, spec in config.KINDS.items()}

        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=1, minsize=240)
        self.rowconfigure(0, weight=1)

        self._build_main_column()
        self._build_tags_column()

    def _build_main_column(self) -> None:
        col = ttk.Frame(self)
        col.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        col.columnconfigure(0, weight=1)
        col.rowconfigure(4, weight=1)

        header = ttk.Frame(col)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(header, text="Descreva sua ideia").pack(side="left")
        self.kind_var = tk.StringVar(value=next(iter(self._kind_by_label)))
        ttk.Combobox(
            header,
            textvariable=self.kind_var,
            values=list(self._kind_by_label),
            state="readonly",
            width=14,
        ).pack(side="right")

        box = ttk.Frame(col)
        box.grid(row=1, column=0, sticky="ew")
        box.columnconfigure(0, weight=1)
        self.input_text = tk.Text(box, height=7, wrap="word", padx=8, pady=6, undo=True)
        scroll = ttk.Scrollbar(box, command=self.input_text.yview)
        self.input_text.configure(yscrollcommand=scroll.set)
        self.input_text.grid(row=0, column=0, sticky="ew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.input_text.bind("<Control-Return>", self._on_ctrl_enter)

        actions = ttk.Frame(col)
        actions.grid(row=2, column=0, sticky="ew", pady=8)
        self.generate_btn = ttk.Button(
            actions, text="Gerar e salvar (Ctrl+Enter)", command=self._on_generate
        )
        self.generate_btn.pack(side="left")
        ttk.Button(actions, text="Limpar", command=self._clear_input).pack(
            side="left", padx=8
        )
        self.progress = ttk.Progressbar(actions, mode="indeterminate", length=120)
        self.progress.pack(side="right")

        self.status_var = tk.StringVar()
        ttk.Label(col, textvariable=self.status_var, foreground="#6b6b76").grid(
            row=3, column=0, sticky="w", pady=(0, 6)
        )

        self.preview = EntryView(col)
        self.preview.grid(row=4, column=0, sticky="nsew")
        self.preview.clear("O resultado aparecerá aqui.")

    def _build_tags_column(self) -> None:
        frame = ttk.LabelFrame(self, text="Tags permitidas", padding=10)
        frame.grid(row=0, column=1, sticky="nsew")

        ttk.Label(
            frame,
            text="A IA só poderá usar estas tags.",
            wraplength=210,
            foreground="#6b6b76",
        ).pack(anchor="w", pady=(0, 8))

        row = ttk.Frame(frame)
        row.pack(fill="x")
        self.tag_var = tk.StringVar()
        entry = ttk.Entry(row, textvariable=self.tag_var)
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda _e: self._add_tag())
        ttk.Button(row, text="Adicionar", command=self._add_tag).pack(
            side="left", padx=(6, 0)
        )

        list_frame = ttk.Frame(frame)
        list_frame.pack(fill="both", expand=True, pady=8)
        self.tag_list = tk.Listbox(
            list_frame, exportselection=False, activestyle="none"
        )
        list_scroll = ttk.Scrollbar(list_frame, command=self.tag_list.yview)
        self.tag_list.configure(yscrollcommand=list_scroll.set)
        self.tag_list.pack(side="left", fill="both", expand=True)
        list_scroll.pack(side="right", fill="y")

        ttk.Button(frame, text="Remover selecionada", command=self._remove_tag).pack(
            fill="x"
        )

    def on_show(self) -> None:
        self._refresh_tags()
        self.input_text.focus_set()

    def _refresh_tags(self) -> None:
        self.tag_list.delete(0, "end")
        for name in self.db.list_tags():
            self.tag_list.insert("end", name)

    def _add_tag(self) -> None:
        name = " ".join(self.tag_var.get().split())[: config.MAX_TAG_LENGTH]
        if not name:
            return
        if not self.db.add_tag(name):
            messagebox.showinfo("Tag existente", f"A tag “{name}” já existe.")
            return
        self.tag_var.set("")
        self._refresh_tags()

    def _remove_tag(self) -> None:
        selection = self.tag_list.curselection()
        if not selection:
            return
        name = self.tag_list.get(selection[0])
        if messagebox.askyesno(
            "Remover tag",
            f"Remover a tag “{name}”?\nEla também será retirada dos itens já salvos.",
        ):
            self.db.delete_tag(name)
            self._refresh_tags()

    def _on_ctrl_enter(self, _event: tk.Event) -> str:
        self._on_generate()
        return "break"

    def _clear_input(self) -> None:
        self.input_text.delete("1.0", "end")
        self.input_text.focus_set()

    def _selected_kind(self) -> str:
        return self._kind_by_label[self.kind_var.get()]

    def _on_generate(self) -> None:
        if self._busy:
            return
        description = self.input_text.get("1.0", "end").strip()
        if not description:
            messagebox.showwarning(
                "Descrição vazia", "Escreva uma breve descrição primeiro."
            )
            return
        tags = self.db.list_tags()
        if not tags:
            messagebox.showwarning(
                "Sem tags", "Cadastre ao menos uma tag permitida (painel à direita)."
            )
            return
        if self.llm.find_model() is None:
            messagebox.showerror(
                "Modelo não encontrado",
                f"Coloque um arquivo .gguf em:\n{config.MODELS_DIR}",
            )
            return

        kind = self._selected_kind()
        self._set_busy(
            True,
            "Gerando…"
            if self.llm.is_loaded
            else "Carregando o modelo (pode demorar na 1ª vez)…",
        )
        threading.Thread(
            target=self._worker, args=(description, kind, tags), daemon=True
        ).start()
        self.after(_POLL_MS, self._poll)

    def _worker(self, description: str, kind: str, tags: list[str]) -> None:
        """Roda fora da thread da UI. Só se comunica via fila."""
        try:
            result = self.llm.generate(description, kind, tags)
        except Exception as exc:  # qualquer falha vira mensagem para o usuário
            self._results.put((False, exc, description, kind))
        else:
            self._results.put((True, result, description, kind))

    def _poll(self) -> None:
        try:
            ok, payload, description, kind = self._results.get_nowait()
        except queue.Empty:
            self.after(_POLL_MS, self._poll)
            return

        self._set_busy(False)
        if not ok:
            self.status_var.set("Falha ao gerar.")
            messagebox.showerror("Erro ao gerar", str(payload))
            return

        entry_id = self.db.add_entry(
            kind, description, payload.title, payload.concept, payload.tags
        )
        entry = self.db.get_entry(entry_id)
        self.preview.show(entry)
        self.status_var.set(f"Salvo na biblioteca (#{entry_id}).")
        self._clear_input()

    def _set_busy(self, busy: bool, message: str = "") -> None:
        self._busy = busy
        self.generate_btn.state(["disabled"] if busy else ["!disabled"])
        if busy:
            self.progress.start(12)
        else:
            self.progress.stop()
        if message:
            self.status_var.set(message)
