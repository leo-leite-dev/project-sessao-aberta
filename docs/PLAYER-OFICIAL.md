# Player oficial — componente preparado, ainda não homologado

`private-pilot-preview.html` permanece offline e inalterado. Não carrega este
componente, não abre mídia e continua usando apenas simulação.

O módulo `sessao_aberta/private_official_player.js` prepara um caminho opt-in para
uma página privada futura:

- `enabled` e `privatePilotAuthorized` começam `false`;
- exige elegibilidade editorial e upload público verificados, além de ID no
  formato de vídeo esperado;
- cria o iframe somente em clique confiável (`event.isTrusted`), nunca no load;
- usa domínio oficial `youtube.com`, controles visíveis, autoplay desligado,
  título acessível, fullscreen e referrer policy restritiva;
- não intercepta, sobrepõe nem altera identidade, anúncios, recomendações ou
  restrições do player;
- cleanup remove listener e iframe. Sem embed, a resolução existente mantém o
  fallback oficial sob ação explícita e nunca promete disponibilidade/preço.

O módulo não foi ligado à prévia nem executado contra um player. Não ativar os
flags no build desta demo. Integração em servidor/página privada, controles de
autorização e QA de navegador continuam dependentes de autorização específica e
QA independente. Região, cobrança e disponibilidade desconhecidas continuam
sendo estados informativos de reprodução, não critérios de elegibilidade.
