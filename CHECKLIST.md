# Sessão Aberta | Checklist

Referência histórica das seis etapas antigas. A ordem vigente para a primeira demo está em `ROADMAP.md`; não interpretar os itens abaixo como uma nova ordem.

## Primeira demo privada — estado da revisão atual

- [x] Demo única em `private-pilot-preview.html`: importar fixture local, curadoria manual, busca e filtros, ficha e reprodução simulada, sem API/rede/mídia.
- [x] Teste de código do fluxo completo no HTML gerado, inclusive suspensão até vitrine vazia.
- [ ] QA em navegador/dispositivo: pendente até haver ambiente descartável com bloqueio de egress verificável.
- [ ] QA independente da Infinity e aceite do Léo: pendentes; esta entrega não os declara.

Os itens das seis etapas abaixo preservam o histórico e o escopo futuro; não são critérios de aceite retroativos da demo local.

## Implementação desta rodada — somente desenvolvimento

- **Etapa 2:** adicionados teto configurável de unidades na simulação, limite de
  páginas/tamanho, deduplicação de resultados e bloqueio de repetição da mesma
  fonte por instância; procedimento e reversão em
  `docs/OPERACAO-PILOTO-PRIVADO.md`. A busca paginada real segue desligada e não
  implementada. ACL/autenticação do operador e autorização de homologação ainda
  são dependências.
- **Etapa 3:** fluxo reutilizável em `sessao_aberta/editorial_workflow.py` para
  registro, revisão, aprovação, reprovação, suspensão, correção de link e trilha
  de decisões. A entrega usa regra + revisão manual; IA permanece fora do fluxo.
- **Etapa 5:** preparado `sessao_aberta/private_official_player.js`, com flags
  fechadas e carregamento somente após clique confiável; não está ligado à
  prévia offline. IFrame e navegação reais não foram acionados, e o QA segue
  pendente (`docs/PLAYER-OFICIAL.md`).
- **Etapa 6:** `sessao_aberta/catalog_maintenance.py` separa snapshot técnico
  mínimo das notas editoriais, expira dados em até 30 dias, suspende quando
  vencidos/privados e exige nova revisão humana antes de restaurar. Ainda não há
  persistência/serviço de catálogo nem autenticação de moderação; homologação
  real e QA independente continuam pendentes.

## Etapa 1/6 - Escopo, curadoria e prova do filtro

### Desenvolvimento
- [x] Definir o contrato de elegibilidade: filme completo, upload público comum e origem autorizada com aprovação editorial. Preço, assinatura e disponibilidade regional não são condições para listar. O player oficial aplica restrições. (`docs/CONTRATO-CATEGORIA.md`)
- [x] Definir motivo de exclusão para trailer, teaser, resumo, cena isolada, episódio, clipe musical, compilação, live, republicação sem origem confiável, vídeo cortado/dublado por cima sem prova, ou item da loja do YouTube Filmes. Duração e título são só sinais de triagem.
- [x] Adequar a prova local à regra atual: preço e região não barram a listagem de upload comum autorizado. Cobrir cobrança/preço desconhecido, restrição regional e exclusão explícita da loja do YouTube Filmes. (filtro, fixtures e testes locais; QA formal pendente)
- [x] Criar amostra local fictícia de positivos, negativos parecidos e incertos. Descrever o valor próprio: curadoria e filtros editoriais de filmes, não busca genérica ou clone do YouTube. (`fixtures/catalog-samples.json`)

### QA / Testes
- [ ] Verificar que nenhum caso negativo ou incerto aparece no catálogo fictício e que filmes completos são aceitos sem depender de uma duração fixa.
- [ ] Confirmar que itens sem origem e versões incompletas ficam fora, inclusive com título “filme completo”; preço e região não desclassificam um upload de filme comum já validado.

## Etapa 2/6 - Descoberta de candidatos com a API oficial

### Desenvolvimento
- [x] Criar um adaptador de leitura oficial no servidor com simulação local. Usar canais/coleções autorizados, inclusão editorial por ID e buscas limitadas; não consultar ao digitar na busca pública. (somente simulação local; desenho da integração futura em `docs/ADAPTADOR-SIMULADO.md`)
- [x] Provar localmente descoberta `search.list` (`type=video`) por fonte allowlisted, sem recorte obrigatório de região, e conferência/deduplicação de IDs em `videos.list`. Não exigir `videoType=movie` nem categoria genérica. (transporte e respostas fictícios; nenhuma API real conectada)
- [x] Implementar transporte HTTP servidor-side desligado por padrão, limitado à allowlist do piloto, uma chamada `videos.list` sem retry e chave somente no header. (testes com opener fictício; sem chave nem chamada real)
- [x] Criar CLI local do operador com preview fictício padrão e opção `--live`; recusar credencial ausente e não aceitar chave como argumento. (testado só com ambiente/opener fictícios; sem execução real)
- [ ] Definir procedimento operacional para a Infinity autorizar `--live` e o responsável injetar a credencial própria no processo; não há autenticação do operador no CLI.
- [ ] Acompanhar a cota real do projeto, colocar limites de paginação e atualização, deduplicar por ID e manter credenciais restritas no servidor, fora do código, navegador e logs. Não reutilizar credencial do YouDJ.

### QA / Testes
- [ ] Simular cota esgotada, timeout, resposta inválida, duplicidade e remoção. A busca do catálogo permanece útil sem abrir novas pesquisas no YouTube por visita.
- [ ] Com chave autorizada só em homologação, provar consulta limitada em fontes autorizadas e verificar que duração, categoria, licença, publicidade e embeddable não aprovam um título automaticamente.

