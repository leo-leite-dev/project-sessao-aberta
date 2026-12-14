"""Renderiza a demo navegável local em um HTML único e autocontido."""

import json
from pathlib import Path


ROOT = Path(__file__).parents[1]
CATALOG_FIXTURE = ROOT / "fixtures" / "catalog-samples.json"
EDITORIAL_FIXTURE = ROOT / "fixtures" / "private-demo-editorial.json"
BEHAVIOR_SCRIPT = Path(__file__).with_name("private_demo.js")


def load_demo_films() -> list[dict[str, object]]:
    """Combina fixtures de catálogo e notas editoriais sintéticas, sem rede."""
    catalog = json.loads(CATALOG_FIXTURE.read_text(encoding="utf-8"))
    editorial = json.loads(EDITORIAL_FIXTURE.read_text(encoding="utf-8"))
    notes = editorial.get("editorial")
    if not isinstance(catalog, dict) or not isinstance(notes, dict):
        raise ValueError("Fixtures da demo inválidas.")

    films: list[dict[str, object]] = []
    for group in ("approved", "rejected", "uncertain", "demo_candidates"):
        records = catalog.get(group, [])
        if not isinstance(records, list):
            raise ValueError("Grupo de candidatos inválido.")
        for record in records:
            if not isinstance(record, dict):
                raise ValueError("Candidato inválido.")
            film = dict(record)
            film.update(notes.get(str(record.get("id")), {}))
            if "workflow_status" not in film:
                if group == "approved":
                    film["workflow_status"] = "approved"
                elif group == "uncertain":
                    film["workflow_status"] = "review"
                elif film.get("removed") or not film.get("public"):
                    film["workflow_status"] = "suspended"
                else:
                    film["workflow_status"] = "rejected"
            film.setdefault("work_key", str(film["id"]))
            film.setdefault("summary", "Resumo editorial não confirmado.")
            film.setdefault("genres", [])
            film.setdefault("year", None)
            film.setdefault("format", "Não confirmado")
            film.setdefault("language", {"confirmed": False, "name": ""})
            film.setdefault("audio", "Não confirmado")
            film.setdefault("subtitles", "Não confirmado")
            film.setdefault("channel", "Canal não confirmado")
            film.setdefault("source", "Origem não confirmada")
            film.setdefault("source_date", "Não confirmado")
            film.setdefault("evidence", str(film.get("reason", "Sem evidência.")))
            film.setdefault("operator", "Operador não confirmado")
            film.setdefault("playback", {"status": "unknown", "price": "unknown"})
            films.append(film)

    if not films:
        raise ValueError("A demo precisa de registros fictícios.")
    return films


