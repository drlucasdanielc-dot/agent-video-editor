# 19 · Dramático

> **O gosto está no guia do criador** (`guias/odonto.md`, "Dramático"). Aqui fica só o como.

Cada plano de `Insert tela cheia` vira uma cena com ele recortado, texto preso às palavras, passagem e sons, descrita em
`projetos/<slug>/dramatico.json`. A posição dele sai do recorte: não há nada de enquadramento a ajustar.

## A ordem

1. `preparar.py` e `cortes.py aplicar`; voz limpa do preparo.
2. **Direção**: um plano `Insert tela cheia` para cada cena, de 2 a 5 s, sem vizinhos iguais; `direcao.py aplicar`.
3. `render.py <slug>` (dá os tempos) → escreva o `dramatico.json` → `dramatico.py <slug>` → `render.py <slug>`.
   Mudou cortes ou direção: `render` → `dramatico` → `render`. Um quadro: `dramatico.py <slug> --quadro <plano> <s>`.
4. Confira um quadro de cada cena: texto cobrindo o rosto, palavra escondida demais, braço com borda reta.

## O `dramatico.json`

```json
{"cenas": {
  "p1": {"cena": "gancho", "linhas": [
    {"texto": "teu", "estilo": "mao", "em": "w00168"}, {"texto": "SISO", "em": "w00169"},
    {"texto": "NÃO", "estilo": "vazada", "em": "w00170"}, {"texto": "DÓI?", "estilo": "verde", "em": "w00171"}]},
  "p2": {"cena": "atras", "linhas": [{"texto": "DEIXAR?", "estilo": "verde", "em": "w00178"}]},
  "p3": {"cena": "numero", "linhas": [{"texto": "+1500", "estilo": "numero", "em": "w00190"},
                                      {"texto": "PACIENTES", "estilo": "vazada", "em": "w00191"}]},
  "p4": {"cena": "pb"}},
 "sons": [{"som": "suspiro", "em": "w00180", "ganho": 0.4}]}
```

| Cena | O que é | Entra com |
|---|---|---|
| `gancho` | frase empilhada ao lado da cabeça, linhas finas | impacto |
| `atras` | **uma** palavra curta gigante atrás dele | sopro |
| `close` | close com contorno branco, fundo em preto e branco, texto ao lado | clarão |
| `numero` | fundo escuro, número que bate e treme (`estilo: numero`) | clarão |
| `pb` | preto e branco com legenda pequena palavra por palavra (sem `linhas`) | partículas |
| `fecho` | volta a cor, mesma legenda (sem `linhas`) | clarão |

- **`estilo`**: `grossa` (padrão), `verde`, `vazada`, `mao`, `numero`. `tam` (px) e `depois` (s) são opcionais; a linha
  longa encolhe sozinha.
- Linhas curtas (até 2 palavras); no máximo 5 no gancho e 3 no close.
- Sem música por enquanto (não há trilha que combine): diga isso nas notas.
