"""Configurações globais do aplicativo."""

from __future__ import annotations

import os
from pathlib import Path

APP_TITLE = "Brainstorm de Livros"

# Caminhos
ROOT_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT_DIR / "models"
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "brainstorms.db"

# LLM local
# Nome do .gguf a usar. Se vazio, usa o primeiro .gguf (ordem alfabética).
MODEL_FILENAME = os.getenv("BRAINSTORM_MODEL") or None
N_CTX = int(os.getenv("BRAINSTORM_N_CTX", "4096"))

# 0 = só CPU; -1 = joga todas as camadas na GPU (requer build com GPU).
N_GPU_LAYERS = int(os.getenv("BRAINSTORM_GPU_LAYERS", "0"))
TEMPERATURE = float(os.getenv("BRAINSTORM_TEMPERATURE", "0.7"))
MAX_TOKENS = int(os.getenv("BRAINSTORM_MAX_TOKENS", "1024"))

# Tags
MAX_TAGS_PER_ENTRY = 3
MAX_TAG_LENGTH = 30

# Tipos de brainstorm e seus campos estruturados
# Cada seção: (chave_no_json, rótulo_na_interface, instrução_para_a_LLM)
KINDS: dict[str, dict] = {
    "personagem": {
        "label": "Personagem",
        "noun": "um personagem",
        "sections": [
            ("resumo", "Resumo", "quem é o personagem, em uma ou duas frases"),
            ("aparencia", "Aparência", "traços físicos e estilo marcantes"),
            ("personalidade", "Personalidade", "temperamento, qualidades e falhas"),
            ("motivacao", "Motivação", "o que deseja e por quê"),
            ("conflito", "Conflito", "o principal obstáculo, interno ou externo"),
        ],
    },
    "lugar": {
        "label": "Lugar",
        "noun": "um lugar",
        "sections": [
            ("resumo", "Resumo", "o que é o lugar, em uma ou duas frases"),
            ("atmosfera", "Atmosfera", "clima, sons, cheiros e sensações"),
            ("caracteristicas", "Características", "aspectos físicos e geografia"),
            ("historia", "História", "passado relevante do lugar"),
            (
                "potencial_narrativo",
                "Potencial narrativo",
                "que tipos de cena ou conflito o lugar permite",
            ),
        ],
    },
    "cena": {
        "label": "Cena",
        "noun": "uma cena",
        "sections": [
            ("resumo", "Resumo", "o que acontece, em uma ou duas frases"),
            ("cenario", "Cenário", "onde e quando a cena se passa"),
            ("personagens", "Personagens", "quem participa e o que cada um quer"),
            ("conflito", "Conflito", "a tensão central da cena"),
            ("desfecho", "Desfecho", "como termina ou que gancho deixa"),
        ],
    },
}


def kind_label(kind: str) -> str:
    """Rótulo amigável de um tipo (ou o próprio valor se for desconhecido)."""
    return KINDS.get(kind, {}).get("label", kind)


def ensure_dirs() -> None:
    """Cria as pastas de dados e de modelos, se ainda não existirem."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
