"""Pacote local dos 14 efeitos visuais sobre o ator para o agent-video-editor."""

from .grupo1 import EFEITOS_GRUPO1
from .grupo2 import EFEITOS_GRUPO2
from .grupo3 import EFEITOS_GRUPO3

CATALOGO = [
    ("01", "carrossel-vertical", "Carrossel Vertical", "Colunas de cards em parallax vertical atrás do ator recortado"),
    ("02", "palavras-rabiscadas", "Palavras Rabiscadas", "Contorno desenhado à mão na silhueta + rabiscos e palavras tremendo"),
    ("03", "fila-de-clones", "Fila de Clones", "Cópias do ator abrindo em leque para os lados com profundidade"),
    ("04", "chuva-de-comentarios", "Chuva de Comentários", "Balões de perguntas/comentários flutuando atrás do ator"),
    ("05", "tela-dividida-3", "Tela Dividida em Três", "Faixas sincronizadas com barra de timeline e cortes múltiplos"),
    ("06", "corte-de-lamina", "Corte de Lâmina", "Corte diagonal brilhante separando a tela em duas metades"),
    ("07", "mergulho-na-letra", "Mergulho na Letra", "Vídeo dentro de letras gigantes com zoom atravessando a letra"),
    ("08", "camadas-explodidas", "Camadas Explodidas", "Perspectiva 3D separando Cenário, Pessoa, Texto e Interface"),
    ("09", "orbita-dupla", "Órbita Dupla", "Cards orbitando em 3D passando atrás e na frente do ator"),
    ("10", "dolly-zoom", "Dolly Zoom", "Efeito Vertigo: fundo dá zoom rápido enquanto o ator permanece fixo"),
    ("11", "antes-depois-diagonal", "Antes e Depois Diagonal", "Linha diagonal com <> revelando tratamento visual e cor"),
    ("12", "tunel-de-videos", "Túnel de Vídeos", "Corredor 3D infinito de cards voando em direção à câmera"),
    ("13", "sumir-com-o-vento", "Sumir com o Vento", "Ator se desintegra em partículas sopradas pelo vento"),
    ("14", "corpo-de-codigo", "Corpo de Código / Scanner", "Feixe de scanner transformando a silhueta em matriz de texto/termos"),
]

REGISTRO = {
    **EFEITOS_GRUPO1,
    **EFEITOS_GRUPO2,
    **EFEITOS_GRUPO3,
}
