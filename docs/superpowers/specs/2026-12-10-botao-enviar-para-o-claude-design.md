# Botão "Enviar para o Claude" — desenho curto

Estado: **construído** em 2026-12-10.

## Por quê

Hoje o criador comenta no app (grava em `projetos/<slug>/revisoes/vN.json`) e ainda precisa avisar no chat. A conversa
longa gasta crédito. O botão faz o aviso, numa sessão nova a cada envio.

## Jeitos considerados

| Jeito | Contra | Decisão |
|---|---|---|
| A. `claude -p` em segundo plano, aberto pelo servidor | ninguém aprova cada passo | **escolhido** |
| B. Terminal visível | exige acompanhar outra janela | descartado |
| C. Sessão aberta vigiando | gasta crédito esperando | descartado |

## O que muda para quem usa

1. Na tela de revisão, com comentários pendentes, aparece **Enviar para o Claude**.
2. Durante o trabalho: o aviso "Claude aplicando…" que já existe, o passo atual e um botão **Parar**.
3. No fim: a versão nova e as respostas em cada comentário, como hoje. Em caso de erro, a mensagem aparece no app.

Só um envio por vez em todo o app (dois editando juntos podem se atropelar).

## Como funciona

- `servidor.py` abre o `claude -p` na raiz do repositório, com o pedido de aplicar os comentários pendentes do
  `<slug>` seguindo `etapas/11-revisao.md`.
- A saída (`stream-json`) vai para `projetos/<slug>/revisoes/claude.log`; o app lê o andamento dali.

## Limites da sessão

- Permitido: ler o repositório, editar `projetos/` (menos os originais em `midia/`), as ferramentas do editor nomeadas
  uma a uma, `ffmpeg`/`ffprobe`, busca e leitura na web.
- Recusado: o resto, incluindo `git` e a leitura do `.env`. Export final, juntar, exportar carrossel e encerrar projeto
  são recusados pelas próprias ferramentas quando a sessão vem do botão (`EDITOR_PELO_APP`).
- Sem os conectores (`--strict-mcp-config`) e sem o que foi liberado no chat (`--setting-sources project`).
- Fechar o servidor encerra a sessão (Windows).
- Toda gravação no servidor só é aceita vinda do próprio app (`Origin` e `Host`).
- É uma trava, não um isolamento: o `ffmpeg` ainda grava fora de `projetos/`.

## Fora deste passo

Aprovar/exportar final, commit, carrossel e pedidos em texto livre fora dos comentários.

## Primeiro passo

Teste mínimo: o servidor consegue abrir o `claude -p` neste PC, logado e com essas permissões? Se não, volto antes de
construir o botão.

## Pronto quando

Um comentário num projeto de teste vira versão nova e resposta no app sem nada digitado no chat.
