# Animações 3D de cirurgia (osteotomia)

Preset de motion `osteotomia-3d` (`biblioteca/motions/presets/osteotomia-3d.html`): crânio 3D que gira ao lado do apresentador
e simula a cirurgia ortognática. Serve para classe II, classe III ou qualquer movimento: o tipo só preenche valores de
partida, e todo deslocamento é parâmetro (mm e graus). Nada da deformidade ou do caso está fixo no código.

## Como pedir

Como qualquer motion do editor: "animação do crânio ao meu lado quando eu disser *classe*". O Claude cria o plano com o preset
e os campos. Para ver e ajustar sem render: `http://localhost:8719/render/motion.html?preset=osteotomia-3d&formato=vertical&valores={...}`.

## Parâmetros (campos)

| Campo | O que faz | Sinal |
|---|---|---|
| `tipo` | `classe3`, `classe2` ou `personalizado`: só valores de partida (didáticos, não plano cirúrgico) | |
| `maxila_avanco` / `mandibula_avanco` | avanço em mm | + anterior, − recuo |
| `maxila_impactacao` / `mandibula_impactacao` | movimento vertical em mm | + sobe |
| `maxila_rotacao` / `mandibula_rotacao` | rotação em graus (maxila: em torno da arcada; mandíbula: em torno dos côndilos) | + a frente sobe |
| `maxila_lateral` / `mandibula_lateral` | desvio lateral em mm | + esquerda do paciente |
| `palavra_cirurgia` | palavra da fala em que o movimento começa (vazio: metade do motion) | |
| `duracao_cirurgia` | segundos do movimento | |
| `posicao`, `altura`, `tamanho`, `giro` | lugar na tela (direita/esquerda/centro), altura 0–1, escala, graus/s | |
| `fantasma`, `valores`, `sair` | posição inicial em transparência, rótulos em mm/°, sair de cena no fim | sim / nao |
| `modelo_maxila`, `modelo_mandibula` | outro crânio no mesmo formato `.bin` (os pivôs são calculados do próprio modelo) | |

Campo vazio usa o valor do `tipo`. Exemplo classe II: `{"tipo":"classe2","mandibula_avanco":"10","maxila_impactacao":"3"}`.
Sons: `whoosh-suave` no início do movimento e `impact-soft` quando a oclusão assenta (trocáveis na galeria).

## Modelo 3D: origem e licença

- `biblioteca/modelos3d/cranio-maxila.bin` e `cranio-mandibula.bin` (fora do git).
- Origem: malha de osso extraída de **uma** tomografia de feixe cônico de um caso do consultório, usada só como forma de partida,
  com autorização do autor. Só a superfície óssea foi mantida: sem nome, datas, IDs ou metadados DICOM. A cópia do exame foi apagada.
- Licença: material próprio do autor. Não redistribuir os `.bin` nem publicar o exame original.
- Limites: a calota está cortada (o exame termina no alto), as paredes finas das órbitas têm furos, os cortes da
  separação maxila/mandíbula são abertos. A separação foi automática (plano de oclusão + erosão) e precisa de revisão anatômica.
- Formato `.bin`: 2 × uint32 (vértices, faces), float32 xyz (mm; X esquerda do paciente, Y cima, Z frente), uint32 índices.
- Visualizador: `biblioteca/modelos3d/ver.html?m=cranio-maxila.bin,cranio-mandibula.bin`.

## Hardware e tempo

i7-1260P (12 núcleos), 15,6 GB, Iris Xe, sem NVIDIA. O preset desenha um quadro em ~17 ms no navegador (prévia 540×960),
então o gargalo do render é a captura de quadros do Chromium, não o 3D. Sem Blender: não precisou.

## Ainda não existe

Catálogo de outras animações (DTM, pericoronarite, carpule) e animação anatômica própria para elas: cada uma precisa de
modelo 3D ou desenho próprio, com origem e licença registradas aqui.
