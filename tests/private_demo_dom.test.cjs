const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const artifact = path.join(__dirname, "..", "private-pilot-preview.html");

class FakeElement {
  constructor(tag = "div", id = "") {
    this.tagName = tag.toUpperCase();
    this.id = id;
    this.children = [];
    this.listeners = {};
    this.attributes = {};
    this.dataset = {};
    this.hidden = false;
    this.disabled = false;
    this.value = "";
    this.className = "";
    this.isConnected = true;
    this._text = "";
  }

  set textContent(value) {
    this._text = String(value ?? "");
    this.children = [];
  }

  get textContent() {
    return this._text + this.children.map((child) => child.textContent).join("");
  }

  append(...elements) {
    for (const element of elements) {
      if (element && typeof element === "object") this.children.push(element);
    }
  }

  replaceChildren(...elements) {
    this.children = [];
    this.append(...elements);
  }

  addEventListener(name, callback) {
    (this.listeners[name] ||= []).push(callback);
  }

  setAttribute(name, value) {
    this.attributes[name] = String(value);
  }

  getAttribute(name) {
    return this.attributes[name] ?? null;
  }

  focus() {
    this.ownerDocument.activeElement = this;
  }

  click() {
    if (this.disabled) return;
    for (const callback of this.listeners.click || []) callback({ target: this });
  }
}

class FakeDocument {
  constructor() {
    this.elements = new Map();
    this.viewPanels = ["catalog", "curation", "about"].map((view) => {
      const panel = this.add(`${view}-view`);
      panel.dataset.view = view;
      return panel;
    });
    this.tabs = ["catalog", "curation", "about"].map((view) => {
      const button = this.add(`tab-${view}`, "button");
      button.dataset.viewTab = view;
      return button;
    });
    for (const id of [
      "demo-status", "catalog-grid", "catalog-empty", "review-list",
      "queue-empty", "catalog-count", "queue-count", "featured-shelf",
      "shorts-shelf", "catalog-search", "genre-filter", "decade-filter",
      "duration-filter", "language-filter", "queue-filter", "film-detail",
      "detail-title", "detail-summary", "detail-metadata", "playback-copy",
      "mock-player", "record-fallback", "catalog-title", "close-detail",
      "import-sample", "import-summary",
      "simulate-watch", "simulate-failure", "suspend-film", "clear-filters",
    ]) {
      this.add(id, id === "simulate-watch" ||
        id === "simulate-failure" ||
        id === "suspend-film" ||
        id === "close-detail" ||
        id === "record-fallback" ||
        id === "import-sample" ||
        id === "clear-filters"
        ? "button"
        : "div");
    }
    this.getElementById("queue-filter").value = "candidate";
    this.ownerDocument = this;
    this.elements.forEach((element) => {
      element.ownerDocument = this;
    });
  }

  add(id, tag = "div") {
    const element = new FakeElement(tag, id);
    element.ownerDocument = this;
    this.elements.set(id, element);
    return element;
  }

  getElementById(id) {
    return this.elements.get(id) || null;
  }

  createElement(tag) {
    const element = new FakeElement(tag);
    element.ownerDocument = this;
    return element;
  }

  querySelectorAll(selector) {
    if (selector === "[data-view]") return this.viewPanels;
    if (selector === "[data-view-tab]") return this.tabs;
    return [];
  }
}

const find = (root, predicate) => {
  if (predicate(root)) return root;
  for (const child of root.children || []) {
    const result = find(child, predicate);
    if (result) return result;
  }
  return null;
};

const clickButton = (root, label, { enabled = true } = {}) => {
  const button = find(
    root,
    (element) =>
      element.tagName === "BUTTON" &&
      element.textContent.trim() === label &&
      (!enabled || !element.disabled),
  );
  assert.ok(button, `botão disponível não encontrado: ${label}`);
  button.click();
  return button;
};

test("HTML entregue executa o caminho candidato → aprovação → ficha → simulação → suspensão", () => {
  const html = fs.readFileSync(artifact, "utf8");
  const dataMatch = html.match(
    /<script>window\.DEMO_FILMS = ([\s\S]*?);<\/script>\s*<script>([\s\S]*?)<\/script>/,
  );
  assert.ok(dataMatch, "fixtures e comportamento devem estar inline no HTML entregue");
  const films = JSON.parse(dataMatch[1]);
  const document = new FakeDocument();
  const context = {
    document,
    DEMO_FILMS: films,
    console,
  };
  context.globalThis = context;
  vm.runInNewContext(dataMatch[2], context);

  assert.equal(
    document.getElementById("catalog-count").textContent,
    "5 filmes aprovados",
  );
  assert.doesNotMatch(
    document.getElementById("catalog-grid").textContent,
    /Cartas de Sal|trailer oficial|outro envio/i,
  );
  document.tabs.find((tab) => tab.dataset.viewTab === "curation").click();
  document.getElementById("import-sample").click();
  assert.match(document.getElementById("import-summary").textContent, /3 registros fictícios carregados/);
  clickButton(document.getElementById("review-list"), "Começar revisão");
  assert.equal(document.getElementById("queue-filter").value, "review");
  clickButton(
    document.getElementById("review-list"),
    "Aprovar filme completo",
  );
  assert.equal(document.getElementById("catalog-view").hidden, false);
  assert.equal(document.getElementById("tab-catalog").getAttribute("aria-pressed"), "true");
  assert.equal(
    document.getElementById("catalog-count").textContent,
    "6 filmes aprovados",
  );

  const search = document.getElementById("catalog-search");
  search.value = "cartas de sal";
  for (const listener of search.listeners.input || []) listener();
  assert.match(document.getElementById("catalog-count").textContent, /1 filme aprovado/);
  clickButton(document.getElementById("catalog-grid"), "Abrir ficha");
  assert.equal(document.getElementById("film-detail").hidden, false);
  assert.equal(document.getElementById("detail-title").textContent, "Cartas de Sal");

  document.getElementById("simulate-watch").click();
  assert.equal(document.getElementById("mock-player").hidden, false);
  assert.match(document.getElementById("playback-copy").textContent, /nenhum vídeo/i);
  document.getElementById("suspend-film").click();
  assert.equal(document.getElementById("film-detail").hidden, true);
  assert.equal(document.getElementById("catalog-empty").hidden, false);
  assert.equal(document.getElementById("catalog-grid").children.length, 0);
  assert.match(document.getElementById("demo-status").textContent, /suspenso/i);

  document.tabs.find((tab) => tab.dataset.viewTab === "curation").click();
  const queueFilter = document.getElementById("queue-filter");
  queueFilter.value = "approved";
  for (const listener of queueFilter.listeners.change || []) listener();
  while (document.getElementById("review-list").children.length) {
    clickButton(document.getElementById("review-list"), "Suspender");
  }
  document.tabs.find((tab) => tab.dataset.viewTab === "catalog").click();
  search.value = "";
  for (const listener of search.listeners.input || []) listener();
  assert.equal(document.getElementById("catalog-count").textContent, "0 filmes aprovados");
  assert.equal(document.getElementById("catalog-grid").children.length, 0);
  assert.equal(document.getElementById("catalog-empty").hidden, false);
  assert.equal(document.getElementById("film-detail").hidden, true);
});
