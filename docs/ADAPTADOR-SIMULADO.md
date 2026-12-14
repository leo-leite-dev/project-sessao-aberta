# Conector de descoberta com transporte simulado

## Transporte e execução controlada

`sessao_aberta.youtube_http_transport.YouTubeDataHttpTransport` é o transporte HTTP servidor-side real, mas fica **desligado por padrão**. Para executar uma chamada, o chamador precisa habilitar o transporte, passar o sinal de comando explícito do piloto e injetar a credencial em memória. O único acionamento implementado é o CLI local `sessao_aberta.private_pilot`; não há endpoint público, tarefa agendada ou acionamento automático.

O transporte só aceita `videos.list`, `part=snippet,status,contentDetails` e o conjunto exato dos cinco IDs allowlisted do piloto privado. Faz uma chamada por instância, sem paginação, fallback ou retry. A chave segue apenas no header `x-goog-api-key`, nunca na URL; redirecionamentos HTTP são desabilitados para não encaminhar esse header a outro host. O CLI não aceita chave como argumento: só no ramo `--live` lê `SESSAO_ABERTA_YOUTUBE_API_KEY` do ambiente do processo, recusa valor ausente e não imprime/loga a credencial. Nenhum arquivo do YouDJ é consultado. A opção `--live` é o sinal explícito do operador após comando manual da Infinity; o CLI não autentica a identidade do operador.

Preview local, padrão e sem leitura do ambiente:

```powershell
py -3 -m sessao_aberta.private_pilot
```

Para gerar a única visão HTML autocontida do mesmo preview, sem abrir navegador, servidor ou conexão externa:

```powershell
py -3 -m sessao_aberta.private_pilot --view
```

O comando grava `private-pilot-preview.html` na raiz local e não sobrescreve um arquivo existente. A página usa as fixtures de reprodução e botões de simulação; não contém `iframe`, mídia ou script remoto. Os quatro cards editoriais têm ação explícita `Abrir no YouTube`, oculta atrás do opt-in; somente ela navega, para URL oficial construída de ID validado, em nova guia, com `noopener noreferrer` e sem referrer. Abertura automática não existe. Use o roteiro de teclado/mobile em `docs/ROTEIRO-QA-PLAYER-INFINITY.md`.

Para atualizar explicitamente o HTML já gerado, use `py -3 -m sessao_aberta.private_pilot --refresh-view`. A página mantém o catálogo padrão fictício e oferece um botão de opt-in local para revelar, na mesma visão, os quatro títulos oficiais filtrados da amostra do piloto. O link do vídeo é uma ação deliberada; os links das fontes editoriais continuam em campos de texto copiáveis. A URL é testada offline com interceptação de navegação; playback e acesso real não fazem parte da demo. A amostra está em `fixtures/pilot-editorial-sample.json`, separada de `fixtures/catalog-samples.json`.

`--live` é reservado à execução manual autorizada pela Infinity; não foi executado neste lote:

```powershell
py -3 -m sessao_aberta.private_pilot --live
```

Os testes de transporte injetam um opener fictício e resposta JSON inventada. Assim testam URL, header, allowlist, chamada única e estado desligado sem abrir socket. A view do preview é verificada por estrutura HTML, seleção offline da amostra, URL oficial por ID validado, atributos seguros de navegação, teclado/foco, breakpoints e ausência de mídia/requests automáticos. O teste offline captura o destino do link no HTML sem resolvê-lo nem abri-lo; nenhum teste acessa o YouTube nem reproduz vídeo.

Nota desta rodada: a tentativa de automação com Edge foi interrompida quando a nova guia do navegador iniciou carregamentos próprios de recursos do MSN; ela não clicou nem navegou para nenhum destino do YouTube. A validação de destino ficou restrita ao interceptor de teste offline acima; não é evidência de navegação real.

## Conector de descoberta simulado

`sessao_aberta.youtube_api_adapter.OfficialYouTubeAdapter` implementa a lógica de requisição, mas não implementa HTTP. Recebe um transporte `get(path, params)` injetado; os testes usam apenas `FixtureTransport`/`StaticTransport` e `fixtures/youtube-api-fixtures.json`, todos fictícios. Não há URL, chave, socket ou fallback de rede neste conector.

O seam público é `discover_ids(source_id)`: aceita apenas uma chave presente em `approved_sources`, busca vídeos do canal associado com `search.list` (`type=video`), limita páginas, deduplica IDs e os confere em lotes com `videos.list`. Só retorna IDs que ainda aparecem nos detalhes como públicos e pertencentes ao canal allowlisted. ID ausente em `videos.list` (por exemplo, removido), vídeo privado e ID de outro canal ficam fora. Os IDs retornados são candidatos para revisão; não são aprovados como filmes nem inseridos automaticamente no catálogo.

A consulta não envia `regionCode`, não usa `videoType=movie` e não usa categoria genérica. Preço, região e incorporação não integram o conector nem o filtro editorial. A busca pública do catálogo continua separada.

Falhas da descoberta simulada são expostas como `QuotaExhausted`, `AdapterTimeout`, `InvalidResponse` e `ApiRequestFailed`. Cota esgotada não aciona busca alternativa. Limite de página/tamanho reduz o volume máximo de chamadas; o limite de páginas corta paginação mesmo se houver `nextPageToken`.

## Rodar sem rede

Requer Python 3.11+:

```powershell
py -3 -m unittest discover -s tests -v
```

Os testes cobrem transporte desligado, exigência de comando explícito, chave ausente, header sem vazamento na URL, IDs allowlisted, chamada única sem retry, além de busca simulada, paginação, deduplicação, conferência de IDs/canal/status público, remoção, cota, timeout e resposta inválida. `tests/test_catalog.py` continua cobrindo separadamente o filtro editorial e estados de preço/reprodução.

## Operação, orçamento e manutenção

O procedimento de janela privada, papéis, injeção de credencial, limites de cota,
reversão e bloqueios está em `docs/OPERACAO-PILOTO-PRIVADO.md`. A retenção técnica
e revalidação estão em `sessao_aberta/catalog_maintenance.py`; os snapshots são
mínimos, separados da anotação editorial e eliminados ao vencer o prazo local de
até 30 dias. Essa janela é um guardrail conservador da implementação, não
substitui a confirmação das políticas vigentes do Google antes de uso real.

O fluxo editorial independente está em `sessao_aberta/editorial_workflow.py`.
Não usa IA nem payload da API para inferir filme/direitos: aprovação requer
evidência humana, fonte HTTPS, data, operador e justificativa. Correção de link
suspende o item para nova revisão.

## Bloqueios antes de conectar uma API de teste

- A Infinity e o responsável pelo projeto precisam aprovar por escrito a janela,
  fontes, IDs e teto. O operador ainda depende da ACL individual da máquina:
  o CLI não autentica identidade e não deve ser exposto por endpoint/agendamento.
- O responsável precisa injetar credencial própria por mecanismo seguro no
  processo. Não colocar chave em chat, fixture, navegador, URL ou logs.
- Confirmar políticas atuais e custo/cota no projeto real. A simulação limita
  `search.list` a 3 páginas de até 50 IDs, deduplica por ID, limita o orçamento
  por instância (padrão 350 unidades) e não repete a fonte na mesma instância.
  O transporte real existente continua restrito a uma única chamada `videos.list`
  para a allowlist fixa do piloto, com orçamento configurável de uma unidade por
  padrão; a busca paginada real não está implementada.
- Fazer QA independente em homologação autorizada. Esta entrega não executou QA,
  não conectou API, não ativou player e não constitui aceite.
