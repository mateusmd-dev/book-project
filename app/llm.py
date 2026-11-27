"""Integração com a LLM local (arquivo GGUF via llama-cpp-python).

A saída é restringida por um JSON Schema (gramática), o que garante um JSON
válido e que as tags escolhidas pertencem à lista definida pelo usuário.
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app import config


class LLMError(RuntimeError):
    """Erro amigável para ser exibido ao usuário."""


@dataclass
class Brainstorm:
    title: str
    concept: dict[str, str]
    tags: list[str]


def build_schema(kind: str, allowed_tags: list[str]) -> dict[str, Any]:
    """JSON Schema da resposta: título, conceito estruturado e tags permitidas."""
    sections = config.KINDS[kind]["sections"]
    return {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "concept": {
                "type": "object",
                "properties": {
                    key: {"type": "string"} for key, _label, _hint in sections
                },
                "required": [key for key, _label, _hint in sections],
            },
            "tags": {
                "type": "array",
                "items": {"type": "string", "enum": allowed_tags},
                "minItems": 1,
                "maxItems": max(1, min(config.MAX_TAGS_PER_ENTRY, len(allowed_tags))),
            },
        },
        "required": ["title", "concept", "tags"],
    }


def build_messages(
    description: str, kind: str, allowed_tags: list[str]
) -> list[dict[str, str]]:
    spec = config.KINDS[kind]
    fields = "\n".join(f'  - "{key}": {hint}' for key, _label, hint in spec["sections"])
    tags = ", ".join(f'"{tag}"' for tag in allowed_tags)
    system = (
        "Você é um assistente de escrita criativa que organiza brainstorms de livros.\n"
        f"O autor descreverá brevemente {spec['noun']}. "
        "Responda SOMENTE com um objeto JSON contendo:\n"
        '- "title": um título curto e evocativo (até 8 palavras);\n'
        '- "concept": um objeto com os campos abaixo, cada um com 1 a 3 frases:\n'
        f"{fields}\n"
        f'- "tags": de 1 a {config.MAX_TAGS_PER_ENTRY} tags, escolhidas exclusivamente entre: {tags}.\n'
        "Regras: escreva no mesmo idioma da descrição; seja fiel ao texto do autor e "
        "nunca o contradiga; onde a descrição for omissa, sugira ideias coerentes com ela."
    )
    user = f"Tipo: {spec['label']}\nDescrição:\n{description.strip()}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def parse_response(content: str, kind: str, allowed_tags: list[str]) -> Brainstorm:
    """Valida o JSON devolvido pelo modelo e o converte em `Brainstorm`."""
    try:
        data = json.loads(content)
    except (TypeError, ValueError) as exc:
        raise LLMError(
            "O modelo devolveu uma resposta que não é um JSON válido."
        ) from exc
    if not isinstance(data, dict):
        raise LLMError("O modelo devolveu uma resposta em formato inesperado.")

    title = str(data.get("title", "")).strip()
    if not title:
        raise LLMError("O modelo não gerou um título.")

    raw_concept = data.get("concept")
    if not isinstance(raw_concept, dict):
        raise LLMError("O modelo não gerou o conceito estruturado.")
    sections = config.KINDS[kind]["sections"]
    concept = {
        key: str(raw_concept.get(key, "")).strip() for key, _label, _hint in sections
    }

    canonical = {tag.casefold(): tag for tag in allowed_tags}
    raw_tags = data.get("tags")
    tags: list[str] = []
    for raw in raw_tags if isinstance(raw_tags, list) else []:
        name = canonical.get(str(raw).casefold())
        if name and name not in tags:
            tags.append(name)
    if not tags:
        raise LLMError("O modelo não escolheu nenhuma tag válida.")

    return Brainstorm(title=title, concept=concept, tags=tags)


class LocalLLM:
    """Carrega o GGUF sob demanda e gera os brainstorms."""

    def __init__(self, models_dir: Path = config.MODELS_DIR) -> None:
        self._models_dir = Path(models_dir)
        self._llm: Any = None
        self._lock = threading.Lock()  # o llama.cpp não é thread-safe

    @property
    def is_loaded(self) -> bool:
        return self._llm is not None

    def find_model(self) -> Path | None:
        """Localiza o arquivo .gguf em ./models/."""
        if config.MODEL_FILENAME:
            candidate = self._models_dir / config.MODEL_FILENAME
            return candidate if candidate.is_file() else None
        models = sorted(self._models_dir.glob("*.gguf"))
        return models[0] if models else None

    def generate(
        self, description: str, kind: str, allowed_tags: list[str]
    ) -> Brainstorm:
        """Converte o rascunho em título, conceito estruturado e tags.

        Bloqueante: chame a partir de uma thread de trabalho, nunca da thread da UI.
        """
        if kind not in config.KINDS:
            raise LLMError(f"Tipo de brainstorm desconhecido: {kind!r}.")
        if not allowed_tags:
            raise LLMError("Cadastre ao menos uma tag antes de gerar.")

        messages = build_messages(description, kind, allowed_tags)
        schema = build_schema(kind, allowed_tags)

        with self._lock:
            llm = self._load()
            response = llm.create_chat_completion(
                messages=messages,
                response_format={"type": "json_object", "schema": schema},
                temperature=config.TEMPERATURE,
                max_tokens=config.MAX_TOKENS,
            )

        choice = response["choices"][0]
        if choice.get("finish_reason") == "length":
            raise LLMError(
                "A resposta foi cortada por limite de tokens. "
                "Aumente BRAINSTORM_MAX_TOKENS ou encurte a descrição."
            )
        return parse_response(choice["message"]["content"], kind, allowed_tags)

    def _load(self) -> Any:
        if self._llm is not None:
            return self._llm

        path = self.find_model()
        if path is None:
            raise LLMError(f"Nenhum arquivo .gguf encontrado em {self._models_dir}.")
        try:
            from llama_cpp import Llama  # import tardio: o app abre mesmo sem a lib
        except ImportError as exc:
            raise LLMError(
                "A biblioteca 'llama-cpp-python' não está instalada "
                "(pip install llama-cpp-python)."
            ) from exc

        try:
            self._llm = Llama(
                model_path=str(path),
                n_ctx=config.N_CTX,
                n_gpu_layers=config.N_GPU_LAYERS,
                verbose=False,
            )
        except Exception as exc:  # erros do llama.cpp variam bastante
            raise LLMError(f"Falha ao carregar o modelo {path.name}: {exc}") from exc
        return self._llm
