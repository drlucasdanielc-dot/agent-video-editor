# AGENTS — editor de Reels por linguagem natural

O Claude Code é o editor: recebe um vídeo bruto (e, se houver, um briefing) e entrega a edição completa — cortes, 9:16,
look, direção visual, inserts, presets, motions, elementos, transições, áudio e legenda —, com revisão num app local
estilo frame.io; e carrosséis 4:5 (cru ou derivado de um vídeo), com o preset escolhido no app. Tudo pela skill
`.claude/skills/editor/` (comece pelo `SKILL.md`).

Responda em PT-BR, direto. Separe o que existe do que é plano.

## Setup do ambiente

Antes de qualquer coisa, rode o setup se ainda não rodou:
```bash
bash .codex/setup.sh
export PATH="$HOME/.local/bin:$PATH"
```

Dependências necessárias (instaladas pelo setup.sh):
- **ffmpeg** — processamento de vídeo
- **uv** — gerenciador de pacotes Python (PEP 723; cada script declara suas próprias dependências)
- **Node.js 20+** — para compilar o render (`render/src/`)
- **Playwright + Chromium** — renderiza os frames HTML dos motions e inserts

## Estrutura

- `.claude/skills/editor/`: `SKILL.md` (o passo a passo, curto), `guias/padrao.md` (o guia de estilo: o gosto do
  criador, o único lugar dele; reescrito ao fim de cada vídeo), `etapas/` (o como de cada ferramenta, lido na hora),
  `edicao.md` (o contrato do `edicao.json`).
- `ferramentas/`: um script por etapa, `uv run ferramentas/<script>.py` (dependências no próprio arquivo, PEP 723).
  `base.py` (os caminhos) e `servidor.py` são o comum.
- `render/`: a página que desenha a camada dos inserts e motions para o render.
- `app/`: o app de revisão. `uv run ferramentas/servidor.py` → http://localhost:8719/app/
- `biblioteca/motions/presets/`: os presets de motion (HTML + GSAP, 1080×1920). Cada arquivo tem metadados JSON,
  campos configuráveis e a animação. Ver exemplos em `biblioteca/motions/presets/lettering.html`.
- `biblioteca/` (fora do git; copiar manualmente): sons, trilhas, LUTs, banco de inserts, referências.
  - **Áudios**: solicitar o link do Drive ao criador para baixar os sons e trilhas.
- `projetos/<slug>/` (fora do git): um vídeo por pasta.

## Comandos principais

```bash
# Preparar vídeo novo (transcrição, proxy, rosto, voz limpa)
uv run ferramentas/preparar.py <caminho-do-video> [--nome "Nome do projeto"]

# Iniciar app de revisão
uv run ferramentas/servidor.py
# → abre em http://localhost:8719/app/

# Renderizar versão de revisão (proxy 720p)
uv run ferramentas/render.py <slug>

# Renderizar versão final (4K)
uv run ferramentas/render.py <slug> --final

# Gerar previews de todos os presets de motion
uv run ferramentas/render.py previas-motions

# Cena: apresentador + animações presas às palavras (JSON + um comando; ver `docs/cenas.md`)
uv run ferramentas/cena.py <cena.json> [--previa]

# Catálogo de animações (busca por tema, parâmetros, exemplo de pedido)
uv run ferramentas/animacoes.py [busca] [--ver <id>]
```

Na tela de revisão, o botão **Enviar para o Claude** aplica os comentários pendentes numa sessão nova, sem passar pelo
chat (um envio por vez; sem export final nem commit). Testes: `uv run ferramentas/teste_claude_app.py`.

O botão **Exportar final** (tela de revisão) renderiza, confere e põe abertura e cartela sem o Claude (1080 se o
`edicao.final` não disser outro; log em `projetos/<slug>/.cache/exportar-app.log`). Testes: `uv run ferramentas/teste_exportar.py`.

O botão **Novo vídeo** (Projetos) envia o bruto, roda o `preparar.py` e abre uma sessão que entrega a v1 (base pronta:
sem motion novo nem script sob medida, sem export final). O pedido fica em `projetos/.novos/` até a v1 existir.
Testes: `uv run ferramentas/teste_novo_video.py`.
No mesmo botão dá para escolher o estilo (Automático, Dramático, Efeitos, Colagem). O Dramático é `ferramentas/dramatico.py`
(etapa `19-dramatico.md`; testes em `uv run ferramentas/teste_dramatico.py`).

