# Novo vídeo Implementation Plan

> Execução: aqui mesmo (superpowers:executing-plans), sem commit até o criador pedir.

**Goal:** enviar o bruto pelo app e receber a v1 para revisar.

**Architecture:** `ferramentas/novo_video.py` guarda um registro por pedido em `projetos/.novos/<slug>.json`, roda o
`preparar.py` e depois a sessão do `claude_app` com um pedido próprio. O servidor expõe as rotas; `app/novo.js` desenha
o botão e os cards.

**Spec:** `docs/superpowers/specs/2026-12-10-novo-video-design.md`

## Global Constraints
- Permissões da sessão inalteradas; sem export final nem commit.
- Um trabalho por vez (novo vídeo, Enviar para o Claude, export).
- Descartar manda a pasta para a Lixeira.

## Review Focus
- Servidor fecha no meio do preparo: o card volta "parado"; tentar de novo apaga só a pasta sem `edicao.json`.
- Envio do arquivo pela metade: nada começa.
- Nome repetido: pasta `-2`, sem tocar a existente.
- Claude termina sem render: o card mostra o erro, não some.
- Parar entre o preparo e a sessão: a sessão não começa.

## Tasks
1. **Motor** — `novo_video.py` + `teste_novo_video.py`: `criar(nome, briefing, arquivo) -> slug`,
   `video(slug) -> Path`, `iniciar(slug)`, `parar(slug)`, `descartar(slug)`, `listar() -> list[dict]`,
   `rodando() -> str | None`. `claude_app.iniciar(slug, pedido=PEDIDO)` e `claude_app.rodando()`.
2. **Rotas** — `GET|POST /api/novos`, `POST /api/novos/<slug>/{video,tentar,parar}`, `DELETE /api/novos/<slug>`;
   Enviar para o Claude e Exportar recusam enquanto um novo vídeo roda.
3. **Tela** — `app/novo.js` (botão, formulário, cards a cada 3 s); aviso de abertura e cartela na revisão.
4. **Teste no navegador** — preparo de verdade num clipe curto, sessão de mentira; a v1 real só com o sim do criador.
