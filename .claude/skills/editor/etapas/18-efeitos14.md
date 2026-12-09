# 18 · Pacote de 14 efeitos locais sobre o ator (`efeitos14.py`)

Pacote 100% local (sem depender do `claude-video-effects` externo), rodando sobre o recorte RVM (`biblioteca/modelos/rvm_mobilenetv3_fp32.onnx`), OpenCV/NumPy/Pillow e ffmpeg, já na paleta do Dr. Lucas (`#0d1f38`, `#3db489`, `#f4efe5`).

## Comandos

```bash
# Listar os 14 efeitos disponíveis
uv run ferramentas/efeitos14.py --lista

# Gerar um reel demonstrativo com todos os 14 efeitos sobre o projeto (ex: ortognatica)
uv run ferramentas/efeitos14.py ortognatica --demo

# Testar apenas alguns efeitos na demo
uv run ferramentas/efeitos14.py ortognatica --demo --so 01,02,07,10

# Renderizar um único efeito isolado
uv run ferramentas/efeitos14.py ortognatica --efeito mergulho-na-letra --ini 19.2 --dur 2.4 --texto "DECISÃO"

# Aplicar projetos/<slug>/efeitos14.json preso às palavras (grava midia/bruto_efeitos.mp4)
uv run ferramentas/efeitos14.py ortognatica
```

## Os 14 efeitos

| # | Nome (`efeito`) | Descrição | Opções principais |
|---|---|---|---|
| 01 | `carrossel-vertical` | 3 colunas de cards em parallax vertical atrás do ator | `velocidade` |
| 02 | `palavras-rabiscadas` | Contorno desenhado na silhueta + rabiscos e palavras tremendo | `palavras` (lista ou `"a|b|c|d"`) |
| 03 | `fila-de-clones` | Cópias simétricas do ator abrindo em leque com profundidade | `pares` (padrão `3`) |
| 04 | `chuva-de-comentarios` | Pílulas de perguntas/comentários caindo atrás do ator | `comentarios` (lista ou `"a|b|..."`) |
| 05 | `tela-dividida-3` | 3 faixas sincronizadas + barra superior estilo timeline | `tags` (lista de 4 rótulos) |
| 06 | `corte-de-lamina` | Corte diagonal brilhante separando a tela em 2 metades | — |
| 07 | `mergulho-na-letra` | Vídeo tocando dentro de letras gigantes + zoom atravessando | `texto` (ex: `"DECISÃO"`) |
| 08 | `camadas-explodidas` | Perspectiva 3D separando Cenário, Pessoa, Texto e Interface | `texto` |
| 09 | `orbita-dupla` | Cards orbitando em 2 anéis 3D atrás e na frente do ator | — |
| 10 | `dolly-zoom` | Efeito Vertigo real (fundo dá zoom, ator contra-escala) | — |
| 11 | `antes-depois-diagonal` | Barra diagonal `<>` comparando bruto vs color grade | `rotulo_antes`, `rotulo_depois` |
| 12 | `tunel-de-videos` | Corredor 3D infinito de cards vindo para a câmera | — |
| 13 | `sumir-com-o-vento` | Desintegração em partículas sopradas pelo vento | — |
| 14 | `corpo-de-codigo` | Feixe de scanner transformando a silhueta em matriz de texto | `modo` (`"clinico"` ou `"codigo"`) |

## Exemplo de `projetos/<slug>/efeitos14.json`

```json
{
  "efeitos": [
    {"efeito": "mergulho-na-letra", "ini": "w00000", "fim": "w00006", "texto": "ORTOGNÁTICA"},
    {"efeito": "palavras-rabiscadas", "ini": "w00050", "fim": "w00058", "opcoes": {"palavras": "benefícios|riscos|aparelho|fala"}},
    {"efeito": "dolly-zoom", "ini": "w00209", "fim": "w00215"}
  ]
}
```
