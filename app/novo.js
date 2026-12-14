// O botão "Novo vídeo" e os cards "Criando…" da página de projetos (ferramentas/novo_video.py).
import { ICONE, aviso, confirmar, enviar, esc, json } from './comum.js'
import { abrirCelular } from './celular.js'

const FASES = { preparando: 'Preparando', editando: 'Editando' }
let enviando = null // {nome, pct}: o envio do arquivo é deste navegador e continua se ele trocar de página

// soltar um arquivo fora de um campo faz o navegador abrir o arquivo e sair do app
for (const tipo of ['dragover', 'drop']) window.addEventListener(tipo, (e) => e.dataTransfer?.types.includes('Files') && e.preventDefault())

export function ligarNovoVideo(tela, aoTerminar) {
  const caixa = document.createElement('div')
  caixa.className = 'novos'
  tela.querySelector('.corpo-projetos').before(caixa)
  let antes = '', ids = null

  let entrada = []
  const html = (lista) => {
    const subindo = enviando ? `<div class="faixa-estado estado-trabalhando"><span class="girando" aria-hidden="true"></span><span class="claude-passo">Enviando “${esc(enviando.nome)}” · ${enviando.pct}% (não feche o app)</span></div>` : ''
    const cards = lista.filter((n) => !(enviando && n.slug === enviando.slug)).map((n) => n.rodando
      ? `<div class="faixa-estado estado-trabalhando" data-slug="${esc(n.slug)}"><span class="girando" aria-hidden="true"></span><span class="claude-passo">Criando “${esc(n.nome)}” · ${FASES[n.fase]}${n.passo ? `: ${esc(n.passo)}` : '…'}</span>
          <button class="botao pequeno" data-novo="parar">Parar</button></div>`
      : `<div class="faixa-estado estado-claude-erro" data-slug="${esc(n.slug)}"><span class="claude-passo" title="${esc(n.erro || '')}">“${esc(n.nome)}” parado${n.erro ? `: ${esc(n.erro)}` : ''}</span>
          <button class="botao pequeno" data-novo="tentar">Tentar de novo</button><button class="botao pequeno" data-novo="descartar">Descartar</button></div>`)
    const doCelular = entrada.map((a) => `<div class="faixa-estado estado-claude" data-arquivo="${esc(a.nome)}"><span class="claude-passo" title="${esc(a.nome)}">Do celular: ${esc(a.nome)} · ${Math.round(a.tam / 1e6)} MB</span>
          <button class="botao pequeno botao-coral" data-novo="usar" ${lista.some((n) => n.rodando) ? 'disabled' : ''}>Criar vídeo</button><button class="botao pequeno" data-novo="tirar">Descartar</button></div>`).join('')
    return `<button class="botao botao-coral" data-novo="criar" ${enviando || lista.some((n) => n.rodando) ? 'disabled' : ''}>${ICONE.mais || '+'} Novo vídeo</button><button class="botao" data-celular title="Baixar os vídeos prontos no celular, pelo wifi">Celular</button>${subindo}${doCelular}${cards.join('')}`
  }

  const ver = async () => {
    const lista = await json('/api/novos', null)
    if (!tela.isConnected || !lista) return
    entrada = (await json('/api/entrada', null)) || []
    const agora = new Set(lista.map((n) => n.slug))
    if (ids && [...ids].some((s) => !agora.has(s))) await aoTerminar() // um pedido virou projeto (ou foi descartado)
    ids = agora
    const novo = html(lista)
    if (novo !== antes) caixa.innerHTML = antes = novo
  }

  caixa.addEventListener('click', async (e) => {
    if (e.target.closest('[data-celular]')) return abrirCelular()
    const b = e.target.closest('[data-novo]')
    if (!b) return
    const slug = b.closest('[data-slug]')?.dataset.slug
    const arquivoCelular = b.closest('[data-arquivo]')?.dataset.arquivo
    try {
      if (b.dataset.novo === 'criar') {
        const pedido = await formulario()
        if (pedido) await subir(pedido, ver)
      } else if (b.dataset.novo === 'usar') {
        const pedido = await formulario(arquivoCelular)
        if (pedido) await enviar('POST', '/api/entrada/usar', { arquivo: arquivoCelular, nome: pedido.nome, briefing: pedido.briefing, estilo: pedido.estilo })
      } else if (b.dataset.novo === 'tirar') {
        if (await confirmar({ titulo: 'Descartar este vídeo do celular?', texto: 'Ele sai da caixa de entrada do computador (o original continua no celular).', ok: 'Descartar', perigo: true })) await enviar('POST', '/api/entrada/descartar', { arquivo: arquivoCelular })
      } else if (b.dataset.novo === 'descartar') {
        if (await confirmar({ titulo: 'Descartar este vídeo?', texto: 'O que já foi preparado vai para a Lixeira.', ok: 'Descartar', perigo: true })) await enviar('DELETE', `/api/novos/${slug}`)
      } else {
        await enviar('POST', `/api/novos/${slug}/${b.dataset.novo}`)
      }
    } catch (err) {
      aviso(err.message, 'erro')
    }
    await ver()
  })

  const relogio = setInterval(() => (tela.isConnected ? ver() : clearInterval(relogio)), 3000)
  ver()
}

