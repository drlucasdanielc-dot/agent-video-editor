# Mesa de consulta · sistema editorial e de motion

**Estado: proposta de 2026-12-05, aguardando o sim do Dr. Lucas.** Até lá, não substitui a Colagem nem os Efeitos sobre
o ator (`odonto.md`). O que ele aprovar ou recusar entra aqui.

## 1. A ideia

O vídeo é uma conversa do outro lado da mesa. Ele fala; o que aparece é o que um cirurgião faria enquanto explica: puxa
uma folha, escreve o termo, risca o que não é bem assim, desenha o caminho. A autoridade vem do raciocínio à vista
(o que eu olho, o que muda a decisão), não do currículo.

Três regras que decidem qualquer dúvida:
1. **A pessoa primeiro.** O rosto nunca é coberto; o fundo é o consultório de verdade.
2. **Cada marca explica algo.** Traço sem função sai.
3. **Se serviria para vender curso ou aplicativo, não serve aqui.**

## 2. Guia visual

### Cor
| nome | hex | uso |
|---|---|---|
| papel | `#F4EFE5` | as folhas |
| tinta | `#13213A` | texto principal |
| tinta clara | `#55607A` | tradução, texto de apoio, a frase antiga |
| lápis | `#23735A` | traços e destaque sobre papel |
| lápis claro | `#40B187` | traços sobre vídeo escurecido |
| noite | `#09162A` | véu sob a frase e cartela final |

Proporção: o vídeo real domina; papel em uma folha por vez; verde só em traço, rótulo e uma palavra.

### Letra
- **Sitka** (serifa variável do Windows): a voz. Frases, termos, nomes de etapa; itálico para a tradução e a ênfase.
- **Plus Jakarta Sans** (da marca): só o rótulo pequeno e o registro profissional.
- Caixa normal, nunca tudo maiúsculo. Mínimos em 1080 de largura: texto 42 px, rótulo 32 px, frase 90 px.

### Espaço (palco 1080×1920)
- Margem lateral de 64 a 90 px.
- Alto: y 136 a 700 (acima da cabeça). Baixo: y 1085 a 1590 (abaixo do queixo).
- Nada no rosto, nem seta terminando nele: a ponta para ao lado do que indica.
- Uma folha na tela por vez.

### Movimento
- A folha **pousa**: sobe 70 px, torta menos de 3°, assenta sem quicar (curva .16, .84, .24, 1) e segue deslizando devagar.
- O traço é desenhado no ritmo de uma mão (acelera e freia), com pressão variável e um tremor leve a 6 quadros/s.
- O texto entra palavra por palavra, junto da fala.
- Troca de cena: corte seco, com leve mudança de enquadramento (100% ↔ 109%).

### Som
Foley, não efeito: papel pousando (`paper2`) e lápis (`mesa-lapis`, sintetizado aqui), baixos, sempre presos a algo
visível. Continua valendo "todo movimento tem o seu som"; mudam o timbre e o volume. O que imita a palavra (respiro,
tique-taque) pode entrar, um por vídeo. Sem whoosh, impacto grave ou sino de suspense neste modelo.

### Nunca
Brilho neon, degradê roxo/azul, cartão de vidro, render 3D de IA, ícone flutuante, emoji gigante, personagem em
desenho, maquete de celular ou chat inventado, depoimento encenado, contador de número para impressionar, texto em Impact,
tremida de tela, efeito em toda palavra.

## 3. Componentes (`biblioteca/motions/presets/mesa-*.html`)

| preset | para quê | campos principais |
|---|---|---|
| `mesa-pergunta` | abrir com a dúvida | `rotulo`, `texto` (`*palavra*` ganha o traço) |
| `mesa-revisao` | corrigir uma ideia comum | `antes`, `depois` |
| `mesa-glossario` | traduzir um termo | `termo`, `traducao`, `alvo_x`, `alvo_y` (0 tira a seta) |
| `mesa-caminho` | etapas, sem prazo | `p1`…`p4` (`Nome\|detalhe`), `em` (instantes), `nota` |
| `mesa-frase` | a frase que fica | `texto`, `y` |
| `mesa-fecho` | convite e assinatura | `texto`, `convite`, `nome`, `registro` |

Código comum em `biblioteca/motions/mesa/` (`mesa.js`, `mesa.css`). Os presets são **gerados** por `gerar.py`: edite lá
e rode `uv run python biblioteca/motions/mesa/gerar.py`. `biblioteca/` está fora do git.

