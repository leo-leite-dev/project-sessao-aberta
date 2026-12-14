(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.SessaoAbertaDemo = api;
  }
})(globalThis, function () {
  "use strict";

  const normalizeText = (value) =>
    String(value ?? "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLocaleLowerCase("pt-BR")
      .trim();

  const decadeOf = (year) =>
    Number.isInteger(year) ? `${Math.floor(year / 10) * 10}s` : "";

  const durationBand = (minutes) => {
    if (!Number.isFinite(minutes)) return "";
    if (minutes <= 40) return "curta";
    if (minutes <= 70) return "média";
    return "longa";
  };

  const hasEditorialEvidence = (film) =>
    film.complete === true &&
    film.authorized_source === true &&
    film.upload_kind === "common_video" &&
    film.public === true &&
    film.removed === false &&
    !film.duplicate_of;

  const canApprove = (film, films) => {
    if (film.workflow_status !== "review" || !hasEditorialEvidence(film)) {
      return false;
    }
    return !films.some(
      (other) =>
        other.id !== film.id &&
        other.workflow_status === "approved" &&
        other.work_key &&
        other.work_key === film.work_key,
    );
  };

  const isCatalogEligible = (film) =>
    film.workflow_status === "approved" &&
    film.decision === "approved" &&
    hasEditorialEvidence(film);

  class DemoEngine {
    constructor(films) {
      this.films = films.map((film) => ({ ...film }));
    }

    getFilm(id) {
      return this.films.find((film) => film.id === id) ?? null;
    }

    importSample() {
      let imported = 0;
      for (const film of this.films) {
        if (film.workflow_status === "discovered") {
          film.workflow_status = "candidate";
          imported += 1;
        }
      }
      return imported;
    }

    startReview(id) {
      const film = this.getFilm(id);
      if (!film || film.workflow_status !== "candidate") return false;
      film.workflow_status = "review";
      return true;
    }

    canApprove(id) {
      const film = this.getFilm(id);
      return Boolean(film && canApprove(film, this.films));
    }

    approve(id, operator = "Curadoria local (demo)") {
      const film = this.getFilm(id);
      if (!film || !canApprove(film, this.films)) return false;
      film.decision = "approved";
      film.workflow_status = "approved";
      film.reviewed_by = operator;
      film.reviewed_on = "2026-12-14";
      return true;
    }

    reject(id, reason) {
      const film = this.getFilm(id);
      if (
        !film ||
        !["candidate", "review"].includes(film.workflow_status)
      ) {
        return false;
      }
      film.decision = "rejected";
      film.workflow_status = "rejected";
      film.reason = reason || film.reason || "Reprovado na revisão local.";
      return true;
    }

    suspend(id, reason = "Suspenso para revalidação local.") {
      const film = this.getFilm(id);
      if (!film || film.workflow_status !== "approved") return false;
      film.workflow_status = "suspended";
      film.public = false;
      film.suspension_reason = reason;
      return true;
    }

    catalog(filters = {}) {
      const query = normalizeText(filters.query);
      const seenWorks = new Set();
      const results = [];
      for (const film of this.films) {
        if (!isCatalogEligible(film)) continue;
        const searchText = normalizeText(
          [
            film.title,
            film.summary,
            film.channel,
            ...(film.genres || []),
            film.format,
          ].join(" "),
        );
        if (query && !searchText.includes(query)) continue;
        if (
          filters.genre &&
          !(film.genres || []).includes(filters.genre)
        ) {
          continue;
        }
        if (filters.decade && decadeOf(film.year) !== filters.decade) {
          continue;
        }
        if (
          filters.duration &&
          durationBand(film.duration_minutes) !== filters.duration
        ) {
          continue;
        }
        if (filters.language) {
          if (
            film.language?.confirmed !== true ||
            film.language.name !== filters.language
          ) {
            continue;
          }
        }
        const workKey = film.work_key || film.id;
        if (seenWorks.has(workKey)) continue;
        seenWorks.add(workKey);
        results.push(film);
      }
      return results;
    }

    resolvePlayback(id) {
      const film = this.getFilm(id);
      if (!film || !isCatalogEligible(film)) {
        return {
          kind: "unavailable",
          message: "Esta ficha não está disponível no catálogo curado.",
        };
      }
      const status = film.playback?.status || "unknown";
      const price = film.playback?.price || "unknown";
      if (status === "available" && price !== "payment_required") {
        return {
          kind: "simulated-player",
          message:
            "Simulação do player oficial: nenhum vídeo, iframe ou mídia foi carregado.",
        };
      }
      if (status === "embedding_blocked") {
        return {
          kind: "fallback",
          message:
            "A incorporação está bloqueada. A demo registra a intenção de abrir a fonte, sem navegar nem contornar a restrição.",
        };
      }
      if (status === "region_blocked") {
        return {
          kind: "fallback",
          message:
            "A disponibilidade regional não foi confirmada. A demo não promete reprodução.",
        };
      }
      if (status === "payment_required" || price === "payment_required") {
        return {
          kind: "fallback",
          message:
            "A reprodução pode exigir pagamento. A demo não promete gratuidade.",
        };
      }
      return {
        kind: "fallback",
        message:
          "O estado de reprodução não foi confirmado. A demo registra a intenção sem abrir um destino.",
      };
    }
  }

  return {
    DemoEngine,
    canApprove,
    decadeOf,
    durationBand,
    hasEditorialEvidence,
    isCatalogEligible,
    normalizeText,
  };
});

if (
  typeof document !== "undefined" &&
  Array.isArray(globalThis.DEMO_FILMS)
) {
  const engine = new globalThis.SessaoAbertaDemo.DemoEngine(
    globalThis.DEMO_FILMS,
  );
  const byId = (id) => document.getElementById(id);
  const statusLine = byId("demo-status");
  const catalogGrid = byId("catalog-grid");
  const catalogEmpty = byId("catalog-empty");
  const queueList = byId("review-list");
  const queueEmpty = byId("queue-empty");
  let selectedFilmId = null;
  let returnFocus = null;

  const make = (tag, text, className) => {
    const element = document.createElement(tag);
    if (text !== undefined && text !== null) element.textContent = String(text);
    if (className) element.className = className;
    return element;
  };

  const setStatus = (message) => {
    statusLine.textContent = message;
  };

  const displayLanguage = (film) =>
    film.language?.confirmed === true && film.language.name
      ? film.language.name
      : "Não confirmado";

  const playbackLabel = (film) => {
    const status = film.playback?.status || "unknown";
    const price = film.playback?.price || "unknown";
    if (status === "region_blocked") return "Região não confirmada";
    if (status === "embedding_blocked") return "Incorporação limitada";
    if (status === "payment_required" || price === "payment_required") {
      return "Pode exigir pagamento";
    }
    if (status === "available") return "Player simulado";
    return "Disponibilidade não confirmada";
  };

  const switchView = (view) => {
    const activeView = view === "detail" ? "catalog" : view;
    document.querySelectorAll("[data-view]").forEach((panel) => {
      panel.hidden = panel.dataset.view !== activeView;
    });
    document.querySelectorAll("[data-view-tab]").forEach((button) => {
      button.setAttribute(
        "aria-pressed",
        String(button.dataset.viewTab === activeView),
      );
    });
    if (view !== "detail") {
      selectedFilmId = null;
      byId("film-detail").hidden = true;
    }
    if (view === "catalog") renderCatalog();
    if (view === "curation") renderQueue();
  };

  const addMeta = (parent, label, value) => {
    const wrapper = make("div");
    wrapper.append(make("strong", label), make("span", value || "Não confirmado"));
    parent.append(wrapper);
  };

  const openDetail = (film, trigger) => {
    selectedFilmId = film.id;
    returnFocus = trigger || null;
    switchView("detail");
    byId("film-detail").hidden = false;
    byId("detail-title").textContent = film.title;
    byId("detail-summary").textContent = film.summary || "Resumo não confirmado.";
    const metadata = byId("detail-metadata");
    metadata.replaceChildren();
    addMeta(metadata, "Gênero", film.genres?.length ? film.genres.join(", ") : "Não confirmado");
    addMeta(metadata, "Ano", film.year || "Não confirmado");
    addMeta(
      metadata,
      "Duração",
      Number.isFinite(film.duration_minutes)
        ? `${film.duration_minutes} min · ${film.format || "formato não confirmado"}`
        : "Não confirmado",
    );
    addMeta(metadata, "Idioma confirmado", displayLanguage(film));
    addMeta(metadata, "Áudio", film.audio || "Não confirmado");
    addMeta(metadata, "Legendas", film.subtitles || "Não confirmado");
    addMeta(metadata, "Canal de origem", film.channel);
    addMeta(metadata, "Fonte editorial", film.source);
    addMeta(metadata, "Data da nota fictícia", film.source_date);
    addMeta(metadata, "Evidência editorial", film.evidence);
    addMeta(metadata, "Operador fictício", film.reviewed_by || film.operator);
    addMeta(metadata, "Reprodução", playbackLabel(film));
    byId("playback-copy").textContent =
      "A ação abaixo usa somente o estado fictício deste registro.";
    byId("mock-player").hidden = true;
    byId("record-fallback").hidden = true;
    byId("detail-title").focus();
  };

  const makeFilmCard = (film) => {
    const article = make("article", undefined, "film-card");
    const topline = make("div", undefined, "card-topline");
    topline.append(
      make("span", "Filme completo", "pill"),
      make("span", playbackLabel(film), "pill muted"),
    );
    article.append(topline, make("h3", film.title));
    article.append(make("p", film.summary, "summary"));
    article.append(
      make(
        "p",
        `${film.duration_minutes} min · ${film.year || "Ano não confirmado"} · ${displayLanguage(film)}`,
        "meta-line",
      ),
      make("p", `Curadoria fictícia · ${film.channel}`, "meta-line"),
    );
    const button = make("button", "Abrir ficha");
    button.type = "button";
    button.addEventListener("click", () => openDetail(film, button));
    article.append(button);
    return article;
  };

  const makeShelfButton = (film) => {
    const button = make("button", film.title, "secondary");
    button.type = "button";
    button.addEventListener("click", () => {
      switchView("catalog");
      openDetail(film, button);
    });
    return button;
  };

  const currentFilters = () => ({
    query: byId("catalog-search").value,
    genre: byId("genre-filter").value,
    decade: byId("decade-filter").value,
    duration: byId("duration-filter").value,
    language: byId("language-filter").value,
  });

  function renderCatalog() {
    const films = engine.catalog(currentFilters());
    catalogGrid.replaceChildren(...films.map(makeFilmCard));
    catalogEmpty.hidden = films.length !== 0;
    byId("catalog-count").textContent =
      `${films.length} ${films.length === 1 ? "filme aprovado" : "filmes aprovados"}`;

    const all = engine.catalog();
    const featured = all.slice(0, 3);
    const shorts = all.filter(
      (film) => globalThis.SessaoAbertaDemo.durationBand(film.duration_minutes) === "curta",
    );
    byId("featured-shelf").replaceChildren(
      ...(featured.length
        ? featured.map(makeShelfButton)
        : [make("span", "Aguardando aprovação de um destaque.")]),
    );
    byId("shorts-shelf").replaceChildren(
      ...(shorts.length
        ? shorts.map(makeShelfButton)
        : [make("span", "Nenhum curta aprovado no momento.")]),
    );
  }

  const workflowLabel = (status) =>
    ({
      discovered: "Aguardando importação local",
      candidate: "Candidato",
      review: "Em revisão",
      approved: "Aprovado",
      rejected: "Reprovado",
      suspended: "Suspenso",
    })[status] || "Estado não confirmado";

  const appendEvidence = (card, film) => {
    const grid = make("dl", undefined, "evidence-grid");
    const entries = [
      ["Categoria", "Filme completo (proposta editorial)"],
      ["Obra integral", film.complete === true ? "Confirmada" : film.complete === false ? "Não — revisão bloqueada" : "Não confirmada"],
      ["Origem autorizada", film.authorized_source === true ? "Confirmada" : film.authorized_source === false ? "Não — revisão bloqueada" : "Não confirmada"],
      ["Upload", film.upload_kind === "common_video" ? "Vídeo público comum" : "Loja ou tipo não aceito"],
      ["Estado público", film.public && !film.removed ? "Público na fixture" : "Privado, removido ou suspenso"],
      ["Fonte / canal", `${film.source || "Não confirmado"} · ${film.channel || "Canal não confirmado"}`],
      ["Data da nota", film.source_date || "Não confirmado"],
      ["Responsável fictício", film.reviewed_by || film.operator || "Não confirmado"],
      ["Evidência", film.evidence || film.reason || "Não confirmada"],
    ];
    for (const [label, value] of entries) {
      const wrapper = make("div");
      wrapper.append(make("dt", label), make("dd", value));
      grid.append(wrapper);
    }
    card.append(grid);
  };

  function renderQueue() {
    const filter = byId("queue-filter").value;
    const films = engine.films.filter(
      (film) => filter === "all" || film.workflow_status === filter,
    );
    queueList.replaceChildren();
    byId("queue-count").textContent =
      `${films.length} ${films.length === 1 ? "registro" : "registros"} locais`;
    queueEmpty.hidden = films.length !== 0;

    for (const film of films) {
      const card = make("article", undefined, "review-card");
      card.append(
        make("span", workflowLabel(film.workflow_status), "pill"),
        make("h3", film.title),
        make("p", film.reason || "Sem nota de revisão."),
      );
      appendEvidence(card, film);
      if (film.duplicate_of) {
        card.append(
          make(
            "p",
            `Possível duplicata de ${film.duplicate_of}; não pode ser aprovada.`,
            "fine-print",
          ),
        );
      }
      const actions = make("div", undefined, "review-actions");
      if (film.workflow_status === "candidate") {
        const reviewButton = make("button", "Começar revisão");
        reviewButton.type = "button";
        reviewButton.addEventListener("click", () => {
          engine.startReview(film.id);
          byId("queue-filter").value = "review";
          renderQueue();
          setStatus(`${film.title}: revisão iniciada; a aprovação exige evidência completa.`);
        });
        actions.append(reviewButton);
      }
      if (film.workflow_status === "review") {
        const approveButton = make("button", "Aprovar filme completo");
        approveButton.type = "button";
        approveButton.disabled = !engine.canApprove(film.id);
        approveButton.setAttribute(
          "aria-label",
          approveButton.disabled
            ? `Aprovação bloqueada para ${film.title}: evidência incompleta ou duplicata`
            : `Aprovar ${film.title}`,
        );
        approveButton.addEventListener("click", () => {
          if (!engine.approve(film.id)) {
            setStatus("Aprovação recusada: evidência incompleta, origem não confirmada ou duplicata.");
            return;
          }
          renderQueue();
          renderCatalog();
          switchView("catalog");
          setStatus(`${film.title} aprovado localmente e incluído na vitrine fictícia.`);
        });
        actions.append(approveButton);
      }
      if (["candidate", "review"].includes(film.workflow_status)) {
        const rejectButton = make("button", "Reprovar", "secondary");
        rejectButton.type = "button";
        rejectButton.addEventListener("click", () => {
          engine.reject(film.id);
          renderQueue();
          setStatus(`${film.title} reprovado; permanece fora da vitrine.`);
        });
        actions.append(rejectButton);
      }
      if (film.workflow_status === "approved") {
        const detailButton = make("button", "Abrir ficha");
        detailButton.type = "button";
        detailButton.addEventListener("click", () => {
          switchView("catalog");
          openDetail(film, detailButton);
        });
        const suspendButton = make("button", "Suspender", "danger");
        suspendButton.type = "button";
        suspendButton.addEventListener("click", () => {
          engine.suspend(film.id);
          renderQueue();
          renderCatalog();
          setStatus(`${film.title} suspenso e removido da vitrine local.`);
        });
        actions.append(detailButton, suspendButton);
      }
      card.append(actions);
      queueList.append(card);
    }
  }

  const closeDetail = () => {
    byId("film-detail").hidden = true;
    switchView("catalog");
    if (returnFocus?.isConnected) returnFocus.focus();
    else byId("catalog-title").focus?.();
  };

  document.querySelectorAll("[data-view-tab]").forEach((button) => {
    button.addEventListener("click", () => {
      switchView(button.dataset.viewTab);
      setStatus(
        button.dataset.viewTab === "curation"
          ? "Curadoria local aberta; nenhum título foi publicado."
          : button.dataset.viewTab === "about"
            ? "Notas de escopo e limites da demo."
            : "Busca restrita aos títulos aprovados nesta fixture.",
      );
    });
  });
  for (const id of [
    "catalog-search",
    "genre-filter",
    "decade-filter",
    "duration-filter",
    "language-filter",
  ]) {
    byId(id).addEventListener("input", renderCatalog);
    byId(id).addEventListener("change", renderCatalog);
  }
  byId("clear-filters").addEventListener("click", () => {
    for (const id of [
      "catalog-search",
      "genre-filter",
      "decade-filter",
      "duration-filter",
      "language-filter",
    ]) {
      byId(id).value = "";
    }
    renderCatalog();
    setStatus("Busca e filtros locais limpos.");
    byId("catalog-search").focus();
  });
  byId("queue-filter").addEventListener("change", renderQueue);
  byId("import-sample").addEventListener("click", () => {
    const imported = engine.importSample();
    byId("queue-filter").value = "candidate";
    byId("import-summary").textContent =
      imported > 0
        ? `${imported} registros fictícios carregados na fila. Nenhuma duplicata foi criada.`
        : "A amostra já foi importada; nenhuma duplicata foi criada.";
    byId("import-sample").disabled = imported === 0;
    renderQueue();
    setStatus(
      imported > 0
        ? "Amostra local importada para revisão; nenhum serviço externo foi consultado."
        : "A amostra já estava na fila; nenhum registro foi repetido.",
    );
  });
  byId("close-detail").addEventListener("click", closeDetail);
  byId("simulate-watch").addEventListener("click", () => {
    const result = engine.resolvePlayback(selectedFilmId);
    byId("playback-copy").textContent = result.message;
    byId("mock-player").hidden = result.kind !== "simulated-player";
    byId("record-fallback").hidden = result.kind !== "fallback";
    setStatus(
      result.kind === "simulated-player"
        ? "Simulação local concluída; nenhum conteúdo foi carregado."
        : "Limitação exibida; catálogo mantido sem navegação externa.",
    );
  });
  byId("record-fallback").addEventListener("click", () => {
    const film = engine.getFilm(selectedFilmId);
    byId("playback-copy").textContent =
      `Intenção fictícia registrada localmente para ${film.title}. Nenhum endereço foi aberto.`;
    byId("record-fallback").hidden = true;
    setStatus("Intenção registrada somente em memória; nenhum destino foi navegado.");
  });
  byId("simulate-failure").addEventListener("click", () => {
    byId("mock-player").hidden = true;
    byId("record-fallback").hidden = true;
    byId("playback-copy").textContent =
      "Falha/timeout simulado. A ficha continua disponível; tente novamente ou retorne ao catálogo.";
    setStatus("Falha de reprodução simulada localmente; nenhuma requisição foi enviada.");
  });
  byId("suspend-film").addEventListener("click", () => {
    const film = engine.getFilm(selectedFilmId);
    if (!engine.suspend(selectedFilmId)) return;
    byId("film-detail").hidden = true;
    renderCatalog();
    renderQueue();
    switchView("catalog");
    setStatus(`${film.title} suspenso; a ficha e as ações de reprodução saíram da vitrine.`);
    byId("catalog-title").focus();
  });

  byId("catalog-title").setAttribute("tabindex", "-1");
  renderCatalog();
  renderQueue();
}
