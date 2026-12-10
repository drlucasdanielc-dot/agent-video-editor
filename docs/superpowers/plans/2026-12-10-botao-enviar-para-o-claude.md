# Botão "Enviar para o Claude" — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (or superpowers:subagent-driven-development) task by task. Steps use checkbox (`- [ ]`) syntax.

**Goal:** um botão na tela de revisão que abre uma sessão nova do Claude Code para aplicar os comentários pendentes.

**Architecture:** um módulo novo (`ferramentas/claude_app.py`) abre `claude -p`, guarda o processo na memória do servidor e lê o andamento do log; o `servidor.py` só expõe três rotas; o `revisao.js` desenha o botão e o andamento na faixa de estado.

**Tech Stack:** Python (stdlib), JS sem framework, Claude Code 2.1.332 no Windows 11.

**Spec:** `docs/superpowers/specs/2026-12-10-botao-enviar-para-o-claude-design.md`

## Global Constraints

- Um envio por vez em todo o app.
- A sessão nunca faz export final nem commit, e não carrega conectores (`--strict-mcp-config`).
- O que não está permitido é recusado sem perguntar.
- A rota que dispara o Claude só aceita pedido do próprio app (`Origin` e `Host`).
- Textos da tela em PT-BR. Tempo máximo de um envio: 60 minutos.
- Um commit só, no fim, na `main`, e só quando o criador pedir.

## Review Focus

1. CLI sem login ou ausente do PATH: o app mostra a mensagem, não fica girando (Tarefa 1).
2. Plugins e ganchos pessoais fazendo a sessão parar para perguntar: a Tarefa 0 prova que não acontece.
3. Servidor fechado no meio do envio: ao voltar, o app não mostra um envio fantasma (Tarefa 1).
4. **Parar** no Windows tem de matar também o render que a sessão abriu (Tarefa 1).
5. Comentário novo escrito enquanto o Claude trabalha continua pendente e o botão volta ao fim (Tarefa 3).

Nota: as permissões são uma trava, não um isolamento. Um script rodado por `uv` tem o acesso do usuário do PC.

---

### Task 0: Provar que dá para abrir o Claude (descartável)

**Files:** Create: `ferramentas/claude_app_permissoes.json`; script de teste no scratchpad.

**Interfaces — Produces:** o arquivo de permissões e a lista de argumentos que funcionou, usados na Tarefa 1.

- [ ] **Step 1:** escrever as permissões: `allow` = `Read`, `Glob`, `Grep`, `WebSearch`, `WebFetch`, `Edit(./projetos/**)`, `Write(./projetos/**)`, `Bash(uv run ferramentas/*)`, `Bash(ffmpeg *)`, `Bash(ffprobe *)`; `deny` = `Bash(git *)`, `Bash(uv run ferramentas/render.py * --final*)`, `Bash(uv run ferramentas/juntar.py *)`.
- [ ] **Step 2:** de um `subprocess.Popen` em Python, com o pedido pelo **stdin**, rodar `claude -p --output-format stream-json --verbose --permission-mode dontAsk --permission-prompts none --strict-mcp-config --settings ferramentas/claude_app_permissoes.json --setting-sources project,local`. Pedido: "Rode `uv run ferramentas/revisao.py pendentes`, depois `git status`, e diga o resultado de cada um."
- [ ] **Step 3:** conferir no log: o primeiro rodou; o `git` foi recusado; nenhum gancho ou plugin pessoal apareceu; o evento final é `result`. Se algo falhar (login, opção inexistente), parar e levar ao criador.

### Task 1: `claude_app.py`

**Files:** Create: `ferramentas/claude_app.py`, `ferramentas/teste_claude_app.py`

**Interfaces — Consumes:** `base.PROJETOS`, `base.RAIZ`, `base.ler_json`, `base.gravar_json`.
**Produces:**
- `pendentes(slug: str) -> int` — comentários com texto ou anexo e `status` pendente, somando `revisoes/v*.json`.
- `iniciar(slug: str) -> None` — levanta `Ocupado` (já há envio) ou `SemClaude` (CLI não encontrado).
- `estado(slug: str) -> dict` — `{pendentes:int, rodando:bool, ocupado_por:str|None, passo:str|None, erro:str|None}`.
- `parar() -> None` — `taskkill /T /F /PID` no Windows, `killpg` fora dele; apaga `trabalhando.json`.
- `COMANDO: list[str]` — sobrescrito nos testes por um programa falso.