**O que o editor já faz:** prévia na aba Motions e em Animações (`mesa-de-consulta`); `mesa-fecho` como motion em tela
cheia.
**O que ainda não faz:** pôr os componentes transparentes sobre ele dentro do `edicao.json`. Hoje a composição sai por
script (`animacoes/mesa-de-consulta/amostra.py`). Fazer essa camada no render é o próximo passo se o modelo for aprovado.

## 4. Pilares

| pilar | a promessa | peso | exemplos |
|---|---|---|---|
| **A pergunta do consultório** | responder o que se pergunta na cadeira | 35% | "Estalo sem dor precisa tratar?", "Ortognática é pra mim?" |
| **Antes de decidir** | indicação, benefícios, riscos e o que pesa | 30% | o que muda na fala e na respiração; o tempo de aparelho |
| **Em português de gente** | termo, exame ou anatomia traduzidos | 20% | ATM, côndilo, oclusão, para que serve a tomografia |
| **Do lado de cá da mesa** | como ele raciocina e trabalha, sem paciente | 15% | o que separa para uma avaliação; o que pergunta primeiro |

Autoridade sem ostentação: troque "sou formado em…" por "o que eu olho antes de indicar". O currículo fica na bio.

## 5. Formatos

| formato | duração | estrutura | componentes |
|---|---|---|---|
| **Conversa com margem** | 30–45 s | pergunta → resposta curta → por quê → do que depende → um convite | pergunta, glossario, frase, fecho |
| **Mini narrativa** | 45–60 s | uma cena do cotidiano dita como hipótese ("imagina que…") → o que pode estar ligado → o que dá pra fazer | frase, caminho, fecho |
| **Revisão de caneta** | 20–30 s | a ideia comum → o risco → a versão correta → quando procurar | revisao, frase, fecho |
| **O caminho** | 30–40 s ou carrossel | as etapas na ordem, o que muda de pessoa para pessoa | caminho, glossario |
| **Bastidor calado** | 15–25 s | mãos, mesa, modelo, luz; uma frase só | frase |

A conversa pode ter uma segunda voz fora do quadro lendo a pergunta (alguém da equipe, dito como pergunta frequente).
Nunca fingir paciente, nunca inventar caso.

### Como escrever
- Primeira frase: a pergunta ou a situação, sem saudação.
- A resposta curta vem até o segundo 8, com a ressalva junto ("em geral", "depende de").
- Uma ideia por vídeo; um termo técnico por vez, sempre traduzido.
- Fala de consultório: "olha", "o que eu vejo", "depende". Humor leve quando couber, sem debochar de paciente ou colega.
- Afirmação clínica: só as frases seguras de `~/.claude/instagram/evidencias.md`.
- No roteiro, marque `[PERGUNTA]`, `[MARGEM: termo]`, `[REVISÃO]`, `[CAMINHO]`, `[FRASE]`, `[FECHO]`.

## 6. Três roteiros-modelo

**Conversa com margem · ATM** (≈35 s)
1. `[PERGUNTA]` "Minha mandíbula estala e não dói. Preciso tratar?"
2. "Estalo sem dor e sem travamento, em geral, não precisa de tratamento."
3. `[MARGEM: ATM]` "A ATM é a articulação que fica na frente do ouvido e deixa a boca abrir e fechar."
4. "O que muda a conversa é sentir dor ou a boca travar."
5. "Aí vale uma avaliação, e o tratamento começa pelo mais simples e reversível."
6. `[FECHO]` "Doeu ou travou? Avaliação pelo link da bio."

**Mini narrativa · semana puxada** (≈45 s)
1. `[FRASE]` "Imagina uma semana em que você dorme mal e passa o dia de dente encostado."
2. "E no fim dela a mandíbula reclama."
3. "Estresse e sono ruim estão associados à dor na mandíbula."
4. `[CAMINHO]` "O cuidado começa pelo simples: orientação, exercícios, controle do hábito de apertar."
5. "E, quando indicado, medicação e terapia."
6. `[FECHO]` "Cuidar disso também faz parte do tratamento."

**Revisão de caneta · estalo** (≈25 s)
1. `[REVISÃO]` antes: "Estalou, vai ter que operar." depois: "Sem dor e sem travar, em geral não precisa tratar."
2. "Só uma minoria dos casos chega a precisar de procedimento na articulação."
3. `[FECHO]` "Se doer ou travar, procure avaliação."

## 7. Antes de publicar

- [ ] Nome e CRO-SP 125890 na peça.
- [ ] Sem preço, promoção, promessa, "o melhor", antes e depois, sangue ou procedimento.
- [ ] Nenhum paciente reconhecível; exame sem nome, data ou clínica.
- [ ] A pergunta é genérica, sem print ou história de pessoa real.
- [ ] Cada afirmação clínica está nas frases seguras.
- [ ] Passou pela skill `ig-cfo`.
