# Estilo Dramático — desenho curto (aprovado em 2026-12-14)

## Intenção
Um terceiro jeito de editar, para o perfil não repetir: o da referência que o criador mandou, nas cores da marca,
**sem vermelho**. Aprovado no teste `projetos/teste-dramatico`.

## Entra
- `ferramentas/dramatico.py`: seis cenas (gancho, atrás, close, número, pb, fecho), cada uma ligada a um plano de Insert
  tela cheia, descritas em `projetos/<slug>/dramatico.json` e presas às palavras. Clarão, partículas e sons incluídos.
- A posição dele sai do recorte (funciona com qualquer enquadramento).
- Escolha de estilo no **Novo vídeo**: Automático, Efeitos, Colagem, Dramático.
- `etapas/19-dramatico.md` e uma seção no guia `odonto.md`.

## Fora
Música (não há trilha que combine), cenário sem recorte para gravação escura, a Colagem com imagens pagas pelo botão.

## Abordagens
1. **Ferramenta própria, como a Colagem** (escolhida): reusa render, banco, sons e o Exportar final.
2. Cenas dentro do `cenas.py`: menos arquivo, mas mistura texto em camadas e sons num script que só compõe fundo.
3. Só o guia, montando à mão a cada vídeo: caro em crédito e irrepetível.
