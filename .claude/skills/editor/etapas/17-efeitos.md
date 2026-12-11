# 17 · Efeitos sobre o ator

> **O gosto está no guia do criador** (`guias/odonto.md`, "Efeitos sobre o ator"). Aqui fica só o como.

Palavra gigante atrás da cabeça, lista que vai marcando, fita no peito, a luz apagando em volta: presos às palavras, em
`projetos/<slug>/efeitos.json`. Valem sozinhos ou no mesmo vídeo da Colagem (`16-colagem.md`).

## O pacote (fora do repositório)

Quem desenha é o `claude-video-effects` (github.com/Vibha-Ramprakash/claude-video-effects, licença PolyForm Shield:
usar nos vídeos pode; revender ou copiar para um produto não). **Não copie o código dele para este repositório** nem o
instale em `~/.claude/skills`. Fica em `~/claude-video-effects-teste` (outro lugar: a variável `EFEITOS_DIR`).

Máquina nova: peça o sim antes de baixar (uns 6 MB, mais ~350 MB de bibliotecas), leia `scripts/` e então, na pasta:
`uv venv -p 3.12 .venv` e `uv pip install -p .venv/Scripts/python.exe -r requirements.txt` (no Mac, `.venv/bin/python`).

Testado no commit `8db3d94`, com ajustes feitos **só na cópia local** (num commit lá dentro): verde da marca no lugar do
amarelo e do laranja, "de" no lugar de "of" na lista e a opção `tam` (tamanho da lista). Numa cópia nova, refaça-os em
`scripts/fx.py` (`TAPE` e `fx_todo`).

## A ordem

`tratar` → voz (já limpa pelo preparo; `voz_limpa` só no plano B) → direção → `render` → `colagem` (se houver) → **`efeitos`** → `render`. O `colagem.py`
reescreve os `flashes`: rodou de novo, rode o `efeitos.py` também. O `tratar.py` tira os efeitos do vídeo: rode de novo
depois. `--quadro <n> <s>` mostra um quadro antes de aplicar; `--desfazer` volta atrás. Uns 3 min por rodada num bruto
de 3 min.

## O `efeitos.json`

```json
{"efeitos": [
 {"efeito": "backdrop-word", "ini": "w00209", "fim": "w00211", "texto": "PRIMEIRO"},
 {"efeito": "todo", "ini": "w00221", "fim": "w00226", "texto": "salve|tire dúvidas", "marcas": ["w00222", "w00224"],
  "opcoes": {"title": "Antes de decidir", "tam": 1.6}, "som": "ui-pop-02"},
 {"efeito": "spotlight", "ini": "w00227", "fim": "w00230", "texto": "AVALIAÇÃO", "sobra": 0.5, "opcoes": {"font": "bold"}}
]}
```

- `ini` e `fim`: ids das palavras, no mesmo clipe. `antes` e `sobra`: segundos a mais (padrão 0,05 e 0,1).
- `texto`: obrigatório onde o efeito escreve (sem ele sai o exemplo em inglês). Itens separados por `|`.
- `cor`: padrão o verde da marca; só alguns efeitos obedecem. Outros têm cores fixas: confira o quadro.
- `marcas` (lista): a palavra em que cada item é marcado; deixe uns 0,5 s depois da última, senão ela mal aparece.
- `som` e `ganho`: um som da biblioteca na entrada (pela legenda `destaque`).
- `opcoes`: o resto do efeito (a lista: `references` na tabela do `SKILL.md` do pacote; `fx.py --list` dá os nomes).
- Testados: `backdrop-word`, `todo` (com `tam` 1.6, para ler no celular), `tape-label`, `spotlight`. Os outros, confira
  com `--quadro`: muitos têm texto ou marca de outra pessoa.

## Cuidados

- Só aparecem em plano **Full ator**; a ferramenta avisa.
- Um efeito que escreve acima da cabeça não divide o momento com o texto herói (nem com o `sobre_o_ator` da Colagem):
  tire um dos dois (a ferramenta avisa). O rodapé com o CRO fica.
- Revise quadro a quadro o recorte em volta do cabelo e das mãos.