## Etapa 3/6 - IA de triagem e revisão editorial

### Desenvolvimento
- [ ] Criar a categoria editorial própria “Filme completo” e a fila privada: candidato, revisar, aprovado, reprovado e suspenso. Cada candidato precisa de operador, fonte/data e evidência de filme completo em upload público comum e autorizado para ir ao público.
- [ ] IA opcional para classificar registros editoriais próprios e fontes licenciadas independentes como provável filme, outro vídeo ou incerto. A Normandy pode ajudar a preparar a amostra e revisar lotes locais; não roda como agente dentro do site nem publica sozinha. Usar só dados autorizados para esse fim, não vídeo, áudio, transcrições, imagens ou dados da API do YouTube para alimentar, treinar ou gerar notas de modelo sem autorização explícita da plataforma.
- [ ] Se não houver fonte adequada, manter regras oficiais e revisão manual. Em qualquer caso, IA não dá aceite nem infere direitos, preço, idioma ou disponibilidade. Priorizar evitar falso positivo sobre aumentar volume de catálogo.

### QA / Testes
- [ ] Medir a lista de candidatos com um conjunto rotulado e casos ambíguos. Exigir revisão para todo item público e zero falsos positivos no conjunto acordado; não transformar essa amostra em promessa de perfeição.
- [ ] Testar nomes enganosos, trailers, versões incompletas, itens da loja e fontes duvidosas. Confirmar que filme completo já aprovado permanece listável com preço desconhecido, cobrança ou restrição regional.

## Etapa 4/6 - Vitrine e filtros para quem quer assistir

### Desenvolvimento
- [ ] Criar identidade original e uma vitrine por prateleiras, títulos completos e destaques editoriais; usar inspiração só na organização de catálogo, não copiar identidade de Netflix ou YouTube.
- [ ] Implementar busca no catálogo e filtros por gênero, ano/década, duração e idioma, dublagem/legenda apenas quando confirmados. Usar metadados de curadoria próprios identificados como tal; se faltarem, mostrar 'não confirmado'.
- [ ] Criar ficha com título, resumo editorial próprio, fonte YouTube, canal, disponibilidade e ação de assistir. Ter estados de carregamento, vazio e falha, sem inserir recomendação de vídeo genérico.

### QA / Testes
- [ ] Validar filtros combinados, busca com acentos, estados vazios, teclado, foco, contraste, desempenho e uso no celular.
- [ ] Confirmar que título/canal de origem e informações editoriais são claramente distintos, e que o layout não altera nem cobre o player.

## Etapa 5/6 - Reprodução oficial e tratamento de restrições

### Desenvolvimento
- [ ] Abrir só o player IFrame oficial, a partir da ação do usuário, mantendo controles, identificação, anúncios e restrições do YouTube. Não baixar, hospedar, recortar, extrair áudio nem ocultar anúncios.
- [ ] Tratar falhas do player, restrição regional, cobrança e incorporação bloqueada. Manter a ficha de um upload comum ainda público, mostrar limitação quando conhecida e oferecer Abrir no YouTube. Suspender removidos, privados e itens sem origem autorizada. Não contornar restrições nem prometer gratuidade.
- [x] Provar offline a resolução entre player oficial sob ação do usuário, link oficial e suspensão, com cenários fictícios; não é implementação do player. (`sessao_aberta/playback_resolution.py`, `tests/test_playback_resolution.py`)
- [x] Integrar essa resolução em uma única visão do preview privado, com controles de teclado e layout mobile-first. Só player/links simulados; sem iframe, mídia ou requests. (`private-pilot-preview.html`, roteiro em `docs/ROTEIRO-QA-PLAYER-INFINITY.md`)
- [ ] Exibir disponibilidade por região e data quando conhecida, sem filtrar o catálogo por ela. Evitar coleta desnecessária e tratar conteúdo infantil de acordo com os requisitos aplicáveis; deixar fora do MVP se não houver fluxo apropriado.

### QA / Testes
- [ ] Checar reprodução oficial, link alternativo, remoção, embed bloqueado e erro de identidade em navegador de teste, sem contornar limitações. Confirmar que trailers ou recomendações do player não passam a ser itens do catálogo.
- [ ] Validar comportamento com falha de rede, teclado e leitor de tela. Sem download, retransmissão, supressão de anúncios ou autoplay indesejado.

## Etapa 6/6 - Manutenção do catálogo e preparação para piloto

### Desenvolvimento
- [ ] Separar dados da API de notas editoriais, renovar ou excluir dados armazenados da API dentro do prazo aplicável e suspender itens desatualizados quando não puder revalidar. Preparar correção de link e remoção editorial.
- [ ] Registrar origem, data da última verificação e justificativa da curadoria de maneira proporcional; mostrar só o necessário. Controlar acesso interno antes de expor moderação.
- [ ] Preparar roteiro de homologação privada, orçamento de API configurável e plano de reversão. Manter piloto sem login de público, pagamentos, chat, uploads, anúncios próprios superpostos ou publicação automática.

### QA / Testes
- [ ] Testar envelhecimento de dados, perda de acesso à fonte, suspensão do título, reinstalação da ficha só após verificação e ausência de segredos em logs.
- [ ] Fazer QA independente ponta a ponta na revisão exata, com amostra de filmes confirmados e bloqueios; liberar piloto externo apenas com autorização, controles e evidência.

## Bugs

Nenhum bug registrado.
