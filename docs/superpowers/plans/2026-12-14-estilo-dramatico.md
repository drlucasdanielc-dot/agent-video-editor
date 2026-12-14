# Estilo Dramático — plano

> Execução: nesta sessão, direto (o criador delegou o como).

**Objetivo:** virar o teste aprovado em ferramenta e opção no Novo vídeo.
**Spec:** `docs/superpowers/specs/2026-12-14-estilo-dramatico-design.md`
**Restrições:** sem vermelho; verde `#40B187`, claro `#8FE0BE`, fundo `#09162A`; todo efeito com som; originais intocados.

## Riscos a cobrir
Palavra longa estoura a largura (a fonte encolhe) · plano sem rosto no recorte (posição padrão) · plano que não é
Insert tela cheia (para com mensagem) · estilo desconhecido no pedido (422) · pedido antigo sem estilo (= automático).

## Tarefa 1 — escolha de estilo
`novo_video.criar(nome, briefing, arquivo, estilo='auto')`, `ESTILOS = {'auto','efeitos','colagem','dramatico'}`,
`pedido(registro) -> str` = `PEDIDO` + a frase do estilo. `servidor.py` (`/api/novos`, `/api/entrada/usar`) e
`app/novo.js` (select "Estilo") passam o campo. Teste primeiro em `teste_novo_video.py`: o estilo chega ao pedido da
sessão; desconhecido levanta `ValueError`; registro sem estilo não quebra.

## Tarefa 2 — `ferramentas/dramatico.py <slug> [--quadro <plano> <s>]`
Lê `dramatico.json` `{"cenas": {"<plano>": {"cena": "...", "linhas": [{"texto","estilo","em","tam"}]}}}`;
cenas `gancho|atras|close|numero|pb|fecho`. Reusa `tempos`/banco/inserts/sons como `colagem.py`.
`validar(spec, planos, pedidos, palavras) -> None` (levanta `SystemExit`) e `posicao(mascara) -> (topo, centro_x)`
testadas em `teste_dramatico.py`. `etapas/19-dramatico.md`, guia e SKILL.md.

## Tarefa 3 — conferir
Testes, quadros de um projeto de verdade copiado, e a tela do app no navegador.
