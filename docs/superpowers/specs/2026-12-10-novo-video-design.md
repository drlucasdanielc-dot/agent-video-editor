# Botão "Novo vídeo" no app

## Para quê

O criador envia o bruto pelo app e recebe a v1 para revisar, sem abrir o chat do Claude.

## O que ele vê

1. Em **Projetos**, o botão **Novo vídeo**: escolher o arquivo (ou arrastar), um nome curto (2 ou 3 palavras) e o
   briefing (opcional).
2. Um card "Criando <nome>" com a etapa atual e **Parar**: enviando → preparando → editando.
3. Pronta a v1, o card vira um projeto normal, revisado como hoje (comentários, Enviar para o Claude, Exportar final).
4. Se falhar ou for parado: o motivo no card, **Tentar de novo** e **Descartar** (vai para a Lixeira).

## O que a v1 tem (a "base pronta")

- Cortes, 9:16, legenda, áudio com efeitos sonoros, e o visual que as ferramentas do editor já fazem, pelo guia
  odonto.
- Sem motion novo nem script de montagem feito sob medida: fica para os comentários ou para o chat.
- Sem abertura e cartela na revisão: entram no **Exportar final**. O card e a tela de revisão avisam isso.
- Dúvidas e o que ficou de fora aparecem na resposta geral da v1.

## Como funciona

- O app envia o arquivo ao servidor, que grava num temporário.
- O servidor roda o `preparar.py` (sem Claude; usa a transcrição da ElevenLabs).
- Depois abre a mesma sessão do botão **Enviar para o Claude**, com outro pedido: editar a v1 desse projeto.
- As permissões não mudam: nada de escrever e rodar código novo, nada de export final nem commit.
- Um trabalho do Claude ou export por vez; o botão diz quando está ocupado.
- Se o servidor fechar no meio, o card volta como "parado" e dá para tentar de novo, sem preparar outra vez.

## Caminhos considerados

- **A. Base pronta (escolhido):** mais barata e rápida, mantém a trava de permissões; o refinamento vem depois.
- **B. Edição completa:** igual ao chat, mas deixaria a sessão rodar código sem aprovação, com custo e tempo bem
  maiores.
- Preparar dentro da sessão do Claude: descartado, gastaria crédito no que um script faz sozinho.

## Não entra

Vários vídeos de uma vez, Colagem sob medida, carrossel, áudio gravado à parte, vídeo deitado, escolha de categoria
(entra como Reels, e dá para trocar no card).

## Custo e risco

- O custo de uma v1 não foi medido. Será bem maior que os US$ 0,2 a 0,3 de aplicar um comentário; o primeiro teste
  real serve para medir.
- A qualidade sem ninguém acompanhando também não foi testada.
