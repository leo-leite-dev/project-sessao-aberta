# Contrato editorial: Filme completo

**Escopo:** catálogo curado de filmes completos publicados como vídeos públicos comuns por canais do YouTube. “Filme completo” é uma categoria editorial própria do Sessão Aberta; não é inferida de `videoType`, categoria, duração ou texto do título. A loja/aluguel/compra do YouTube Filmes não faz parte do catálogo.

## Regra de publicação

Um item só pode aparecer no catálogo quando **todos** os requisitos abaixo estiverem confirmados:

1. É uma obra cinematográfica completa, não trailer, teaser, resumo, cena, episódio, música/clipe, compilação, live ou vídeo genérico.
2. É um upload público comum do YouTube, não uma oferta da loja do YouTube Filmes.
3. A fonte e a autorização para publicar aquela obra foram verificadas editorialmente.
4. A revisão editorial aprovou explicitamente o item, com evidência de completude, natureza do upload e origem autorizada.

Itens candidatos, incertos, reprovados, privados ou removidos não são exibidos. Versões cortadas ou dubladas por cima precisam de confirmação própria de integridade e autorização; sem isso, ficam fora.

## Elegibilidade e reprodução são decisões separadas

Preço/cobrança, país, restrição regional e permissão de incorporação **não são requisitos nem filtros de elegibilidade**. Informação desconhecida também não reprova um upload que cumpriu os quatro requisitos editoriais. O estado de preço, região e embedding, quando conhecido, pertence somente ao estado de reprodução.

O player ou link oficial do YouTube decide se e como o vídeo pode ser reproduzido. A interface pode informar uma limitação conhecida e oferecer “Abrir no YouTube”, mas não contorna bloqueios, não promete gratuidade nem altera o catálogo por causa de falha de reprodução. Anúncios originais e cobrança não são critérios editoriais para retirar o upload comum.

## Sinais que não aprovam nem reprovam por si sós

- Título contendo “filme completo”, duração, categoria genérica do YouTube ou `videoType`.
- Licença declarada pelo YouTube, anúncios, disponibilidade regional ou possibilidade de incorporação.
- Estado de preço, paywall ou resposta do player.
- Um canal conhecido sem evidência de autorização para aquela obra específica.

Esses dados podem orientar triagem ou a experiência de reprodução, mas não substituem a revisão de completude, upload público comum e origem autorizada. Remoção e privacidade são exceções de disponibilidade: conteúdo removido ou privado fica fora.

## Resultados editoriais

- **Aprovado:** todos os requisitos editoriais confirmados; pode integrar “Filme completo”.
- **Reprovado:** evidência de que não atende; registrar motivo.
- **Incerto:** faltam evidências ou há conflito; não exibir até nova revisão.

Motivos de exclusão da prova local: `trailer`, `teaser`, `resumo`, `cena`, `episodio`, `musica`, `clipe`, `compilacao`, `live`, `video_generico`, `origem_nao_confiavel`, `incompleto`, `youtube_filmes_store`, `privado` e `removido`.

## Fronteira de dados e produto

O valor próprio é a curadoria editorial e os filtros aplicados à lista aprovada — não uma busca genérica de vídeos do YouTube. Busca/filtros públicos consultam apenas o catálogo curado. A prova usa registros fictícios locais, sem chamadas à API, scraping ou dados reais do YouTube. Não enviar vídeos, áudios, transcrições ou metadados da API a modelos sem autorização explícita da plataforma. `sessao_aberta.playback_resolution` simula apenas a decisão entre player IFrame oficial, link oficial e suspensão; não implementa player, reprodução nem publicação.
