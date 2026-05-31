const fs = require("fs");
const vm = require("vm");

const root = __dirname;
const html = fs.readFileSync(`${root}/eclipse_analysis_app.html`, "utf8");
const dataJs = fs.readFileSync(`${root}/data/eclipse_data.js`, "utf8");
const inlineScripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((match) => match[1]);

const elements = new Map();
const canvasIds = new Set(["normalChart", "comparisonChart", "windResidualChart", "eclipseFitChart"]);

function context2d() {
  const ctx = {};
  [
    "arc",
    "beginPath",
    "clearRect",
    "fill",
    "fillRect",
    "fillText",
    "lineTo",
    "moveTo",
    "restore",
    "rotate",
    "save",
    "scale",
    "stroke",
    "translate"
  ].forEach((name) => {
    ctx[name] = () => {};
  });
  return ctx;
}

function element(id) {
  if (!elements.has(id)) {
    const el = {
      id,
      value: id === "degreeSelect" ? "2" : id === "windowSelect" ? "window" : id === "regionSelect" ? "all" : "",
      style: {},
      addEventListener: () => {},
      getBoundingClientRect: () => ({ width: 800, height: 320 }),
      getContext: () => context2d(),
      innerHTML: "",
      textContent: ""
    };
    elements.set(id, el);
  }
  return elements.get(id);
}

const sandbox = {
  console,
  Map,
  Math,
  Number,
  Set,
  String,
  Date,
  Array,
  window: {
    devicePixelRatio: 1,
    addEventListener: () => {}
  },
  document: {
    getElementById: element
  }
};
sandbox.window.window = sandbox.window;
sandbox.window.document = sandbox.document;

const context = vm.createContext(sandbox);
vm.runInContext(dataJs, context, { filename: "data/eclipse_data.js" });
for (const script of inlineScripts) {
  vm.runInContext(script, context, { filename: "eclipse_analysis_app.html" });
}

const rows = String(element("kpiRows").textContent);
const windowRows = String(element("kpiWindowRows").textContent);
if (rows !== "720" || windowRows !== "8") {
  throw new Error(`Unexpected rendered KPIs: rows=${rows}, windowRows=${windowRows}`);
}

console.log(JSON.stringify({ rows, windowRows, runtime: "ok" }));