O botão **Celular** (Projetos) abre por 30 min uma página só com os vídeos prontos (`final/*.mp4`) e as legendas, para baixar no
celular pelo wifi de casa (QR code), e recebe o bruto gravado no celular em `projetos/.entrada/` (card "Do celular" na tela de Projetos: só vira vídeo quando o criador clica em Criar vídeo, no computador). Servidor à parte: só lê os exports e legendas, só escreve na caixa de entrada, só no IP da rede privada, com endereço secreto novo a cada
vez, sem HTTPS; o app em si continua só em 127.0.0.1. `ferramentas/celular.py`, testes em `uv run ferramentas/teste_celular.py`.

O botão **Legenda do post** (tela de revisão) abre uma sessão que lê a fala e escreve `projetos/<slug>/legenda.md` com as skills
ig-caption e ig-cfo (legenda, uma linha `---`, revisão do CFO e o que conferir); o app mostra e copia. Custa ~US$ 0,15.
`ferramentas/legenda.py`, testes em `uv run ferramentas/teste_legenda.py`.

O servidor do app mostra uma notificação do Windows quando a v1, os comentários ou o export terminam (ou falham);
`ferramentas/avisar.py`, testes em `uv run ferramentas/teste_avisar.py`.

No Windows, o ícone **Editor de Reels** da área de trabalho abre o app sem terminal nem Claude
(`ferramentas/abrir_editor.py`; recriar: `uv run ferramentas/abrir_editor.py --atalho`).

## Presets de motion disponíveis

Cada preset em `biblioteca/motions/presets/` é um efeito visual animado (HTML + GSAP, canvas 1080×1920 transparente).
Campos configuráveis declarados no JSON `id="campos"` de cada arquivo.

Presets atuais:
- **chamada-recebida** — card de chamada iPhone entrando pela base
- **comentario-tela** — card de comentário YouTube/Instagram
- **teclado-celular** — teclado celular digita texto
- **capa-jornal** — página de jornal caindo na tela
- **cinema-mudo** — cartela de filme mudo com grain e flicker
- **cursor-do-claude** — cursor move, clica e mostra tooltip
- **zoom-titulo** — título com zoom de impacto
- **orbita** — palavra central com anéis de emoji em órbita
- **desintegracao** — texto se desintegra em partículas
- **onda-choque** — flash branco + anéis expandindo
- **mural-posts** — grade de posts de redes sociais
- **pagina-roteiro** — página de roteiro cinematográfico
- **soltar-arquivo** — arquivo cai com bounce e notificação
- **papel-rasgado** — papel rasga revelando texto
- **cartas-storyboard** — cards de storyboard voando
- **retrato-codigo** — terminal macOS digitando código
- **rack-focus** — desfoque de borda simulando foco de câmera
- **dolly-zoom** — efeito Vertigo com grade se expandindo
- **video-camadas** — janelas empilhadas em perspectiva 3D
- **video-fundo** — fundo animado (aurora/ondas/partículas)
- **texto-atras** — ilusão de texto passando por trás de objeto
- **lettering** — texto com animação de lettering
- **site** — mockup de site
- **passo** — numeração de passo
- **sessoes-cirurgia** — sessões de cirurgia (odontologia)
- **carpule-3d** — tubete de anestésico, fileira dos cinco anestésicos ou seringa carpule em 3D
- **dtm-3d** — mandíbula 3D abrindo e fechando, com estalo e crepitação (`docs/animacoes-3d.md`)
- **osteotomia-3d** — crânio 3D que gira e simula a cirurgia ortognática (maxila/mandíbula em mm e graus; ver `docs/animacoes-3d.md`)

## Regras de trabalho

- **Enxuto.** O `SKILL.md` fica curto; os .md das etapas crescem conforme a skill aprende.
- **Decisões editoriais são do Claude**, guiadas por `biblioteca/exemplos/`.
- **Tudo preso às palavras** (IDs da transcrição), nunca a segundos (`edicao.md`).
- **Correção pontual não é regra geral.**
- Os originais em `projetos/*/midia/` nunca são alterados.
- Chaves (OpenRouter, ElevenLabs) só no `.env` da raiz. Nunca mostre, registre ou faça commit delas.

## Git

Commits na `main`, um por entrega, terminando com a linha de coautoria do Claude.
