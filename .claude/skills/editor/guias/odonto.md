# Guia de estilo · odonto (Dr. Lucas Daniel, cirurgião bucomaxilofacial)

O gosto para os vídeos dele. Vale **no lugar** do `padrao.md` (que é de outro criador, de tecnologia). Nasceu do vídeo
`consulta` (2026-11-27/28), tendo como modelo a versão que ele publicou (`projetos/consulta/apoio/publicado.mp4`).
Só entra aqui o que ele pediu ou aprovou; o resto está em "Ainda em aberto".

## A cara do canal

- **Abre com o logo** se montando, com a transição transparente para ele; **fecha com a cartela** ("Agende pelo link da
  bio", @ e CRO). Nunca entregue sem abertura, efeitos sonoros e cartela; se faltar algum, avise antes e em destaque.
- Cores: azul-marinho de fundo (#0d1f38) e verde da marca (#3db489).
- Mais respiro que um corte seco: a versão com quase toda a fala foi a que ele reconheceu como a dele.

## Texto na tela

- **Legenda `destaque`**: caixa alta, até 3 palavras, a falada em verde, grande e encorpada, a ~78% da altura. Escreva
  como ele falou.
- **Caixas de título** no alto (fundo azul-petróleo, letras brancas) para o termo do momento: 2–3 palavras
  ("CIRURGIA EM ETAPAS", "AUSÊNCIA", "ACOMPANHE"); uma citação entre aspas em até 2 linhas.

## O que aparece

**Nem todo vídeo tem dentes ou exame**: o `consulta` foi só um exemplo. Leia a fala e escolha o que ela pede; as soluções
abaixo valem **quando o caso aparece**, nunca por obrigação. Em outro assunto, leve o princípio (provar na tela o que
ele diz, na palavra) e a cara do canal, com liberdade para outro material e outros efeitos.

- **Exame citado: ele recortado sobre o exame**, como um fundo verde, com contorno branco fino, no mesmo tamanho e
  posição da câmera. A borda precisa sair limpa (sem pedaço do cenário): olhe quadro a quadro.
- Quando ele aponta ("essa imagem aqui"), o exame surge num **card** onde o dedo indica.
- O dente ou achado citado **marcado no exame** (setas e círculos verdes), na palavra. Quem diz quais dentes marcar é
  ele; nunca escolha por conta própria.
- **Destaque de número** (o dado principal): o número gigante despenca e bate, clarão, a tela treme (de novo no meio da
  palavra), moldura verde; a voz lenta e grave com o impacto. Nenhum estalo solto.
- **Contagem de etapas** ("duas ou três ou quatro sessões"): cartas numeradas entrando na palavra, as incertas
  tracejadas (preset `sessoes-cirurgia`).
- **Só ele na tela por muito tempo**: um zoom seco numa frase e um zoom lento no convite final, no rosto.
- **Quando ele aponta enquanto lista** (o preferido): ele em tela cheia, sem caixa, e cada tópico (cartão branco,
  número em verde) salta da ponta do dedo na palavra e fica até o fim da lista; apontando para cima, entra a caixa de
  título do assunto. Sem zoom nesse trecho. Os gestos e onde pôr cada um se decidem a cada vídeo.
- **Explicação em partes sem ele apontar** (passos, critérios, o que vai acontecer): tela dividida com o preset `passo`: fundo
  quadriculado azul, cabeçalho com o número em verde, itens entrando na palavra (ou o exame no lugar deles) e ele numa
  caixa embaixo, enquadrada no rosto. O cabeçalho diz o que a fala diz ("Passo" só quando são passos).
- **Gancho**: nos primeiros segundos, uma caixa de título no alto com a pergunta ou o termo que prende.
- **Pedido de comentário**, quando ele o fizer: a barra de comentário digitando a palavra.

## Som

- Cada som preso a algo que acontece na tela, no mesmo instante. Som sem nada mudando incomoda: ele percebe.
- Whoosh suave na caixa de título e pop em cada tópico (aprovados), sempre abaixo da voz; o render já os põe.
- A biblioteca tem também os 82 sons que ele ouviu e quis manter, para usar com o tempo (`biblioteca/sons/`, por
  `familia`): escolha pelo momento, variando. Os marcados `"direitos": "duvidoso"`: avise antes de usar.

## Material dele

- Motions odontológicos: `biblioteca/motions/modelos-opus/` (siso, ortognática, quadros animados, encerramento). São
  modelos para os próximos; reaproveitar gasta menos.
- Abertura e cartela: no banco, `3eb0b1e1ff` e `5f7aebb920` (recortadas do publicado; peça os originais).
- Exames chegam em `projetos/<slug>/apoio/`. Corte data, nome e clínica antes de usar.

## Antes de entregar (saúde)

Passe o texto e as imagens pela checagem do CFO (skill `ig-cfo`): consentimento do paciente, exame sem identificação,
print de seguidor sem identificar a pessoa, nada de procedimento ou sangue, sem promessa de resultado. Aponte a dúvida;
nunca mude a fala.

## Ainda em aberto

Cor mais quente (a do publicado), trilha, formato final (testado só em 720p).

## Como fazer

- Legenda e títulos: `edicao.legenda.estilo: "destaque"`, `titulos` e `y` (`etapas/09-legenda.md`).
- Recorte: `uv run ferramentas/recorte.py <slug>`; a cena: `uv run ferramentas/cenas.py <slug> <plano> recorte --fundo
  <vídeo do exame>`. Número: `cenas.py <slug> <plano> numero --texto 14` (só a imagem: a voz lenta e o impacto ainda não
  têm ferramenta).
- Zooms: `inserts.ator_planos[<plano>]` = `zoom_seco` ou `zoom_lento`.
- Etapas: o plano como Motion tela cheia com o preset `sessoes-cirurgia`; em `tempos`, o instante de cada palavra.
- Abertura e cartela: o render não as junta; concatene com o ffmpeg depois do render.
- Tópicos apontados: `legenda.titulos` com `x`, `numero` e `sobra` (`etapas/09-legenda.md`). Cortes com
  `pausa_max` ~1,7: a pausa de quem está apontando é parte da cena (o padrão 0,15 a cortaria).
- Passo a passo: `etapas/06-motions-e-elementos.md`. Gancho: `legenda.titulos`. Comentário: o elemento
  `palavra_manychat` na direção; no CFO, confirme o que a pessoa recebe no direct (nunca avaliação ou diagnóstico).