def render_private_demo() -> str:
    """Gera a vitrine/curadoria navegável sem recursos externos."""
    films_json = json.dumps(
        load_demo_films(),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    films_json = (
        films_json.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    behavior = BEHAVIOR_SCRIPT.read_text(encoding="utf-8")
    return (
        _HTML_TEMPLATE.replace("%%DEMO_FILMS%%", films_json)
        .replace("%%BEHAVIOR_SCRIPT%%", behavior)
    )


_HTML_TEMPLATE = """<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; img-src 'none'; media-src 'none'; frame-src 'none'; object-src 'none'; font-src 'none'; base-uri 'none'; form-action 'none'">
  <title>Sessão Aberta — primeira demo privada</title>
  <style>
    :root {
      color-scheme: light;
      --ink: #17313a;
      --muted: #4b6268;
      --paper: #f4f3ed;
      --surface: #fff;
      --line: #c7d2d1;
      --accent: #075e63;
      --accent-strong: #06484c;
      --notice: #fff2cf;
      --notice-ink: #49370b;
      --positive: #165a3d;
      --negative: #8a3030;
      font: 16px/1.55 "Segoe UI", system-ui, sans-serif;
    }
    *, *::before, *::after { box-sizing: border-box; }
    body { margin: 0; background: var(--paper); color: var(--ink); }
    button, input, select { font: inherit; }
    button {
      min-height: 48px;
      border: 2px solid transparent;
      border-radius: .55rem;
      padding: .65rem .95rem;
      color: #fff;
      background: var(--accent);
      font-weight: 700;
      cursor: pointer;
      touch-action: manipulation;
    }
    button:hover { background: var(--accent-strong); }
    button:disabled { cursor: not-allowed; opacity: .58; }
    button.secondary { border-color: var(--accent); color: var(--accent-strong); background: #fff; }
    button.danger { background: var(--negative); }
    button:focus-visible, input:focus-visible, select:focus-visible, a:focus-visible {
      outline: 3px solid #9a5b00;
      outline-offset: 3px;
    }
    a { color: var(--accent-strong); }
    .shell { width: min(100% - 2rem, 76rem); margin-inline: auto; }
    .skip-link { position: absolute; top: -5rem; left: 1rem; z-index: 5; padding: .7rem; color: #fff; background: var(--accent-strong); }
    .skip-link:focus { top: 1rem; }
    .masthead { border-bottom: 1px solid var(--line); background: var(--surface); }
    .masthead-inner { min-height: 4.5rem; display: flex; align-items: center; justify-content: space-between; gap: 1rem; padding-block: .7rem; }
    .brand { display: flex; align-items: baseline; gap: .7rem; font-size: 1.1rem; font-weight: 800; letter-spacing: -.025em; }
    .brand small { color: var(--muted); font-size: .72rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }
    .offline-badge { border: 1px solid #8baead; border-radius: 99px; padding: .3rem .65rem; color: var(--accent-strong); font-size: .82rem; font-weight: 700; white-space: nowrap; }
    main { padding-block: 1.5rem 3rem; }
    .hero { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(15rem, .6fr); align-items: end; gap: 1.5rem; padding: clamp(1.25rem, 4vw, 3rem); border-radius: 1rem; background: #e5efeb; }
    .eyebrow { margin: 0 0 .45rem; color: var(--accent-strong); font-size: .78rem; font-weight: 800; letter-spacing: .09em; text-transform: uppercase; }
    h1 { max-width: 14ch; margin: 0; font-size: clamp(2rem, 6vw, 3.65rem); line-height: 1.05; letter-spacing: -.045em; }
    .hero-copy { max-width: 40rem; margin: .85rem 0 0; color: var(--muted); }
    .hero-note { margin: 0; padding: 1rem; border-left: .25rem solid var(--accent); background: rgba(255,255,255,.72); }
    .navigation { display: flex; flex-wrap: wrap; gap: .55rem; margin: 1.2rem 0; }
    .navigation button[aria-pressed="true"] { color: #fff; background: var(--accent-strong); }
    .status-line { min-height: 1.6rem; margin: .4rem 0 1rem; color: var(--muted); }
    .view-heading { display: flex; flex-wrap: wrap; align-items: end; justify-content: space-between; gap: .5rem 1.25rem; margin: 2rem 0 1rem; }
    .view-heading h2 { margin: 0; font-size: clamp(1.4rem, 3vw, 2rem); letter-spacing: -.025em; }
    .view-heading p { margin: 0; color: var(--muted); }
    .filter-panel, .panel, .detail-panel, .review-card, .film-card, .empty-state { border: 1px solid var(--line); border-radius: .8rem; background: var(--surface); }
    .filter-panel { display: grid; grid-template-columns: minmax(12rem, 2fr) repeat(4, minmax(8rem, 1fr)); gap: .8rem; padding: 1rem; }
    .field { display: grid; align-content: start; gap: .3rem; }
    .field label { font-size: .82rem; font-weight: 750; }
    input, select { width: 100%; min-height: 48px; border: 1px solid #71868a; border-radius: .45rem; padding: .55rem .65rem; color: var(--ink); background: #fff; }
    .shelves { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1rem; margin: 1rem 0 2rem; }
    .shelf { min-width: 0; padding: 1rem; border-radius: .8rem; background: #e9f1ef; }
    .shelf h3 { margin: 0 0 .25rem; font-size: 1rem; }
    .shelf p { margin: 0 0 .6rem; color: var(--muted); font-size: .9rem; }
    .shelf-list { display: flex; flex-wrap: wrap; gap: .4rem; }
    .shelf-list button { min-height: 40px; padding: .45rem .65rem; font-size: .88rem; }
    .film-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1rem; }
    .film-card { display: flex; flex-direction: column; min-width: 0; padding: 1rem; box-shadow: 0 2px 8px rgb(23 49 58 / 5%); }
    .card-topline { display: flex; flex-wrap: wrap; align-items: center; gap: .4rem; }
    .pill { display: inline-flex; align-items: center; min-height: 1.8rem; border-radius: 99px; padding: .2rem .6rem; background: #dcece8; color: #164844; font-size: .75rem; font-weight: 750; }
    .pill.muted { background: #edf0ef; color: #384f54; }
    .film-card h3 { margin: .8rem 0 .35rem; font-size: 1.15rem; line-height: 1.3; }
    .film-card p { color: var(--muted); }
    .film-card .summary { flex: 1; margin: 0 0 .8rem; }
    .meta-line { margin: .2rem 0; font-size: .88rem; }
    .film-card button { width: 100%; margin-top: .8rem; }
    .empty-state { padding: 1.1rem; border-left: .25rem solid #9a7212; background: var(--notice); color: var(--notice-ink); }
    .review-toolbar { display: flex; align-items: end; gap: .8rem; margin-bottom: 1rem; }
    .review-list { display: grid; gap: .75rem; }
    .import-panel { display: flex; flex-wrap: wrap; align-items: center; gap: .7rem 1rem; margin: 1rem 0; padding: 1rem; border: 1px solid var(--line); border-radius: .8rem; background: #e9f1ef; }
    .import-panel p { flex: 1 1 18rem; margin: 0; color: var(--muted); }
    .import-panel [role="status"] { flex-basis: 100%; }
    .panel { padding: 1rem; }
    .review-card { padding: 1rem; }
    .review-card h3 { margin: .6rem 0 .2rem; }
    .review-card p { margin: .3rem 0; color: var(--muted); }
    .evidence-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .35rem 1rem; margin: .75rem 0; }
    .evidence-grid div { min-width: 0; }
    .evidence-grid dt { color: var(--muted); font-size: .74rem; font-weight: 750; text-transform: uppercase; }
    .evidence-grid dd, .detail-grid span { margin: 0; overflow-wrap: anywhere; }
    .review-actions { display: flex; flex-wrap: wrap; gap: .5rem; margin-top: .7rem; }
    .detail-panel { padding: clamp(1rem, 3vw, 1.5rem); }
    .detail-header { display: flex; align-items: start; justify-content: space-between; gap: .8rem; }
    .detail-header h2 { margin: .35rem 0; font-size: clamp(1.5rem, 4vw, 2.3rem); }
    .detail-header h2:focus { outline: 3px solid #9a5b00; outline-offset: 4px; }
    .detail-summary { max-width: 65ch; color: var(--muted); }
    .detail-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .6rem 1.5rem; margin: 1rem 0; }
    .detail-grid p { margin: 0; }
    .detail-grid strong { display: block; font-size: .78rem; text-transform: uppercase; }
    .playback-box { margin-top: 1.2rem; padding: 1rem; border: 1px solid #8baead; border-radius: .65rem; background: #f5faf8; }
    .mock-player { display: grid; min-height: 8rem; place-content: center; justify-items: center; gap: .5rem; margin-top: .7rem; border: 1px dashed #789391; border-radius: .5rem; padding: 1rem; background: #e9f1ef; text-align: center; }
    .mock-player p { margin: 0; }
    .player-mark { width: 2rem; height: 2rem; border: 2px solid var(--accent); border-radius: 50%; }
    .fine-print { color: var(--muted); font-size: .88rem; }
    footer { border-top: 1px solid var(--line); padding-block: 1rem 2rem; color: var(--muted); }
    footer p { margin: .3rem 0; }
    [hidden] { display: none !important; }
    @media (max-width: 850px) {
      .filter-panel { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .film-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    @media (max-width: 600px) {
      .shell { width: min(100% - 1.25rem, 76rem); }
      .masthead-inner { align-items: start; flex-wrap: wrap; }
      .brand { flex-direction: column; gap: 0; }
      .hero { grid-template-columns: 1fr; gap: 1rem; }
      .shelves, .film-grid, .detail-grid, .evidence-grid { grid-template-columns: 1fr; }
      .filter-panel { grid-template-columns: 1fr; }
      .review-toolbar { align-items: stretch; flex-direction: column; }
      .detail-header { flex-direction: column-reverse; }
    }
    @media (prefers-reduced-motion: reduce) {
      *, *::before, *::after { scroll-behavior: auto !important; animation-duration: .01ms !important; transition-duration: .01ms !important; }
    }
  </style>
</head>
<body>
  <a class="skip-link" href="#conteudo">Pular para o conteúdo</a>
  <header class="masthead">
    <div class="shell masthead-inner">
      <div class="brand">Sessão Aberta <small>cinema completo, com curadoria</small></div>
      <span class="offline-badge">Demo privada · offline</span>
    </div>
  </header>
  <main class="shell" id="conteudo">
    <section class="hero" aria-labelledby="titulo-principal">
      <div>
        <p class="eyebrow">Uma vitrine feita por pessoas</p>
        <h1 id="titulo-principal">Histórias inteiras. Escolhas transparentes.</h1>
        <p class="hero-copy">Descubra filmes completos selecionados pela curadoria. Origem, ficha e reprodução ficam separadas — sem busca genérica de vídeos.</p>
      </div>
      <p class="hero-note"><strong>Ambiente de demonstração.</strong><br>Todos os títulos, canais e metadados são fictícios. Busca, revisão e reprodução rodam só nesta página.</p>
    </section>
    <nav class="navigation" aria-label="Áreas da demo">
      <button type="button" data-view-tab="catalog" aria-pressed="true">Vitrine</button>
      <button type="button" data-view-tab="curation" aria-pressed="false">Curadoria</button>
      <button type="button" data-view-tab="about" aria-pressed="false">Como funciona</button>
    </nav>
    <p class="status-line" id="demo-status" role="status" aria-live="polite">Catálogo local carregado com registros fictícios.</p>

    <section id="catalog-view" data-view="catalog" aria-labelledby="catalog-title">
      <div class="view-heading">
        <div><p class="eyebrow">Vitrine curada</p><h2 id="catalog-title">Encontre seu próximo filme</h2></div>
        <p id="catalog-count" aria-live="polite"></p>
      </div>
      <div class="filter-panel" aria-label="Busca e filtros locais">
        <div class="field"><label for="catalog-search">Buscar no catálogo</label><input id="catalog-search" type="search" autocomplete="off" placeholder="Título, tema ou canal fictício"></div>
        <div class="field"><label for="genre-filter">Gênero</label><select id="genre-filter"><option value="">Todos</option><option>Drama</option><option>Aventura</option><option>Família</option><option>Fantasia</option><option>Mistério</option><option>Documentário</option></select></div>
        <div class="field"><label for="decade-filter">Década</label><select id="decade-filter"><option value="">Todas</option><option>1990s</option><option>2000s</option><option>2010s</option><option>2020s</option></select></div>
        <div class="field"><label for="duration-filter">Duração</label><select id="duration-filter"><option value="">Todas</option><option value="curta">Curta · até 40 min</option><option value="média">Média · 41–70 min</option><option value="longa">Longa · acima de 70 min</option></select></div>
        <div class="field"><label for="language-filter">Idioma confirmado</label><select id="language-filter"><option value="">Todos</option><option>Português</option><option>Espanhol</option><option>Inglês</option></select></div>
      </div>
      <div class="shelves" aria-label="Prateleiras editoriais">
        <section class="shelf" aria-labelledby="featured-title"><h3 id="featured-title">Escolhas da curadoria</h3><p>Uma entrada para começar.</p><div class="shelf-list" id="featured-shelf"></div></section>
        <section class="shelf" aria-labelledby="shorts-title"><h3 id="shorts-title">Curtas completos</h3><p>Filmes inteiros, sem corte por duração mínima.</p><div class="shelf-list" id="shorts-shelf"></div></section>
      </div>
      <div id="catalog-grid" class="film-grid" aria-label="Filmes aprovados"></div>
      <div class="empty-state" id="catalog-empty" role="status" hidden><p>Nenhum filme corresponde a esta busca. Limpe um ou mais filtros para tentar novamente.</p><button type="button" class="secondary" id="clear-filters">Limpar busca e filtros</button></div>
      <section class="detail-panel" id="film-detail" aria-labelledby="detail-title" hidden>
        <div class="detail-header"><div><p class="eyebrow">Ficha editorial fictícia</p><h2 id="detail-title" tabindex="-1"></h2></div><button type="button" class="secondary" id="close-detail">Voltar à vitrine</button></div>
        <p class="detail-summary" id="detail-summary"></p>
        <div class="detail-grid" id="detail-metadata"></div>
        <div class="playback-box">
          <h3>Reprodução</h3>
          <p id="playback-copy">A reprodução só é simulada após ação deliberada.</p>
          <button type="button" id="simulate-watch">Simular assistir</button>
          <button type="button" class="secondary" id="record-fallback" hidden>Registrar intenção de abrir a fonte (sem navegar)</button>
          <button type="button" class="secondary" id="simulate-failure">Simular falha de reprodução</button>
          <div class="mock-player" id="mock-player" aria-live="polite" hidden><span class="player-mark" aria-hidden="true"></span><p>Nenhum vídeo, iframe ou mídia foi carregado.</p></div>
        </div>
        <p class="fine-print">Fonte e canal são metadados fictícios de curadoria. Nenhum link externo está ativo.</p>
        <button type="button" class="danger" id="suspend-film">Suspender esta ficha</button>
      </section>
    </section>

    <section id="curation-view" data-view="curation" aria-labelledby="curation-title" hidden>
      <div class="view-heading"><div><p class="eyebrow">Área de operação local</p><h2 id="curation-title">Revisar antes de publicar</h2></div><p>Esta demo não publica nem persiste alterações.</p></div>
      <p class="panel fine-print">Aprovação exige confirmação humana de filme completo, upload comum, origem autorizada e estado público. Trailer, duplicata e incerteza ficam fora. As notas abaixo são fixtures sintéticas, não respostas da API.</p>
      <div class="import-panel"><p><strong>Descoberta local:</strong> carregue a pequena amostra de fixtures nesta sessão. Nenhuma busca remota é feita.</p><button type="button" id="import-sample">Importar amostra fictícia local</button><p id="import-summary" role="status" aria-live="polite">A amostra ainda não foi importada para a fila de revisão.</p></div>
      <div class="review-toolbar"><div class="field"><label for="queue-filter">Mostrar estado</label><select id="queue-filter"><option value="candidate">Candidatos</option><option value="review">Em revisão</option><option value="approved">Aprovados</option><option value="rejected">Reprovados</option><option value="suspended">Suspensos</option><option value="all">Todos</option></select></div><p id="queue-count" aria-live="polite"></p></div>
      <div class="review-list" id="review-list"></div>
      <p class="empty-state" id="queue-empty" role="status" hidden>Nenhum título neste estado. Troque o filtro para consultar outros registros.</p>
    </section>

    <section id="about-view" data-view="about" aria-labelledby="about-title" hidden>
      <div class="view-heading"><div><p class="eyebrow">Escopo desta revisão</p><h2 id="about-title">O catálogo é curado; a busca é local.</h2></div></div>
      <div class="panel">
        <p>O fluxo usa fixtures fictícias para descoberta, revisão, aprovação, vitrine, ficha e simulação de reprodução. Preço e região afetam a explicação de reprodução, não a elegibilidade editorial. Idioma, áudio e legenda só viram filtro quando constam como confirmados.</p>
        <p>Não há API, credencial, rede, mídia, iframe, persistência, conta pública ou publicação. A ação de fallback registra uma intenção fictícia em texto; nunca abre um destino.</p>
        <p>As mudanças feitas durante a sessão existem apenas na memória da página e desaparecem ao recarregar. Isso não é fila de moderação nem banco de produção.</p>
      </div>
    </section>
  </main>
  <footer><div class="shell"><p><strong>Sessão Aberta — demo privada e local.</strong> A disponibilidade depende da fonte oficial; nenhum estado fictício promete reprodução real ou gratuidade.</p><p>Somente dados de demonstração. Não abrir fora de ambiente descartável com saída de rede bloqueada.</p></div></footer>
  <script>window.DEMO_FILMS = %%DEMO_FILMS%%;</script>
  <script>%%BEHAVIOR_SCRIPT%%</script>
</body>
</html>
"""