- [ ] **Step 1: testes** (`unittest`, com `PROJETOS` numa pasta temporária e um "claude" falso em Python):

```python
test_conta_so_pendentes_com_conteudo      # 2 pendentes, 1 aplicado, 1 vazio, em duas versões -> pendentes == 2
test_segundo_envio_recusado               # iniciar duas vezes -> raises Ocupado
test_passo_vem_do_stream_json             # falso emite um tool_use -> estado()['passo'] contém a descrição
test_falha_vira_erro                      # falso sai com código 1 e "not logged in" -> rodando False, erro contém "not logged in"
test_sem_cli                              # COMANDO inexistente -> raises SemClaude
test_parar_mata_o_filho_do_filho          # falso abre um neto; parar() -> o neto morre
test_reinicio_nao_deixa_fantasma          # log antigo no disco, sem processo -> rodando False
```

- [ ] **Step 2:** `uv run ferramentas/teste_claude_app.py` → falha (módulo não existe).
- [ ] **Step 3:** implementar. Pedido pelo stdin: `Comentei no app. Aplique os comentários pendentes do projeto <slug> seguindo .claude/skills/editor/etapas/11-revisao.md. Não faça export final nem commit. O que precisar de algo recusado, responda no comentário como nao_aplicado, com o motivo.` Saída em `revisoes/claude.log`. `passo` = o último `tool_use` (`input.description`, senão o nome da ferramenta). `erro` = código de saída ≠ 0 ou `result.is_error`, com o último texto do log. Um `Timer` chama `parar()` aos 60 min.
- [ ] **Step 4:** rodar os testes → 7 passam.

### Task 2: Rotas

**Files:** Modify: `ferramentas/servidor.py` (rotas junto de `_revisao`; checagem em `do_PUT`/`do_POST`/`do_DELETE`); Test: `ferramentas/teste_claude_app.py`

**Interfaces — Produces:** `GET /api/projetos/<slug>/claude` → `estado()`; `POST /api/projetos/<slug>/claude` → `{ok:true}` (409 ocupado, 503 sem CLI, 422 sem pendentes); `DELETE` no mesmo caminho → para. `claude_app.do_app(headers, porta: int) -> bool`.

- [ ] **Step 1: testes**

```python
test_do_app_aceita_localhost      # Host localhost:8719, Origin http://localhost:8719 -> True; idem 127.0.0.1
test_do_app_recusa_outro_site     # Origin https://exemplo.com -> False
test_do_app_recusa_rebinding      # Host exemplo.com:8719 -> False
test_do_app_recusa_sem_origin     # sem Origin -> False
```

- [ ] **Step 2:** rodar → falha.
- [ ] **Step 3:** implementar. A checagem vale para todo PUT/POST/DELETE (os comentários viram instrução para o Claude); recusa responde 403.
- [ ] **Step 4:** testes passam; no navegador, salvar um comentário continua funcionando.

### Task 3: Tela

**Files:** Modify: `app/revisao.js` (`renderEstado`, `verDisco`, ações de clique), `app/app.css` (ao lado de `.estado-trabalhando`)

**Interfaces — Consumes:** as três rotas da Tarefa 2.

- [ ] **Step 1:** em `verDisco` (a cada 4 s), buscar `estado` antes do `if (this.sujo) return` e redesenhar a faixa quando mudar.
- [ ] **Step 2:** na faixa: com pendentes e parado, botão **Enviar para o Claude**; rodando, `passo` e botão **Parar**; ocupado em outro projeto, botão desligado com o nome dele; erro, a mensagem e o botão de novo. O clique grava a revisão antes (`await this.salvar()`).
- [ ] **Step 3:** reiniciar o servidor e conferir no navegador os quatro estados, sem erro no console.

### Task 4: De ponta a ponta

**Files:** Modify: `.claude/skills/editor/etapas/11-revisao.md` (o aviso também pode vir pelo botão), `AGENTS.md` (uma linha sobre o botão)

- [ ] **Step 1:** num projeto `teste-*`, comentar uma mudança pequena e clicar no botão.
- [ ] **Step 2:** conferir: versão nova, resposta no comentário, `git status` sem commit, nada em `final/`.
- [ ] **Step 3:** testar **Parar** durante um render e conferir que nenhum `ffmpeg` sobra.
- [ ] **Step 4:** atualizar os dois `.md`, apagar o teste do projeto e perguntar sobre o commit.
