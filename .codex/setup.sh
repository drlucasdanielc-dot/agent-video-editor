#!/bin/bash
# Setup do ambiente para o agent-video-editor no Codex
set -e

echo "=== Instalando dependências do sistema ==="
apt-get update -qq
apt-get install -y -qq ffmpeg curl

echo "=== Instalando uv ==="
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"

echo "=== Instalando Node.js (para o render) ==="
curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
apt-get install -y -qq nodejs

echo "=== Instalando dependências do render ==="
cd render && npm install --silent && npm run build --silent && cd ..

echo "=== Instalando Playwright e navegadores ==="
uv run --with playwright playwright install chromium --with-deps

echo "=== Pronto! ==="
echo "Comandos disponíveis:"
echo "  uv run ferramentas/preparar.py <video>   → prepara um vídeo novo"
echo "  uv run ferramentas/servidor.py           → inicia o app de revisão em localhost:8719"
echo "  uv run ferramentas/render.py <slug>      → renderiza o projeto"
echo "  uv run ferramentas/render.py previas-motions → gera previews dos presets"
