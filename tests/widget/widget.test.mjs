// Runs widget.js in jsdom with a fake server. Run with: npm install && npm test
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { JSDOM } from "jsdom";

const code = readFileSync(new URL("../../src/atiende/static/widget.js", import.meta.url), "utf8");
const tick = () => new Promise((resolve) => setTimeout(resolve, 0));

function load(replies, dataset = {}) {
  const dom = new JSDOM("<!doctype html><body></body>", { url: "https://shop.test/page", runScripts: "outside-only" });
  const { window } = dom;
  const calls = [];
  window.fetch = (url, options) => {
    const body = JSON.parse(options.body);
    calls.push({ url, body });
    const reply = typeof replies === "function" ? replies(url, body) : replies.shift();
    return Promise.resolve({ ok: true, json: () => Promise.resolve(reply) });
  };
  Object.defineProperty(window.document, "currentScript", {
    get: () => ({ src: "https://help.shop.test/widget.js", dataset }),
  });
  window.eval(code);
  const host = window.document.querySelector("[data-atiende]");
  return { window, root: host.shadowRoot, calls };
}

async function ask(root, window, text) {
  root.querySelector(".panel > form input").value = text;
  root.querySelector(".panel > form").dispatchEvent(new window.Event("submit", { cancelable: true }));
  await tick();
  await tick();
}

test("opens, asks the server it was loaded from, and shows the cited source", async () => {
  const { window, root, calls } = load([
    {
      answered: true,
      text: "Delivery takes 2 to 5 days.",
      sources: [{ id: "shipping.md#delivery", title: "Shipping > Delivery", url: "https://shop.test/help#delivery" }],
      handoff: null,
    },
  ]);
  root.querySelector(".btn").click();
  assert.ok(root.querySelector(".panel").classList.contains("open"));
  await ask(root, window, "How long does delivery take?");
  assert.equal(calls[0].url, "https://help.shop.test/api/ask");
  assert.deepEqual(calls[0].body, { question: "How long does delivery take?" });
  const bots = root.querySelectorAll(".msg.bot");
  const last = bots[bots.length - 1];
  assert.match(last.textContent, /2 to 5 days/);
  const link = last.querySelector("a");
  assert.equal(link.href, "https://shop.test/help#delivery");
  assert.equal(link.rel, "noopener noreferrer");
});

test("a handoff asks for an email and sends it with the handoff id", async () => {
  const { window, root, calls } = load([
    { answered: false, text: "I've passed it to a person.", sources: [], handoff: "abc123" },
    { ok: true },
  ]);
  await ask(root, window, "Do you take crypto?");
  const form = root.querySelector(".handoff");
  assert.ok(form, "email form shown");
  form.querySelector("input").value = "ana@example.com";
  form.dispatchEvent(new window.Event("submit", { cancelable: true }));
  await tick();
  await tick();
  assert.deepEqual(calls[1], { url: "https://help.shop.test/api/handoff", body: { id: "abc123", contact: "ana@example.com" } });
  assert.equal(root.querySelector(".handoff"), null);
});

test("server text is shown as text, never as HTML", async () => {
  const { window, root } = load([
    {
      answered: true,
      text: '<img src=x onerror="alert(1)">',
      sources: [{ id: "a", title: "<b>x</b>", url: "javascript:alert(1)" }],
      handoff: null,
    },
  ]);
  await ask(root, window, "hi");
  assert.equal(root.querySelector(".log img"), null);
  assert.equal(root.querySelector(".log b"), null);
  assert.equal(root.querySelector(".log a"), null, "non-http links are not made clickable");
});

test("Spanish texts, custom title and a safe color", () => {
  const { root } = load([], { lang: "es", title: "Ayuda", color: "red;}body{display:none" });
  assert.equal(root.querySelector(".btn").textContent, "¿Dudas? Pregúntanos");
  assert.equal(root.querySelector(".head span").textContent, "Ayuda");
  assert.ok(!root.querySelector("style").textContent.includes("body{display:none"));
});
