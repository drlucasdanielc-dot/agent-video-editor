# 16 · Colagem

> **O gosto está no guia do criador** (`guias/odonto.md`, "Colagem"). Aqui fica só o como.

Cenas de fotos rasgadas presas às palavras, o gancho com o texto atrás do ator, textos sobre ele e os sons, tudo
descrito em `projetos/<slug>/colagem.json`.

## A ordem

1. `preparar.py`, `cortes.py aplicar` (para quem aponta ou respira entre frases, `pausa_max` maior).
2. **Imagem**: `uv run ferramentas/tratar.py <slug>` (cor, nitidez e fundo desfocado; uns 30 min por minuto de vídeo
   usado, em segundo plano). Mudou os cortes, rode de novo.
3. **Voz**: já limpa pelo preparo (DeepFilterNet); só se `midia/voz/f1_leve.wav` não existir, `uv run ferramentas/voz_limpa.py <slug>`.
4. **Direção**: um plano `Insert tela cheia` para cada cena (e para o gancho, o 1º plano) e `Full ator` onde ele
   aparece; `direcao.py aplicar`. Um plano começa na palavra dele mais `off_ini`, e nunca antes do clipe dela: para a
   imagem entrar antes (cobrir um olhar para baixo), comece o plano na última palavra do clipe anterior.
5. As imagens em `projetos/<slug>/apoio/imagens-ia/` (o guia diz como pedir e quanto custa; peça o sim antes).
6. `render.py <slug>` (dá os tempos) → escreva o `colagem.json` → `colagem.py <slug>` → `render.py <slug>`.
   Mudou cortes ou direção: `render` → `colagem` → `render`. Um quadro para conferir o layout:
   `colagem.py <slug> --quadro <plano> <s>`.
7. Revise quadro a quadro o começo e o fim de cada trecho em que ele aparece: olhos fechando ou baixos no corte, mão no
   notebook. O papel da passagem para uma cena congela o quadro de 0,05 s antes do plano: ele precisa estar bom.

## O `colagem.json`

Posições em pixels do quadro 1080×1920; `em` é o id da palavra; `depois`, segundos a mais ou a menos.

```json
{"imagens": "apoio/imagens-ia",
 "gancho": {"plano": "p1", "tremor": "w00008",
   "linhas": [{"texto": "NÃO É", "y": 300, "tam": 270, "cor": "creme", "em": "w00004", "bloco": 2}],
   "sons": [{"som": "impact-03", "em": "w00008", "depois": 0.1, "ganho": 0.34, "dur": 0.8}]},
 "cenas": {"p4": {
   "pecas": [
     {"foto": "04-aparelho", "corte": [0.06, 0.38, 0.94, 0.86], "largura": 940, "giro": 3.5, "x": 520, "y": 880, "em": "w00121"},
     {"fita": -38, "x": 120, "y": 560, "em": "w00121", "depois": 0.35},
     {"risco": "raios", "x": 940, "y": 490, "em": "w00129"},
     {"texto": "É CANSATIVO", "tam": 168, "cor": "verde", "y": 305, "em": "w00129", "som": "impact-soft"},
     {"cartao": "03-balanca", "corte": [0.05, 0.4, 0.95, 0.84], "numero": 1, "linhas": ["BENEFÍCIOS", "E RISCOS"],
      "x": 540, "y": 710, "em": "w00054"}],
   "linha": {"pontos": [[150, 920], [520, 790], [900, 925]], "em": "w00132"},
   "luzes": [{"tipo": "scan", "em": "w00213", "depois": 0.35}]}},
 "sobre_o_ator": [{"ini": "w00209", "fim": "w00212", "escurece": [0.06, 0.34],
   "linhas": [{"texto": "POR ISSO", "em": "w00209", "y": 0.19, "tam": 0.05, "fonte": "alta", "cor": "creme"},
              {"icone": "salvar", "em": "w00221", "x": 0.13, "y": 0.56, "cor": "verde"}]}],
 "sons": [{"som": "suspiro", "em": "w00129", "depois": 0.35, "ganho": 0.5, "do_comeco": true}]}
```

- **Peças** (na ordem em que se sobrepõem): `foto`, `fita` (o giro), `risco` (`raios`, `seta`, `espiral`), `cartao`,
  `texto` (`creme` ou `verde`; sem `x`, no centro). `som` troca o padrão (foto `paper2`, cartão `impact-03`); `null` cala.
- **Gesto** numa foto: `"gesto": {"tipo": …, "em": "w…"}`: `encaixe` (desliza e trava), `balanca` (pende), `folhas`
  (achata, virando), `tombar`, `vaivem`.
- **Luzes** da cena: `toque` (`x`, `y`: um aparelho que apita) e `scan` (`y0`, `y1`).
- `sobre_o_ator` é o `legenda.heroi` (`09-legenda.md`). Nas cenas a legenda comum sai sozinha; a virada de página entra
  sozinha em cada troca.
- Gancho: `y` e `tam` em pixels; `bloco` agrupa as linhas que ficam juntas (o fundo afunda antes do bloco seguinte;
  ponha ali um `riser` nos sons).

Um exemplo completo: `projetos/ortognatica/colagem.json` (fora do git).
