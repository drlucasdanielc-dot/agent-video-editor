# 09 · Legenda

Gerada sozinha da fala cortada, no estilo medido nas referências: SF Pro Display Bold, branca, sombra escura difusa,
minúsculas como na fala, centralizada, **uma palavra por vez**, na altura de cada tipo de plano (desviando da costura da
tela dividida e do card do comentário). Entra 0,17 s antes da palavra.

> **O gosto está em `guias/padrao.md`** (leia antes de começar). Aqui fica só o como.

## O que você faz

Confira a **grafia** das palavras que o transcritor pode ter errado: nomes de ferramentas, marcas, siglas, números
("cloud" → "Claude", "gpt" → "GPT", "dez por cento" falado continua por extenso). Corrija só a grafia, nunca a fala.

Em `edicao.legenda.ajustes`, presos às palavras:
```json
{"w00031": {"texto": "Claude", "fim": "w00031"},
 "w00040": {"texto": "GPT-5", "fim": "w00041"},
 "w00077": {"texto": "", "fim": "w00077"}}
```
- A chave é o id da 1ª palavra do bloco; `fim`, a última (junta palavras num bloco); `texto` corrigido; `""` esconde.
- `modo`: `palavra` (padrão) ou `frase` (até 3 palavras / 18 letras) — só se o criador pedir.
- `ligada: false` desliga.
- `estilo: "destaque"`: caixa alta, até 3 palavras, a falada em verde; `titulos`: `[{"ini": id, "fim": id, "texto", "y"?}]` são caixas no
  alto. Só aparece no render (a prévia ao vivo do app mostra a legenda comum). _consulta · 2026-11-27_
- **Tópico ao lado dele**: um item de `titulos` com `x` vira um cartão branco que salta do ponto: `(x, y)` é o meio do
  lado direito do cartão (a ponta do dedo, um pouco antes). `numero` (em verde) e `sobra` (s depois da última palavra).
  Meça no quadro da palavra em que ele aparece; duas linhas curtas. Ele precisa estar à direita. _teste-topicos ·
  2026-11-28_
- **Texto herói** (`legenda.heroi`) e **clarões** (`legenda.flashes`), no estilo `destaque`: palavras empilhadas que
  entram na palavra falada, fontes misturadas (`forte`, `fina`, `serifa`, `alta`), cor, `caixa`, sombra em `escurece`
  e `som` por linha ou clarão. O formato está em `ferramentas/montagem/legenda.py` (`heroi`). A legenda comum some
  enquanto ele ou os tópicos estão na tela. Ponha no espaço livre acima da cabeça, abaixo de 0,11 da altura.
  _ortognatica · 2026-11-28, ainda sem aprovação_
- O render já põe som nos cartões: `whoosh-suave` em cada caixa de título e `ui-pop-02` em cada tópico (sintetizados,
  em `biblioteca/sons/`; sem eles na biblioteca, saem mudos).
- O ator muito perto da câmera (a legenda cai no rosto no Full ator): `legenda.y` (fração do quadro, ex.: 0.78) vale
  onde não há insert nem motion. _consulta · 2026-11-27_
- A altura: um insert ou um motion podem dizer onde a legenda fica enquanto estão na tela (`legenda_y`, fração do quadro, no
  pedido do insert ou em `edicao.motions`). Na tela dividida ela fica na divisa; se ficar ilegível ali, ponha logo abaixo
  (a costura + ~0,035). _lembrete-hoje v2 c1 · 2026-10-21_

Para achar os ids: `uv run ferramentas/cortes.py texto <slug>` (ou o `transcricao.json`).

Tempo esperado: ~1 min.