/** O recorte 9:16 de um vídeo deitado fica só com 9/16 da altura de largura: abaixo de 600 px a imagem sai borrada (um 1080p deitado, com 608, ainda passa). */
export function avisoDeResolucao(largura, altura) {
  const sobra = Math.round(Math.min(largura, (altura * 9) / 16))
  if (!sobra || sobra >= 600) return ''
  return `Resolução baixa (${largura}×${altura}): no 9:16 sobram ${sobra} px de largura e o vídeo sai borrado. Se tiver o original do celular, use ele.`
}

/** As medidas que o próprio navegador lê do arquivo; sem saber ler o formato, não há alerta. */
function conferirResolucao(arquivo, alvo) {
  alvo.textContent = ''
  if (!arquivo) return
  const v = document.createElement('video')
  v.preload = 'metadata'
  v.onloadedmetadata = v.onerror = () => {
    alvo.textContent = avisoDeResolucao(v.videoWidth, v.videoHeight)
    URL.revokeObjectURL(v.src)
  }
  v.src = URL.createObjectURL(arquivo)
}

function formulario(fixo = null) {
  return new Promise((resolve) => {
    const fundo = document.createElement('div')
    fundo.className = 'modal-fundo'
    fundo.innerHTML = `<form class="modal" role="dialog" aria-modal="true">
      <button type="button" class="modal-fechar" data-fechar aria-label="Fechar" title="Fechar">${ICONE.fechar}</button>
      <h2>Novo vídeo</h2><p>O Claude edita a v1 sozinho. Gasta bem mais crédito que aplicar comentários.</p>
      ${fixo ? `<p>Vídeo do celular: <b>${esc(fixo)}</b></p>` : `<label class="modal-campo"><span>Vídeo bruto (escolha ou arraste)</span><input type="file" name="arquivo" accept=".mp4,.mov,.m4v,.webm" required></label>
      <p class="alerta-resolucao" role="alert"></p>`}
      <label class="modal-campo"><span>Nome curto</span><input name="nome" maxlength="60" placeholder="Siso incluso" required></label>
      <label class="modal-campo"><span>Estilo</span><select name="estilo"><option value="auto">Automático (o Claude escolhe)</option><option value="dramatico">Dramático</option><option value="efeitos">Efeitos sobre o ator</option><option value="colagem">Colagem</option></select></label>
      <label class="modal-campo"><span>Briefing (opcional)</span><textarea name="briefing" rows="3" placeholder="O que destacar, o que evitar…"></textarea></label>
      <div class="modal-acoes"><button type="button" class="botao" data-fechar>Cancelar</button><button class="botao botao-coral">Criar</button></div></form>`
    const fechar = (r) => {
      document.removeEventListener('keydown', tecla, true)
      fundo.remove()
      resolve(r)
    }
    const tecla = (e) => {
      if (e.key === 'Escape') fechar(null)
    }
    fundo.addEventListener('click', (e) => {
      if (e.target.closest('[data-fechar]')) fechar(null) // um clique fora não joga fora o que foi preenchido
    })
    fundo.addEventListener('drop', (e) => {
      e.preventDefault()
      if (e.dataTransfer.files.length && form.elements.arquivo) {
        form.elements.arquivo.files = e.dataTransfer.files
        conferir()
      }
    })
    const form = fundo.querySelector('form')
    const conferir = () => form.elements.arquivo && conferirResolucao(form.elements.arquivo.files[0], form.querySelector('.alerta-resolucao'))
    form.elements.arquivo?.addEventListener('change', conferir)
    form.addEventListener('submit', (e) => {
      e.preventDefault()
      const f = form.elements
      fechar({ arquivo: f.arquivo?.files[0], fixo, nome: f.nome.value.trim(), briefing: f.briefing.value.trim(), estilo: f.estilo.value })
    })
    document.addEventListener('keydown', tecla, true)
    document.body.append(fundo)
  })
}

/** O arquivo vai por XHR para mostrar o quanto já subiu. */
async function subir({ arquivo, nome, briefing, estilo }, ver) {
  const { slug } = await enviar('POST', '/api/novos', { nome, briefing, estilo, arquivo: arquivo.name })
  enviando = { slug, nome, pct: 0 }
  await ver()
  try {
    await new Promise((resolve, reject) => {
      const x = new XMLHttpRequest()
      x.open('POST', `/api/novos/${slug}/video`)
      x.upload.onprogress = (e) => {
        enviando.pct = Math.round((e.loaded / e.total) * 100)
        ver()
      }
      x.onload = () => {
        if (x.status < 300) return resolve()
        let erro = `Erro ${x.status}`
        try { erro = JSON.parse(x.responseText).erro || erro } catch { /* a resposta não é JSON */ }
        reject(new Error(erro))
      }
      x.onerror = () => reject(new Error('O envio parou no meio.'))
      x.send(arquivo)
    })
  } finally {
    enviando = null
  }
}
