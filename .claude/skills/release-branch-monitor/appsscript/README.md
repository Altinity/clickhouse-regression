# MasterCI Monitor — Google Apps Script web app

Web app que mostra as duas tabelas de falhas (Stateless/Integration + Regression) e o veredito
para um branch de release, consultando **direto** o banco de CI da Altinity + a GitHub API.
É o `branch_matrix.py` (Steps 1–4) portado pra Apps Script.

Arquitetura: GAS roda nos servidores do Google e alcança o banco porque o host
`github-checks.internal.tenant-a.staging.altinity.cloud:8443` é **público** e tem **cert TLS válido**
(ZeroSSL) — sem proxy, sem gambiarra de certificado.

## Páginas

- **Home** (`?` sem parâmetros) — tabela de saúde de todas as branches de release: por branch, semáforo
  (🔴 BLOCK / 🟡 WARN / 🟢 OK), contadores (Consistent, Recent reg em destaque; Flaky, Isolated) e um
  mini-heatmap das últimas N runs. Clicar numa branch abre o detalhe.
- **Detalhe** (`?branch=antalya-25.8`) — as duas tabelas completas + veredito (o que já tínhamos).

## Arquivos

- `Code.gs` — servidor: roteamento (`doGet`), resolve runs (GitHub), matrizes (DB), classificação,
  resumo por branch guardado nas Script Properties (`storedSummaries`/`refreshBranches`, chaves `home:<branch>`), gatilho de 6 h (`refreshHome`/`installTrigger`), carga das branches em paralelo (`loadBranches`/`UrlFetchApp.fetchAll`) e geração de HTML das duas páginas.
- `Home.html` — página inicial: um card por branch (status, contadores, heatmap das runs).
- `Index.html` — página de detalhe: form branch/N/exclude, cards de veredito (clicar filtra), abas
  *Summary / Stateless+Integration / Regression / Runs*, busca por nome e filtro por veredito.
  É um *template* que recebe `initBranch`/`initLast`/`appUrl` do `doGet`.
- `Styles.html` — CSS compartilhado (claro/escuro), incluído nas duas páginas via `<?!= include('Styles') ?>`.
- `appsscript.json` — manifest: scope de requisição externa + web app restrito à organização.

## Deploy (manual, ~5 min)

1. Acesse <https://script.google.com> → **Novo projeto**.
2. Em **Configurações do projeto** (engrenagem), marque **"Mostrar o arquivo de manifesto appsscript.json"**.
3. Cole o conteúdo de cada arquivo:
   - Arquivo `Code.gs` (já existe por padrão) → cole `Code.gs`.
   - **+ → HTML**, nomeie **`Index`** → cole `Index.html`.
   - **+ → HTML**, nomeie **`Home`** → cole `Home.html`.
   - **+ → HTML**, nomeie **`Styles`** → cole `Styles.html`.
   - Arquivo `appsscript.json` → cole `appsscript.json`.
4. **Configurações do projeto → Propriedades do script → Adicionar propriedade:**
   - `CH_CI_PASSWORD` = senha do usuário `robot` do banco de CI. **(obrigatória)**
   - `GITHUB_TOKEN` = **(opcional)** token GitHub. O repo `Altinity/ClickHouse` é público, então o app
     funciona sem token (limite de 60 req/h por IP, compartilhado no egress do Google — pode dar `403`
     esporádico). Com token, são 5000 req/h só seus. Fine-grained mais simples: *Repository access →
     "Public repositories (read-only)"* (sem aprovação da org). Classic: scope `public_repo`.
     Obs.: a home faz 1 chamada GitHub **por branch**, então com várias branches o token passa a valer mais a pena.
   - `BRANCHES` = **(opcional)** lista CSV das branches na home, na ordem dos cards. Sem essa property, a home
     mostra `antalya-26.6, antalya-26.3, antalya-25.8, stable-26.3, stable-25.8, antalya-26.8`
     (`DEFAULT_BRANCHES` no `Code.gs`). Se a property existir, ela substitui essa lista.
5. **Implantar → Nova implantação → Tipo: App da Web.**
   - *Executar como*: **Eu** (assim os segredos ficam do lado servidor).
   - *Quem tem acesso*: **Pessoas na organização** (mesmo domínio Google).
6. Autorize os escopos no primeiro deploy. Abra a URL gerada.
7. **Gatilho de atualização (uma vez):** no editor, selecione a função **`installTrigger`** e clique em **Executar**.
   Ela cria o gatilho que roda `refreshHome` a cada 6 h (confira em **Acionadores**, o ícone de relógio).
   Rodar de novo não duplica: ela apaga o gatilho anterior antes de criar outro.

> Alternativa via [`clasp`](https://github.com/google/clasp): `clasp create --type webapp`, copie os arquivos
> para a pasta, `clasp push`, depois configure as Script Properties e implante pela UI.

## Uso

A URL sem parâmetros abre a Home; clique num card para ver o detalhe da branch. No detalhe, ajuste **Branch / Last N / Exclude** e clique **Refresh**.
Legenda das células: **✗** falhou · **✓** passou · **·** não rodou. Um **✗** é link para o relatório do job
(Stateless/Integration) ou para o job do GitHub (Regression). No *Summary*, clicar num teste abre a aba
dele e destaca a linha.

Atualizar um deploy existente: cole os arquivos novos e use **Implantar → Gerenciar implantações → editar
(lápis) → Versão: Nova versão**, assim a URL continua a mesma.

## Home: dados guardados e atualização

- A Home lê o resumo de cada branch das Script Properties (chave `home:<branch>`), então abre na hora.
  O gatilho recalcula tudo a cada 6 h; o botão **Refresh** recalcula na hora (~10 s).
- Cada card mostra **Updated** (quando aquele resumo foi calculado). Se uma atualização falha, o card
  continua com o último resultado bom e mostra o aviso **⚠ Refresh failed**; a mensagem completa fica no tooltip.
- Só **Last N = 6** é guardado. Outro valor de N é calculado na hora e não é gravado.
- Branch nova na lista é calculada na primeira abertura; branch removida tem o registro apagado pelo gatilho.

## Notas / limites

- **Última tentativa**: a Tabela 2 conta só o último `job_retry` (cenário consertado em rerun não conta como falha).
- **Passou vs não-rodou**: distinção real (vem das linhas `OK` do DB), diferente do report HTML.
- **CVEs**: não incluídos (não estão no DB; só no report HTML).
- Se a URL der erro de conexão ao DB, o egress do Google pode estar bloqueado por allowlist de IP no host
  (improvável — testado público). O erro aparece na tela (vem do `muteHttpExceptions`).
- Segurança: com *Executar como = Eu*, qualquer pessoa da org que abrir vê os dados de CI (não a senha, que
  fica nas Script Properties do lado servidor).
