# Cenas: apresentador + animações presas às palavras

Um arquivo `cena.json` e um comando. Serve para qualquer animação do catálogo (`biblioteca/motions/presets`), não só a de cirurgia.

```powershell
uv run ferramentas/cena.py minha-cena/cena.json --previa     # metade da resolução, 15 quadros/s (para conferir o encaixe)
uv run ferramentas/cena.py minha-cena/cena.json              # final: 1080×1920 (ou 1920×1080 com "formato": "16:9")
uv run ferramentas/cena.py minha-cena/cena.json --quadro 4.2 # só o quadro da animação no segundo 4,2 (PNG com transparência)
```

Sai em `saida/<nome>-previa.mp4` ou `-final.mp4`, ao lado do JSON. Testes: `uv run ferramentas/teste_cena.py`.
Exemplo completo: `docs/exemplos/cena-classe3.json`. Caminhos são relativos à pasta do JSON.

Para escolher a animação: `uv run ferramentas/animacoes.py <tema>` (catálogo, com parâmetros e padrões).

## Campos

| Campo | O que é |
|---|---|
| `video` | o vídeo do apresentador (obrigatório); `inicio` e `duracao` recortam um trecho (s) |
| `transcricao` | JSON com `palavras: [{texto, inicio, fim}]` (o `transcricao.json` do editor serve). Necessária se algo usa palavra |
| `formato` | `9:16` (padrão) ou `16:9` |
| `enquadramento` | `{"x": 0.5}`: onde cortar um vídeo de outra proporção (0 esquerda, 1 direita) |
| `recorte` | `{"metodo": "nenhum"\|"chroma"\|"mascara"\|"rvm"}`. Chroma: `cor`, `similaridade`, `mistura`. Máscara: `mascara` = vídeo em tons de cinza (o do `recorte.py`, branco = pessoa) |
| `fundo` | só com recorte: `{"tipo": "cor"\|"imagem"\|"video", "cor" ou "arquivo"}` |
| `imagem` | `nitidez`, `ruido` (força), `estabilizar` (true = leve), `brilho`, `contraste`, `saturacao` |
| `animacoes` | lista (abaixo) |
| `legenda` | `{"ligada": true}`: legenda em português, 4 palavras por vez, queimada |
| `trilha` | arquivo (ou `{arquivo, volume}`), em loop, com entrada e saída suaves |

### Animação

```json
{"preset": "osteotomia-3d", "entra": {"palavra": "crânio", "antes": 0.3}, "acao": "devolver",
 "duracao": 7.5, "sai": {"palavra": "classe", "ocorrencia": 2, "depois": 1}, "valores": {"...": "..."}, "sons": true}
```

- `entra` / `sai`: `{"palavra": "x", "ocorrencia": 1, "antes": 0.3, "depois": 0}` ou `{"segundo": 4.2}`. Sem `sai`, vale `duracao`
  (ou a do preset).
- `acao`: a palavra em que a ação da animação acontece (na cirurgia, o início do movimento). A fala chega à animação já
  relativa ao começo dela.
- `valores`: os campos do preset (para a cirurgia, ver `docs/animacoes-3d.md`). `posicao` na animação também vale.
- `recorte.metodo`: `nenhum`, `chroma` (pano de cor uniforme), `mascara` (máscara pronta) ou `rvm` (recorte automático da pessoa, sem
  pano verde, com cabelo e mãos; `ferramentas/mascara.py`). O `rvm` leva cerca de 1 s por segundo de vídeo na primeira vez e
  guarda a máscara em `saida/.mascaras/`, então prévia, final e novas rodadas da mesma cena não recalculam.
- `imagem.calor`: de 0 a 1, aquece só o apresentador para casar com um cenário de luz amarela. Cenários prontos ficam em
  `biblioteca/cenarios/` (fora do git), com a origem em `ORIGEM.md`.
- `tela_cheia`: `true` faz a animação ocupar a tela toda: um fundo liso (`fundo_cor`, padrão `#0b1220`) cobre o apresentador com
  entrada e saída suaves (a voz continua) e a animação fica grande e no centro (`posicao`, `altura` e `tamanho` em `valores` mandam,
  se você quiser outro enquadramento). Sem `tela_cheia`, ela fica ao lado, por cima do apresentador.
- `sons`: `true` usa os sons do preset (biblioteca/sons); `false` desliga; ou `{"movimento": {"som": "ui-whoosh", "volume": 0.5}}`.

## O que roda onde

Tudo local: Chrome (Playwright) desenha a animação com fundo transparente e o FFmpeg compõe. Sem Blender, sem GPU dedicada.
Medido numa cena fictícia de 12 s (i7-1260P, sem NVIDIA): prévia ~19 s, final 1080×1920 a 30 quadros/s ~41 s.

## Limites conhecidos

- Chroma exige fundo verde uniforme. Para fundo comum, use `"metodo": "rvm"` (recorte automático; confira cabelo e mãos na prévia).
- A estabilização é o `deshake` (leve); para tremor forte, estabilize antes.
- Não faz cortes de fala nem transições: para isso use o fluxo de Reels do editor.
