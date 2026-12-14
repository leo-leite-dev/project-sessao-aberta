const test = require("node:test");
const assert = require("node:assert/strict");
const {
  DemoEngine,
  isCatalogEligible,
  normalizeText,
} = require("../sessao_aberta/private_demo.js");

const sample = () => [
  {
    id: "candidate-short",
    title: "Cartas de Sal",
    decision: "uncertain",
    workflow_status: "candidate",
    complete: true,
    authorized_source: true,
    upload_kind: "common_video",
    public: true,
    removed: false,
    work_key: "salt-letters",
    duration_minutes: 38,
    year: 2024,
    genres: ["Drama"],
    language: { confirmed: true, name: "Português" },
    channel: "Estúdio Aurora (fictício)",
    summary: "Uma carta atravessa cidades e décadas.",
    playback: { status: "available", price: "unknown" },
  },
  {
    id: "trailer",
    title: "Jardim Depois da Chuva — trailer oficial",
    decision: "uncertain",
    workflow_status: "candidate",
    complete: false,
    authorized_source: true,
    upload_kind: "common_video",
    public: true,
    removed: false,
    work_key: "garden-after-rain-trailer",
    duration_minutes: 3,
    playback: { status: "available", price: "unknown" },
  },
  {
    id: "duplicate",
    title: "Cartas de Sal — outro envio",
    decision: "uncertain",
    workflow_status: "review",
    complete: true,
    authorized_source: true,
    upload_kind: "common_video",
    public: true,
    removed: false,
    work_key: "salt-letters",
    duplicate_of: "candidate-short",
    duration_minutes: 38,
  },
];

test("prova o fluxo único: revisão, aprovação, busca acentuada, ficha/playback e suspensão", () => {
  const engine = new DemoEngine(sample());
  assert.equal(engine.startReview("candidate-short"), true);
  assert.equal(engine.canApprove("candidate-short"), true);
  assert.equal(engine.approve("candidate-short"), true);
  assert.equal(isCatalogEligible(engine.getFilm("candidate-short")), true);

  const found = engine.catalog({ query: "cartas de sal", genre: "Drama" });
  assert.deepEqual(found.map((film) => film.id), ["candidate-short"]);
  const playback = engine.resolvePlayback("candidate-short");
  assert.equal(playback.kind, "simulated-player");
  assert.match(playback.message, /nenhum vídeo.*mídia foi carregado/i);

  assert.equal(engine.suspend("candidate-short"), true);
  assert.deepEqual(engine.catalog({ query: "cartas de sal" }), []);
  assert.equal(
    engine.resolvePlayback("candidate-short").kind,
    "unavailable",
  );
});

test("bloqueia trailer, duplicata, incerteza e itens sem origem", () => {
  const engine = new DemoEngine(sample());
  engine.startReview("trailer");
  assert.equal(engine.canApprove("trailer"), false);
  assert.equal(engine.approve("trailer"), false);
  assert.equal(engine.canApprove("duplicate"), false);
  assert.equal(engine.approve("duplicate"), false);

  const noSource = {
    ...sample()[0],
    id: "no-source",
    workflow_status: "review",
    authorized_source: false,
    duplicate_of: undefined,
    work_key: "no-source",
  };
  const noSourceEngine = new DemoEngine([noSource]);
  assert.equal(noSourceEngine.canApprove("no-source"), false);
});

test("não lista dois uploads aprovados da mesma obra", () => {
  const first = {
    ...sample()[0],
    decision: "approved",
    workflow_status: "approved",
  };
  const second = {
    ...first,
    id: "duplicate-approved",
    title: "Cartas de Sal — cópia já aprovada na fixture",
  };
  const engine = new DemoEngine([first, second]);
  assert.deepEqual(
    engine.catalog().map((film) => film.id),
    ["candidate-short"],
  );
});

test("importa fixtures localmente uma vez, sem duplicar candidatos", () => {
  const engine = new DemoEngine([
    {
      ...sample()[0],
      id: "discovered-one",
      workflow_status: "discovered",
    },
    {
      ...sample()[1],
      id: "discovered-two",
      workflow_status: "discovered",
    },
  ]);
  assert.equal(engine.importSample(), 2);
  assert.equal(engine.importSample(), 0);
  assert.deepEqual(
    engine.films.map((film) => film.workflow_status),
    ["candidate", "candidate"],
  );
});

test("combina filtros e não usa idioma não confirmado como metadado", () => {
  const engine = new DemoEngine(sample());
  engine.startReview("candidate-short");
  engine.approve("candidate-short");
  assert.equal(
    engine.catalog({
      query: "cartas de sal",
      genre: "Drama",
      decade: "2020s",
      duration: "curta",
      language: "Português",
    }).length,
    1,
  );
  assert.equal(engine.catalog({ language: "Inglês" }).length, 0);
  assert.equal(normalizeText("AÇÃO — Café"), "acao — cafe");
});

test("estados de fallback explicam bloqueio, região, preço e incerteza sem URL", () => {
  for (const [status, price, expected] of [
    ["embedding_blocked", "unknown", /incorporação está bloqueada/i],
    ["region_blocked", "unknown", /disponibilidade regional/i],
    ["available", "payment_required", /pode exigir pagamento/i],
    ["unknown", "unknown", /não foi confirmado/i],
  ]) {
    const film = {
      ...sample()[0],
      id: `${status}-${price}`,
      decision: "approved",
      workflow_status: "approved",
      playback: { status, price },
    };
    const result = new DemoEngine([film]).resolvePlayback(film.id);
    assert.equal(result.kind, "fallback");
    assert.match(result.message, expected);
    assert.equal("url" in result, false);
  }
});
