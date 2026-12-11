// O botão "Celular": abre por um tempo a página dos vídeos prontos para baixar no celular pelo wifi (ferramentas/celular.py).
import { ICONE, aviso, enviar, esc } from './comum.js'

export async function abrirCelular() {
  let c
  try {
    c = await enviar('POST', '/api/celular')
  } catch (e) {
    return aviso(e.message, 'erro')
  }
  const fundo = document.createElement('div')
  fundo.className = 'modal-fundo'
  const min = Math.max(1, Math.round(c.restam / 60))
  fundo.innerHTML = `<div class="modal" role="dialog" aria-modal="true">
    <button type="button" class="modal-fechar" data-fechar aria-label="Fechar" title="Fechar">${ICONE.fechar}</button>
    <h2>Vídeos no celular</h2>
    <p>Com o celular no <b>mesmo wifi</b> deste computador, aponte a câmera para o código ou digite o endereço. Lá estão os vídeos prontos (os do Exportar final), as legendas e o botão para enviar um vídeo gravado no celular (ele chega aqui no app, e só vira vídeo quando você mandar criar).</p>
    <div class="celular-qr">${c.qr || ''}</div>
    <p class="celular-url"><code>${esc(c.url)}</code></p>
    <p class="celular-aviso">Desliga sozinho em ${min} min. O endereço é secreto: não mande para ninguém. Na primeira vez, o Windows pode perguntar se libera a rede: escolha “Redes privadas”.</p>
    <div class="modal-acoes"><button type="button" class="botao" data-fechar>Fechar (continua ligado)</button><button type="button" class="botao botao-coral" data-desligar>Desligar agora</button></div>
  </div>`
  const fechar = () => fundo.remove()
  fundo.addEventListener('click', async (e) => {
    if (e.target.closest('[data-desligar]')) {
      try {
        await enviar('DELETE', '/api/celular')
        aviso('Desligado', 'ok')
      } catch (err) {
        aviso(err.message, 'erro')
      }
      fechar()
    } else if (e.target.closest('[data-fechar]') || e.target === fundo) fechar()
  })
  document.body.append(fundo)
}
