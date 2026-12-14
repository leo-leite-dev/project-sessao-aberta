"""Renderizador offline da única visão local do piloto privado."""

import json
from html import escape
from pathlib import Path
import re

from sessao_aberta.catalog import (
    Candidate,
    Decision,
    PlaybackInfo,
    PlaybackStatus,
    PriceStatus,
    UploadKind,
    catalog_items,
)
from sessao_aberta.playback_resolution import PlaybackAction, resolve_playback


SCENARIO_FIXTURE = Path(__file__).parents[1] / "fixtures" / "playback-scenarios.json"
PILOT_SAMPLE_FIXTURE = (
    Path(__file__).parents[1] / "fixtures" / "pilot-editorial-sample.json"
)
YOUTUBE_VIDEO_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{11}\Z")


def build_official_watch_url(video_id: str) -> str:
    """Build a YouTube watch URL only from a validated video ID."""
    if not isinstance(video_id, str) or not YOUTUBE_VIDEO_ID_PATTERN.fullmatch(video_id):
        raise ValueError("ID editorial do YouTube inválido.")
    return f"https://www.youtube.com/watch?v={video_id}"


def _load_scenarios() -> list[Candidate]:
    data = json.loads(SCENARIO_FIXTURE.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Fixture de reprodução inválida.")
    candidates = []
    for name, item in data.items():
        if name.startswith("_"):
            continue
        if not isinstance(item, dict):
            raise ValueError("Cenário de reprodução inválido.")
        playback = item["playback"]
        candidates.append(
            Candidate(
                id=item["id"],
                title=item["title"],
                decision=Decision(item["decision"]),
                reason=item["reason"],
                complete=item["complete"],
                authorized_source=item["authorized_source"],
                upload_kind=UploadKind(item["upload_kind"]),
                public=item["public"],
                removed=item["removed"],
                playback=PlaybackInfo(
                    status=PlaybackStatus(playback["status"]),
                    price=PriceStatus(playback["price"]),
                ),
            )
        )
    return candidates


def _load_editorial_sample() -> list[tuple[Candidate, dict[str, object]]]:
    """Load the local pilot sample through the same editorial eligibility filter."""
    data = json.loads(PILOT_SAMPLE_FIXTURE.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Fixture editorial do piloto inválida.")

    records = data["approved"]
    control = data["control_negative"]
    if not isinstance(records, list) or not isinstance(control, dict):
        raise ValueError("Fixture editorial do piloto inválida.")

    candidates: list[Candidate] = []
    records_by_id: dict[str, dict[str, object]] = {}
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Registro editorial inválido.")
        video_id = record["youtube_id"]
        title = record["title"]
        sources = record["sources"]
        if (
            not isinstance(video_id, str)
            or not isinstance(title, str)
            or not isinstance(sources, list)
            or not all(isinstance(source, str) for source in sources)
        ):
            raise ValueError("Registro editorial inválido.")
        records_by_id[video_id] = record
        candidates.append(
            Candidate(
                id=video_id,
                title=title,
                decision=Decision.APPROVED,
                reason="amostra editorial confirmada no piloto autorizado",
                complete=True,
                authorized_source=True,
                upload_kind=UploadKind.COMMON_VIDEO,
                public=True,
                removed=False,
            )
        )

    control_id = control["youtube_id"]
    control_title = control["title"]
    if not isinstance(control_id, str) or not isinstance(control_title, str):
        raise ValueError("Controle negativo editorial inválido.")
    candidates.append(
        Candidate(
            id=control_id,
            title=control_title,
            decision=Decision.REJECTED,
            reason="tutorial de controle negativo",
            complete=False,
            authorized_source=True,
            upload_kind=UploadKind.COMMON_VIDEO,
            public=True,
            removed=False,
        )
    )

    eligible = catalog_items(candidates)
    return [(candidate, records_by_id[candidate.id]) for candidate in eligible]


def _load_qa_editorial_sample() -> list[tuple[Candidate, dict[str, object]]]:
    """Retorna somente registros sintéticos, sem reaproveitar títulos/IDs do piloto."""
    sample = []
    for index in range(1, 5):
        video_id = f"FakeID0000{index}"
        title = f"Filme fictício de QA {index}"
        record: dict[str, object] = {
            "title": title,
            "youtube_id": video_id,
            "sources": [
                f"https://example.invalid/qa-source/{index}",
                build_official_watch_url(video_id),
            ],
        }
        sample.append(
            (
                Candidate(
                    id=video_id,
                    title=title,
                    decision=Decision.APPROVED,
                    reason="fixture sintética de bancada",
                    complete=True,
                    authorized_source=True,
                    upload_kind=UploadKind.COMMON_VIDEO,
                    public=True,
                    removed=False,
                ),
                record,
            )
        )
    return sample


def _render_card(candidate: Candidate) -> str:
    resolution = resolve_playback(candidate)
    if not resolution.catalog_visible:
        return ""

    video_id = escape(candidate.id, quote=True)
    title = escape(candidate.title)
    message = escape(resolution.message, quote=True)
    official_url = escape(resolution.official_url or "", quote=True)
    if resolution.action is PlaybackAction.EMBED_OFFICIAL:
        state_label = "Player oficial incorporável — simulado"
        action_label = "Simular reprodução"
    else:
        state_label = "Reprodução restrita — link oficial disponível"
        action_label = "Ver opção oficial"

    panel_id = f"resultado-{video_id}"
    link_id = f"link-oficial-{video_id}"
    return f"""
      <article class="film-card">
        <div class="card-topline">
          <span class="category-label">Filme completo</span>
          <span class="fixture-label">{state_label}</span>
        </div>
        <h2>{title}</h2>
        <p class="card-copy">Registro aprovado de fixture. Sem gênero ou disponibilidade inferidos.</p>
        <button
          class="action-button"
          type="button"
          data-playback-action="{resolution.action.value}"
          data-message="{message}"
          data-official-url="{official_url}"
          data-video-id="{video_id}"
          aria-controls="{panel_id}"
          aria-expanded="false"
        >{action_label}</button>
        <section
          class="playback-result"
          id="{panel_id}"
          aria-live="polite"
          aria-atomic="true"
          hidden
        >
          <p class="result-message" data-result-message></p>
          <div class="simulated-player" data-simulated-player hidden>
            <span class="player-mark" aria-hidden="true"></span>
            <p>Player oficial simulado. Nenhuma mídia foi carregada.</p>
          </div>
          <div class="official-link-field" data-official-link-field hidden>
            <label for="{link_id}">Link oficial de exemplo (fixture; navegação externa desativada)</label>
            <textarea id="{link_id}" rows="2" readonly aria-describedby="aviso-link-{video_id}">{official_url}</textarea>
            <p id="aviso-link-{video_id}" class="fine-print">Copie apenas para a validação posterior da Infinity. Este ID é fictício.</p>
            <button class="select-link-button" type="button" data-select-link="{link_id}">Selecionar URL</button>
          </div>
        </section>
      </article>
    """


def _render_editorial_card(
    candidate: Candidate,
    record: dict[str, object],
    *,
    qa_bench: bool = False,
) -> str:
    if not resolve_playback(candidate).catalog_visible:
        return ""

    video_id = escape(candidate.id, quote=True)
    title = escape(candidate.title)
    sources = record.get("sources")
    snapshot_video_id = record.get("youtube_id")
    if (
        not isinstance(sources, list)
        or not all(isinstance(source, str) for source in sources)
        or snapshot_video_id != candidate.id
    ):
        return _render_editorial_identity_failure(title)

    try:
        expected_video_url = build_official_watch_url(candidate.id)
    except ValueError:
        return _render_editorial_identity_failure(title)
    snapshot_video_urls = [
        source for source in sources if "youtube.com/watch?" in source
    ]
    if snapshot_video_urls != [expected_video_url]:
        return _render_editorial_identity_failure(title)

    video_url = snapshot_video_urls[0]
    editorial_url = next(
        (
            source
            for source in sources
            if "youtube.com/watch?" not in source
        ),
        None,
    )
    if editorial_url is None:
        raise ValueError("Amostra editorial precisa de link do vídeo e fonte.")

    video_field_id = f"link-video-oficial-{video_id}"
    source_field_id = f"link-fonte-editorial-{video_id}"
    if qa_bench:
        card_label = "Fixture fictício de QA"
        video_action = f"""
        <button
          class="official-watch-link"
          type="button"
          data-qa-destination="{escape(video_url, quote=True)}"
          data-video-id="{video_id}"
          aria-label="Registrar destino fictício de {title} no log local, sem navegar"
        >Registrar destino local</button>
        """
        link_fields = ""
    else:
        card_label = "Título oficial do piloto"
        video_action = f"""
        <a
          class="official-watch-link"
          data-official-youtube-link
          data-video-id="{video_id}"
          href="{escape(video_url, quote=True)}"
          target="_blank"
          rel="noopener noreferrer"
          referrerpolicy="no-referrer"
          aria-label="Abrir {title} no YouTube em nova guia"
        >Abrir no YouTube</a>
        """
        link_fields = f"""
        <div class="official-link-field">
          <label for="{video_field_id}">Link oficial do vídeo — sem reprodução</label>
          <textarea id="{video_field_id}" rows="2" readonly>{escape(video_url)}</textarea>
          <button class="select-link-button" type="button" data-select-link="{video_field_id}">Selecionar link oficial</button>
        </div>
        <div class="official-link-field">
          <label for="{source_field_id}">Fonte editorial</label>
          <textarea id="{source_field_id}" rows="2" readonly>{escape(editorial_url)}</textarea>
          <button class="select-link-button" type="button" data-select-link="{source_field_id}">Selecionar fonte</button>
        </div>
        """
    return f"""
      <article class="editorial-card">
        <div class="card-topline">
          <span class="category-label">Filme completo</span>
          <span class="fixture-label">{card_label}</span>
        </div>
        <h3>{title}</h3>
        <p class="card-copy">{'Dados fictícios; nada será aberto ou reproduzido.' if qa_bench else 'Selecionado pelo filtro editorial local. Reprodução não iniciada.'}</p>
        {video_action}
        {link_fields}
      </article>
    """


def _render_editorial_identity_failure(title: str) -> str:
    return f"""
      <article class="editorial-card">
        <h3>{title}</h3>
        <p class="card-copy" role="status">Identidade do vídeo não foi confirmada; link oficial e reprodução desativados.</p>
      </article>
    """


def render_editorial_sample(
    sample: list[tuple[Candidate, dict[str, object]]],
    *,
    qa_bench: bool = False,
) -> str:
    """Renderiza snapshots elegíveis ou o estado vazio, sem conteúdo obsoleto."""
    eligible_sample = [
        (candidate, record)
        for candidate, record in sample
        if resolve_playback(candidate).catalog_visible
    ]
    if not eligible_sample:
        return (
            '<p class="editorial-empty-state" role="status">'
            "Não há filmes aprovados no momento."
            "</p>"
        )

    cards = "".join(
        _render_editorial_card(candidate, record, qa_bench=qa_bench)
        for candidate, record in eligible_sample
    )
    if qa_bench:
        note = (
            '<p class="editorial-sample-note" role="note">'
            "Dados totalmente fictícios. A bancada não navega nem carrega mídia; "
            "o destino só aparece no registro local após ativação."
            "</p>"
        )
        filter_result = (
            f'<p class="editorial-filter-result" aria-live="polite">'
            f"Filtro de QA local: {len(eligible_sample)} registros fictícios.</p>"
        )
    else:
        note = (
            '<p class="editorial-sample-note" role="note">'
            "Estes são títulos e IDs da amostra do piloto. Nenhum player ou mídia "
            "é carregado automaticamente. Um link oficial só aparece quando a "
            "identidade e a URL do snapshot coincidem, e exige ação deliberada. "
            "Esta demonstração não representa aprovação para catálogo público."
            "</p>"
        )
        filter_result = (
            f'<p class="editorial-filter-result" aria-live="polite">'
            f"Filtro offline: {len(eligible_sample)} títulos aceitos; o controle "
            "tutorial foi excluído.</p>"
        )
    return f"""
      {note}
      {filter_result}
      <div class="editorial-grid">
        {cards}
      </div>
    """


def render_private_preview(*, qa_bench: bool = False) -> str:
    """Gera uma página local autocontida; não carrega mídia nem faz requests."""
    candidates = _load_scenarios()
    cards = "".join(_render_card(candidate) for candidate in candidates)
    visible_count = sum(
        1 for candidate in candidates if resolve_playback(candidate).catalog_visible
    )
    omitted_count = len(candidates) - visible_count
    editorial_sample = (
        _load_qa_editorial_sample() if qa_bench else _load_editorial_sample()
    )
    editorial_content = render_editorial_sample(
        editorial_sample,
        qa_bench=qa_bench,
    )
    editorial_count = len(editorial_sample)
    if qa_bench:
        toggle_show_label = f"Exibir amostra fictícia de QA ({editorial_count} títulos)"
        toggle_hide_label = "Ocultar amostra fictícia de QA"
        editorial_opt_in_copy = (
            "Bancada local descartável: usa somente dados fictícios e registra "
            "destinos na própria página."
        )
        page_title = "Sessão Aberta — bancada local descartável de QA"
        offline_badge = "Bancada local descartável de QA"
        intro_copy = (
            "Prévia para exercitar foco e teclado. Catálogo, títulos e IDs são "
            "fictícios; nenhum destino será navegado."
        )
        offline_note = (
            "Sem CDN, API, credencial, mídia ou conexão iniciada pela página. "
            "As ações de destino apenas escrevem no registro local."
        )
        editorial_heading = "Amostra fictícia de QA"
        sample_heading = "Amostra fictícia de QA — offline"
        footer_copy = "Bancada local: destinos capturados são texto, não navegação."
        csp_meta = (
            '<meta http-equiv="Content-Security-Policy" content="default-src '
            "'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
            "connect-src 'none'; img-src 'none'; media-src 'none'; frame-src "
            "'none'; object-src 'none'; font-src 'none'; base-uri 'none'; "
            'form-action \'none\'">'
        )
        qa_capture_markup = """
    <section class="editorial-opt-in qa-capture-panel" aria-labelledby="qa-capture-title">
      <h2 id="qa-capture-title">Registro local de destinos</h2>
      <p id="qa-capture-status" role="status" aria-live="polite">Nenhum destino registrado.</p>
      <ol id="qa-navigation-log" data-qa-navigation-log></ol>
    </section>
        """
        qa_capture_script = """
    const qaLog = document.getElementById("qa-navigation-log");
    const qaStatus = document.getElementById("qa-capture-status");
    const recordQaDestination = (videoId, destination) => {
      const entry = document.createElement("li");
      entry.textContent = `${videoId}: ${destination}`;
      qaLog.append(entry);
      qaStatus.textContent = `Destino registrado localmente: ${videoId}`;
    };
    document.querySelectorAll("[data-qa-destination]").forEach((button) => {
      button.addEventListener("click", () => {
        recordQaDestination(button.dataset.videoId, button.dataset.qaDestination);
      });
    });
    document.querySelectorAll('[data-playback-action="open_official"]').forEach((button) => {
      button.addEventListener("click", () => {
        recordQaDestination(button.dataset.videoId, button.dataset.officialUrl);
      });
    });
        """
        qa_styles = """
    .qa-capture-panel { margin-top: 1rem; }
    .qa-capture-panel ol { overflow-wrap: anywhere; }
        """
    else:
        toggle_show_label = (
            f"Exibir amostra editorial oficial do piloto ({editorial_count} títulos)"
            if editorial_count
            else "Exibir estado da amostra editorial oficial do piloto"
        )
        toggle_hide_label = "Ocultar amostra editorial oficial do piloto"
        editorial_opt_in_copy = (
            f"Opt-in local: revela os {editorial_count} títulos aprovados no piloto autorizado, sem substituir nem misturar o catálogo fictício."
            if editorial_count
            else "Opt-in local: a revisão atual não tem filmes aprovados; abrir mostra somente o estado vazio, sem cards ou links."
        )
        page_title = "Sessão Aberta — preview privado offline"
        offline_badge = "Preview privado · offline"
        intro_copy = (
            "Uma única visão de protótipo. O catálogo padrão abaixo usa apenas "
            "exemplos fictícios. A amostra de títulos oficiais do piloto fica "
            "separada e só aparece por opt-in local."
        )
        offline_note = (
            "Offline: sem requests externos automáticos, iframe ou reprodução. "
            "O preview padrão simula estados de player; a amostra oficial só abre "
            "o YouTube após ação deliberada no link."
        )
        editorial_heading = "Amostra editorial oficial do piloto"
        sample_heading = "Amostra editorial oficial do piloto — offline"
        footer_copy = "Player e links são estados simulados. A reprodução real, quando autorizada, depende do YouTube."
        csp_meta = ""
        qa_capture_markup = ""
        qa_capture_script = ""
        qa_styles = ""

    return f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  {csp_meta}
  <title>{page_title}</title>
  <style>
    :root {{
      color-scheme: light;
      --ink: #17313a;
      --muted: #4b6268;
      --paper: #f4f3ed;
      --surface: #ffffff;
      --line: #c7d2d1;
      --accent: #075e63;
      --accent-strong: #06484c;
      --notice: #fff2cf;
      --notice-ink: #49370b;
      font-family: "Segoe UI", system-ui, sans-serif;
      font-size: 16px;
    }}
    *, *::before, *::after {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--paper);
      color: var(--ink);
      font-size: 1rem;
      line-height: 1.55;
    }}
    .skip-link {{
      position: absolute;
      left: 1rem;
      top: -5rem;
      z-index: 2;
      padding: .75rem 1rem;
      color: #fff;
      background: var(--accent-strong);
      border-radius: .5rem;
    }}
    .skip-link:focus {{ top: 1rem; }}
    .shell {{ width: min(100% - 2rem, 72rem); margin-inline: auto; }}
    .masthead {{
      border-bottom: 1px solid var(--line);
      background: var(--surface);
    }}
    .masthead-inner {{
      min-height: 4.5rem;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
      padding-block: .75rem;
    }}
    .brand {{ font-size: 1.1rem; font-weight: 750; letter-spacing: -.02em; }}
    .offline-badge {{
      border: 1px solid #8baead;
      border-radius: 999px;
      padding: .35rem .7rem;
      color: var(--accent-strong);
      font-size: .875rem;
      font-weight: 650;
      white-space: nowrap;
    }}
    main {{ padding-block: 2rem 3rem; }}
    .intro {{ max-width: 44rem; margin-bottom: 1.5rem; }}
    .eyebrow {{
      margin: 0 0 .4rem;
      color: var(--accent-strong);
      font-size: .8rem;
      font-weight: 750;
      letter-spacing: .08em;
      text-transform: uppercase;
    }}
    h1 {{
      max-width: 18ch;
      margin: 0;
      font-size: clamp(2rem, 7vw, 3.4rem);
      line-height: 1.08;
      letter-spacing: -.04em;
    }}
    .intro-copy {{ margin: .9rem 0 0; max-width: 62ch; color: var(--muted); }}
    .offline-note {{
      margin: 1.5rem 0;
      padding: .9rem 1rem;
      border-left: .3rem solid #9a7212;
      border-radius: .35rem;
      background: var(--notice);
      color: var(--notice-ink);
    }}
    .section-heading {{
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: .5rem 1rem;
      margin: 2rem 0 .85rem;
    }}
    .section-heading h2 {{ margin: 0; font-size: 1.35rem; }}
    .section-count {{ margin: 0; color: var(--muted); }}
    .film-grid {{
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 1rem;
    }}
    .film-card {{
      min-width: 0;
      padding: 1.15rem;
      border: 1px solid var(--line);
      border-radius: .85rem;
      background: var(--surface);
      box-shadow: 0 2px 8px rgb(23 49 58 / 6%);
    }}
    .editorial-card {{
      min-width: 0;
      padding: 1.15rem;
      border: 1px solid #8baead;
      border-radius: .85rem;
      background: #f5faf8;
    }}
    .card-topline {{ display: flex; flex-wrap: wrap; gap: .45rem; align-items: center; }}
    .category-label, .fixture-label {{
      display: inline-flex;
      align-items: center;
      min-height: 1.8rem;
      border-radius: 999px;
      padding: .2rem .65rem;
      font-size: .78rem;
      font-weight: 700;
    }}
    .category-label {{ background: #dcece8; color: #164844; }}
    .fixture-label {{ background: #edf0ef; color: #384f54; }}
    .film-card h2, .editorial-card h3 {{ margin: 1rem 0 .35rem; font-size: 1.2rem; line-height: 1.3; }}
    .card-copy {{ margin: 0 0 1rem; color: var(--muted); }}
    .film-card .card-copy {{ min-height: 3.1rem; }}
    button {{
      min-height: 48px;
      border: 2px solid transparent;
      border-radius: .6rem;
      padding: .65rem 1rem;
      font: inherit;
      font-weight: 700;
      touch-action: manipulation;
      cursor: pointer;
    }}
    .action-button {{ width: 100%; color: #fff; background: var(--accent); }}
    .action-button:hover {{ background: var(--accent-strong); }}
    .select-link-button {{
      margin-top: .5rem;
      border-color: var(--accent);
      color: var(--accent-strong);
      background: #fff;
    }}
    .editorial-opt-in {{
      margin-top: 2rem;
      padding: 1.15rem;
      border: 1px solid var(--line);
      border-radius: .85rem;
      background: var(--surface);
    }}
    .editorial-opt-in h2 {{ margin: 0 0 .35rem; font-size: 1.2rem; }}
    .editorial-opt-in p {{ margin: 0 0 .85rem; color: var(--muted); }}
    .editorial-opt-in-button {{
      width: 100%;
      color: #fff;
      background: var(--accent-strong);
    }}
    .official-watch-link {{
      min-height: 48px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border-radius: .6rem;
      padding: .65rem 1rem;
      color: #fff;
      background: var(--accent-strong);
      font-weight: 700;
      text-decoration: none;
    }}
    .official-watch-link:hover {{ background: var(--accent); }}
    .editorial-sample {{
      margin-top: 1rem;
      padding: 1.15rem;
      border: 1px solid #8baead;
      border-radius: .85rem;
      background: var(--surface);
    }}
    .editorial-sample > h2 {{ margin: 0 0 .5rem; font-size: 1.35rem; }}
    .editorial-sample > h2:focus {{ outline: 3px solid #9a5b00; outline-offset: 4px; }}
    .editorial-sample-note {{
      margin: 0 0 1rem;
      padding: .85rem 1rem;
      border-left: .3rem solid var(--accent);
      background: #e9f1ef;
    }}
    {qa_styles}
    .editorial-empty-state {{
      margin: 0;
      padding: 1rem;
      border: 1px solid var(--line);
      border-radius: .6rem;
      background: #f7faf9;
      font-weight: 700;
    }}
    .editorial-filter-result {{ margin: 0 0 1rem; font-weight: 700; }}
    .editorial-grid {{
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 1rem;
    }}
    button:focus-visible, textarea:focus-visible, a:focus-visible, .skip-link:focus-visible {{
      outline: 3px solid #9a5b00;
      outline-offset: 3px;
    }}
    .playback-result {{
      margin-top: 1rem;
      padding: 1rem;
      border: 1px solid var(--line);
      border-radius: .65rem;
      background: #f7faf9;
    }}
    .result-message {{ margin: 0 0 .7rem; font-weight: 650; }}
    .simulated-player {{
      min-height: 8rem;
      display: grid;
      place-content: center;
      justify-items: center;
      gap: .5rem;
      border: 1px dashed #789391;
      border-radius: .5rem;
      padding: 1rem;
      background: #e9f1ef;
      text-align: center;
    }}
    .simulated-player p {{ margin: 0; }}
    .player-mark {{
      width: 2rem;
      height: 2rem;
      border: 2px solid var(--accent);
      border-radius: 50%;
    }}
    .official-link-field label {{ display: block; margin-bottom: .35rem; font-weight: 700; }}
    .official-link-field textarea {{
      display: block;
      width: 100%;
      min-height: 3.5rem;
      resize: vertical;
      border: 1px solid #71868a;
      border-radius: .35rem;
      padding: .55rem;
      color: var(--ink);
      background: #fff;
      font: .9rem/1.45 ui-monospace, "Cascadia Code", monospace;
      overflow-wrap: anywhere;
    }}
    .fine-print {{ margin: .35rem 0 0; color: var(--muted); font-size: .875rem; }}
    .removed-note {{
      margin-top: 1.25rem;
      border-top: 1px solid var(--line);
      padding-top: 1rem;
      color: var(--muted);
    }}
    footer {{ border-top: 1px solid var(--line); padding-block: 1rem 2rem; color: var(--muted); }}
    footer p {{ margin: 0; font-size: .9rem; }}
    @media (min-width: 680px) {{
      main {{ padding-top: 2.75rem; }}
      .film-grid, .editorial-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1.15rem; }}
      .film-card {{ padding: 1.3rem; }}
      .editorial-card {{ padding: 1.3rem; }}
    }}
    @media (min-width: 1080px) {{
      .film-grid, .editorial-grid {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      *, *::before, *::after {{ scroll-behavior: auto !important; animation-duration: .01ms !important; transition-duration: .01ms !important; }}
    }}
  </style>
</head>
<body>
  <a class="skip-link" href="#conteudo">Pular para o catálogo</a>
  <header class="masthead">
    <div class="shell masthead-inner">
      <div class="brand">Sessão Aberta</div>
      <span class="offline-badge">{offline_badge}</span>
    </div>
  </header>
  <main class="shell" id="conteudo">
    <section class="intro" aria-labelledby="titulo-principal">
      <p class="eyebrow">Curadoria editorial</p>
      <h1 id="titulo-principal">Filmes completos</h1>
      <p class="intro-copy">{intro_copy}</p>
    </section>
    <p class="offline-note" role="note">{offline_note}</p>
    <section aria-labelledby="catalogo-titulo">
      <div class="section-heading">
        <h2 id="catalogo-titulo">Exemplos fictícios — catálogo padrão</h2>
        <p class="section-count">{visible_count} registros fictícios</p>
      </div>
      <div class="film-grid">
        {cards}
      </div>
      <p class="removed-note" role="note">{omitted_count} cenário(s) privado(s) ou removido(s) omitido(s); não é item de catálogo e não recebe link de fallback.</p>
    </section>
    <section class="editorial-opt-in" aria-labelledby="editorial-opt-in-title">
      <h2 id="editorial-opt-in-title">{editorial_heading}</h2>
      <p>{editorial_opt_in_copy}</p>
      <button
        class="editorial-opt-in-button"
        type="button"
        data-editorial-demo-toggle
        aria-controls="amostra-editorial-piloto"
        aria-expanded="false"
      >{toggle_show_label}</button>
    </section>
    <section
      class="editorial-sample"
      id="amostra-editorial-piloto"
      aria-labelledby="amostra-editorial-titulo"
      hidden
    >
      <h2 id="amostra-editorial-titulo" tabindex="-1">{sample_heading}</h2>
      {editorial_content}
    </section>
    {qa_capture_markup}
  </main>
  <footer>
    <div class="shell"><p>{footer_copy}</p></div>
  </footer>
  <script>
    const editorialToggle = document.querySelector("[data-editorial-demo-toggle]");
    const editorialPanel = document.getElementById("amostra-editorial-piloto");
    editorialToggle.addEventListener("click", () => {{
      const isExpanded = editorialToggle.getAttribute("aria-expanded") === "true";
      editorialPanel.hidden = isExpanded;
      editorialToggle.setAttribute("aria-expanded", String(!isExpanded));
      editorialToggle.textContent = isExpanded
        ? "{toggle_show_label}"
        : "{toggle_hide_label}";
      if (!isExpanded) {{
        editorialPanel.querySelector("h2").focus();
      }}
    }});
    document.querySelectorAll("[data-playback-action]").forEach((button) => {{
      button.addEventListener("click", () => {{
        const panel = document.getElementById(button.getAttribute("aria-controls"));
        panel.hidden = false;
        button.setAttribute("aria-expanded", "true");
        panel.querySelector("[data-result-message]").textContent = button.dataset.message;
        const simulatedPlayer = panel.querySelector("[data-simulated-player]");
        const officialLink = panel.querySelector("[data-official-link-field]");
        const isEmbed = button.dataset.playbackAction === "embed_official";
        simulatedPlayer.hidden = !isEmbed;
        officialLink.hidden = isEmbed;
        if (!isEmbed) {{
          panel.querySelector("textarea").value = button.dataset.officialUrl;
        }}
      }});
    }});
    document.querySelectorAll("[data-select-link]").forEach((button) => {{
      button.addEventListener("click", () => {{
        const field = document.getElementById(button.dataset.selectLink);
        field.focus();
        field.select();
      }});
    }});
    {qa_capture_script}
  </script>
</body>
</html>
"""
