# Book-Project

App desktop (Tkinter) que transforma um rascunho curto de personagem, lugar ou
cena em **título + conceito estruturado + tags**, usando uma LLM local (GGUF).
Os resultados ficam em SQLite e são consultados na página "Biblioteca".

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python main.py
```

No Linux, o Tkinter pode exigir `sudo apt install python3-tk`.

## Uso

1. Na página **Novo brainstorm**, cadastre as tags permitidas (painel à
   direita). A LLM só pode escolher entre elas.
2. Escolha o tipo, escreva o rascunho e clique em **Gerar e salvar** (ou
   Ctrl+Enter).
3. Em **Biblioteca**, busque, filtre por tag/tipo, veja os detalhes ou exclua
   itens.

## Estrutura

```
main.py                  # ponto de entrada
app/
  root.py                # Root: janela, serviços (db, llm) e navegação
  pages/base_page.py     # BasePage: classe mãe (build / on_show / on_hide)
  pages/input_page.py    # entrada + gerenciamento de tags
  pages/view_page.py     # biblioteca
  widgets.py             # EntryView (exibição de um item)
  llm.py                 # LocalLLM: carrega o GGUF, gera JSON restrito por schema
  database.py            # Database: SQLite (tags, entries, entry_tags)
  config.py              # caminhos, parâmetros da LLM, tipos e campos
models/                  # coloque o .gguf aqui
data/                    # criado automaticamente (brainstorms.db)
```

Para criar uma nova página: herde de `BasePage`, implemente `build()` e registre
em `Root.PAGES`.

## Configuração (variáveis de ambiente)

| Variável | Padrão | Função |
|---|---|---|
| `BRAINSTORM_MODEL` | primeiro `.gguf` | nome do arquivo em `./models/` |
| `BRAINSTORM_N_CTX` | `4096` | tamanho do contexto |
| `BRAINSTORM_GPU_LAYERS` | `0` | camadas na GPU (`-1` = todas; requer build com GPU) |
| `BRAINSTORM_TEMPERATURE` | `0.7` | criatividade |
| `BRAINSTORM_MAX_TOKENS` | `1024` | limite da resposta |

Os campos de cada tipo (personagem, lugar, cena) e o máximo de tags por item
ficam em `app/config.py`.
