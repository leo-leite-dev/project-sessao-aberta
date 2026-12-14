# Operação do piloto privado (procedimento, não autorização)

## Estado desta revisão

Nenhuma homologação real foi executada ou autorizada por este documento. O padrão
continua sendo local e sem rede. `--live` é uma capacidade manual do CLI, não um
serviço autenticado; não pode ser exposto por site, endpoint, tarefa agendada,
atalho público ou automação.

## Papéis e pré-condições

1. A Infinity solicita por escrito a janela de homologação, fontes/IDs permitidos,
   objetivo e limite de cota. O responsável pelo projeto aprova ou recusa a janela.
2. Um operador designado executa o comando em máquina/servidor controlado, usando
   uma conta de sistema individual com ACL restrita. O CLI ainda não autentica
   operador: até existir autenticação integrada, a conta e o controle de acesso
   da máquina são a barreira interna. Não compartilhar a sessão nem o processo.
3. O responsável injeta uma credencial própria do projeto em secret manager ou no
   ambiente efêmero do processo. Nunca gravar em código, `.env` versionado,
   fixture, navegador, linha de comando, chat ou log; não usar credencial do YouDJ.
4. Antes de cada janela, confirmar com a documentação vigente do Google os custos
   por endpoint, cotas concedidas e políticas de retenção. A política local de
   simulação usa `search.list=100`, `videos.list=1`, até 3 páginas de até 50 IDs,
   e teto de 350 unidades por instância. Esses valores são apenas um guardrail de
   software, não orçamento aprovado nem confirmação da cota atual.
5. O transporte HTTP do piloto hoje aceita apenas uma chamada `videos.list` para
   a allowlist exata de cinco IDs, sem paginação e sem retry. O teto configurável
   `SESSAO_ABERTA_YOUTUBE_MAX_UNITS` tem padrão 1 e recusa valores inválidos; uma
   chamada custa 1 unidade no modelo atual do código. A descoberta paginada usa
   exclusivamente o adaptador simulado e precisa de implementação/avaliação
   separada antes de qualquer transporte real.

## Execução autorizada

Somente após todas as aprovações acima, no processo isolado:

```powershell
$env:SESSAO_ABERTA_YOUTUBE_MAX_UNITS = "1"
# A credencial já deve ter sido injetada no processo pelo mecanismo aprovado.
py -3 -m sessao_aberta.private_pilot --live
Remove-Item Env:SESSAO_ABERTA_YOUTUBE_MAX_UNITS
```

Não configurar a credencial diretamente no terminal/histórico. Preferir injeção
por secret manager que não exponha o valor ao histórico e limpe o segredo ao
encerrar o processo. Se a aprovação não
especificar um teto, não executar. Falha, timeout, resposta inválida ou cota
esgotada encerra sem retry. Saída e logs não devem registrar chave nem payload.

## Reversão e incidente

- Interromper a janela; não repetir `--live` para “ver se passou”.
- Remover a credencial do ambiente/processo e revogar/rotacionar a chave se houver
  exposição, uso inesperado ou dúvida sobre o escopo.
- Desabilitar a janela no secret manager/ACL e registrar apenas operador, horário,
  motivo, endpoint e resultado redigido.
- Não publicar nem promover os resultados. Retornar para o preview local por
  `py -3 -m sessao_aberta.private_pilot`, que não lê a credencial nem abre rede.

## Bloqueios ainda reais

- Aprovação escrita da Infinity e do responsável do projeto para homologação.
- Identidade do operador ainda não é autenticada pelo CLI; requer ACL individual
  da máquina nesta fase ou autenticação antes de qualquer endpoint compartilhado.
- Conta de API, chave própria, orçamento e confirmação das políticas vigentes.
- Implementação e autorização separadas para qualquer busca real paginada.
- QA independente e aceite do Léo; este procedimento não os substitui.
