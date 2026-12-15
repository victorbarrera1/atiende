/* atiende chat widget. Embed with:
 *   <script src="https://your-server/widget.js" data-title="Help" defer></script>
 * Options (data- attributes): title, lang ("en" or "es"), color, open ("true" to start open).
 * No dependencies, no cookies, no tracking. All text is inserted as text, never as HTML. */
(function () {
  "use strict";
  var script = document.currentScript;
  if (!script) return;
  var base = new URL(script.src, location.href).origin;
  var opts = script.dataset || {};
  var lang = (opts.lang || navigator.language || "en").slice(0, 2) === "es" ? "es" : "en";
  var T = {
    en: { open: "Questions? Ask us", placeholder: "Type your question", send: "Send", hello: "Hi! Ask me anything about our help pages. If I'm not sure, I'll pass you to a person.",
          source: "Source", email: "Your email", leave: "Send", thanks: "Thanks! A person from our team will write to you.", error: "Something went wrong. Please try again.", close: "Close" },
    es: { open: "¿Dudas? Pregúntanos", placeholder: "Escribe tu pregunta", send: "Enviar", hello: "¡Hola! Pregúntame lo que quieras sobre nuestras páginas de ayuda. Si no estoy seguro, te paso con una persona.",
          source: "Fuente", email: "Tu correo", leave: "Enviar", thanks: "¡Gracias! Una persona del equipo te va a escribir.", error: "Algo falló. Inténtalo de nuevo.", close: "Cerrar" }
  }[lang];
  var color = /^#[0-9a-fA-F]{3,8}$/.test(opts.color || "") ? opts.color : "#2f6f4e";
  var title = opts.title || "Help";

  var host = document.createElement("div");
  host.setAttribute("data-atiende", "");
  document.body.appendChild(host);
  var root = host.attachShadow ? host.attachShadow({ mode: "open" }) : host;

  var style = document.createElement("style");
  style.textContent =
    ":host{all:initial}*{box-sizing:border-box;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}" +
    ".btn{position:fixed;right:20px;bottom:20px;border:0;border-radius:24px;padding:12px 18px;background:" + color + ";color:#fff;font-size:15px;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.2);z-index:2147483000}" +
    ".panel{position:fixed;right:20px;bottom:20px;width:360px;max-width:calc(100vw - 24px);height:520px;max-height:calc(100vh - 40px);background:#fff;border-radius:14px;box-shadow:0 10px 40px rgba(0,0,0,.25);display:none;flex-direction:column;overflow:hidden;z-index:2147483001;color:#1d2330}" +
    ".panel.open{display:flex}.head{background:" + color + ";color:#fff;padding:14px 16px;font-weight:600;display:flex;justify-content:space-between;align-items:center}" +
    ".x{background:none;border:0;color:#fff;font-size:20px;cursor:pointer;line-height:1}" +
    ".log{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:10px;background:#f6f7f9}" +
    ".msg{max-width:85%;padding:9px 12px;border-radius:12px;font-size:14px;line-height:1.45;white-space:pre-wrap;word-wrap:break-word}" +
    ".bot{background:#fff;border:1px solid #e3e6eb;align-self:flex-start}.me{background:" + color + ";color:#fff;align-self:flex-end}" +
    ".src{display:block;margin-top:6px;font-size:12px;color:#5b6475}.src a{color:" + color + "}" +
    "form{display:flex;gap:8px;padding:10px;border-top:1px solid #e3e6eb;background:#fff}" +
    "input{flex:1;border:1px solid #cfd4dc;border-radius:8px;padding:9px 10px;font-size:14px}" +
    "form button{border:0;border-radius:8px;padding:0 14px;background:" + color + ";color:#fff;font-size:14px;cursor:pointer}" +
    ".handoff{display:flex;gap:6px;margin-top:8px}.handoff input{padding:7px 8px;font-size:13px}.handoff button{border:0;border-radius:6px;background:" + color + ";color:#fff;padding:0 10px;cursor:pointer}";
  root.appendChild(style);

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }

  var button = el("button", "btn", T.open);
  var panel = el("div", "panel");
  var head = el("div", "head");
  head.appendChild(el("span", "", title));
  var close = el("button", "x", "×");
  close.setAttribute("aria-label", T.close);
  head.appendChild(close);
  var log = el("div", "log");
  log.setAttribute("aria-live", "polite");
  var form = el("form");
  var input = el("input");
  input.placeholder = T.placeholder;
  input.maxLength = 1000;
  input.setAttribute("aria-label", T.placeholder);
  form.appendChild(input);
  form.appendChild(el("button", "", T.send));
  panel.appendChild(head);
  panel.appendChild(log);
  panel.appendChild(form);
  root.appendChild(button);
  root.appendChild(panel);

  function show(open) {
    panel.classList.toggle("open", open);
    button.style.display = open ? "none" : "";
    if (open) input.focus();
  }
  button.addEventListener("click", function () { show(true); });
  close.addEventListener("click", function () { show(false); });

  function say(cls, text) {
    var node = el("div", "msg " + cls, text);
    log.appendChild(node);
    log.scrollTop = log.scrollHeight;
    return node;
  }

  function post(path, body) {
    return fetch(base + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }

  function sources(node, list) {
    list.forEach(function (s, i) {
      var line = el("span", "src", T.source + (list.length > 1 ? " " + (i + 1) : "") + ": ");
      if (s.url && /^https?:\/\//.test(s.url)) {
        var a = el("a", "", s.title);
        a.href = s.url; a.target = "_blank"; a.rel = "noopener noreferrer";
        line.appendChild(a);
      } else {
        line.appendChild(document.createTextNode(s.title));
      }
      node.appendChild(line);
    });
  }

  function handoff(node, id) {
    var box = el("form", "handoff");
    var email = el("input");
    email.type = "email"; email.required = true; email.placeholder = T.email; email.maxLength = 200;
    box.appendChild(email);
    box.appendChild(el("button", "", T.leave));
    box.addEventListener("submit", function (e) {
      e.preventDefault();
      post("/api/handoff", { id: id, contact: email.value }).then(function () {
        box.replaceWith(el("span", "src", T.thanks));
      }, function () { say("bot", T.error); });
    });
    node.appendChild(box);
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var q = input.value.trim();
    if (!q) return;
    input.value = "";
    say("me", q);
    var wait = say("bot", "…");
    post("/api/ask", { question: q }).then(function (reply) {
      wait.textContent = reply.text;
      sources(wait, reply.sources || []);
      if (!reply.answered && reply.handoff) handoff(wait, reply.handoff);
    }, function () { wait.textContent = T.error; });
  });

  say("bot", T.hello);
  if (opts.open === "true") show(true);
})();
