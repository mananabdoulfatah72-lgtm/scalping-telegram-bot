// Everything here is a comfort: each page also works without it.
"use strict";

document.documentElement.classList.add("js");

const all = (selector, root = document) => [...root.querySelectorAll(selector)];
const one = (selector, root = document) => root.querySelector(selector);

/** A new element: make("a", {class: "who", href: "/x"}, "text", child). Texts are never read as HTML. */
function make(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) if (value !== null && value !== false) node.setAttribute(name, value === true ? "" : value);
  node.append(...children.filter((child) => child !== null && child !== ""));
  return node;
}

document.addEventListener("DOMContentLoaded", () => {
  menu();
  forms();
  uploads();
  watch();
  copies();
  letter();
  charts();
  choices();
  tables();
  lines();
  report();
  answers();
  countries();
  // « owedback demo » and links to /?demo open the demonstration at once; going back must not open it again
  if (new URLSearchParams(location.search).has("demo")) {
    history.replaceState(null, "", location.pathname);
    one('form[action$="/demo"] button')?.click();
  }
  // A page that shows something once: refreshing it must not create a second one
  const once = one("[data-address]");
  if (once) history.replaceState(null, "", once.dataset.address);
  for (const button of all("[data-print]")) button.addEventListener("click", () => window.print());
});

// --- menu on a phone -----------------------------------------------------------------------------------------------------

function menu() {
  const rail = one("#rail");
  const button = one("[data-menu]");
  if (!rail || !button) return;
  const show = (open) => {
    rail.classList.toggle("open", open);
    button.setAttribute("aria-expanded", String(open));
    if (open) one("a", rail)?.focus();
  };
  button.addEventListener("click", (event) => {
    event.stopPropagation();
    show(!rail.classList.contains("open"));
  });
  document.addEventListener("click", (event) => {
    if (rail.classList.contains("open") && !rail.contains(event.target)) show(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && rail.classList.contains("open")) {
      show(false);
      button.focus();
    }
  });
}

// --- forms ---------------------------------------------------------------------------------------------------------------

function forms() {
  const remember = "owb-place";
  const place = JSON.parse(sessionStorage.getItem(remember) || "null");
  sessionStorage.removeItem(remember);
  if (place && place.path === location.pathname && !location.hash) window.scrollTo({ top: place.top, behavior: "instant" });

  document.addEventListener("submit", (event) => {
    const form = event.target;
    if (event.defaultPrevented) return;
    // Leaving a message somebody has rewritten is asked twice, like any other loss
    const text = form.matches("[data-letter]") ? null : one("[data-letter] textarea");
    const question = form.dataset.confirm || (text && text.value !== text.defaultValue ? text.form.dataset.unsaved : "");
    if (question && !window.confirm(question)) {
      event.preventDefault();
      if ("submitOnChange" in form.dataset) form.reset();
      return;
    }
    if (form.method !== "post") return;
    if (form.dataset.sending) {
      event.preventDefault();
      return;
    }
    // One click, one request. The place on the page is found again after the answer.
    form.dataset.sending = "yes";
    sessionStorage.setItem(remember, JSON.stringify({ path: location.pathname, top: window.scrollY }));
    if (form.dataset.busy && event.submitter) event.submitter.textContent = form.dataset.busy;
  });
  window.addEventListener("pageshow", () => all("form[data-sending]").forEach((form) => delete form.dataset.sending));

  for (const form of all("form[data-submit-on-change]")) form.addEventListener("change", () => form.requestSubmit());
  for (const label of all('label[role="button"]')) {
    label.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        label.click();
      }
    });
  }
}

// --- adding invoices -----------------------------------------------------------------------------------------------------

function uploads() {
  const input = one("#files");
  if (!input) return;
  const form = input.form;
  const words = input.dataset;
  let tray = null;
  let added = false;
  let running = false;
  const waiting = [];
  let reading = 0; // files sent, read a little later
  const told = new Map(); // each line of the list, to ask again what its file says

  input.addEventListener("change", () => {
    add([...input.files]);
    input.value = "";
  });

  // Dropping files works on the whole page
  let depth = 0;
  let veil = null;
  const carries = (event) => [...(event.dataTransfer?.types || [])].includes("Files");
  const lift = () => {
    depth = 0;
    veil?.remove();
    veil = null;
  };
  window.addEventListener("dragenter", (event) => {
    if (!carries(event)) return;
    depth += 1;
    if (!veil) document.body.append((veil = make("div", { class: "veil" }, words.drop)));
  });
  window.addEventListener("dragleave", (event) => {
    if (carries(event) && --depth <= 0) lift();
  });
  window.addEventListener("dragover", (event) => carries(event) && event.preventDefault());
  window.addEventListener("drop", (event) => {
    if (!carries(event)) return;
    event.preventDefault();
    lift();
    add([...event.dataTransfer.files]);
  });

  function open() {
    if (tray) return;
    const close = make("button", { type: "button", class: "link" }, words.close);
    close.addEventListener("click", () => {
      tray.remove();
      tray = null;
      if (added) location.assign(location.pathname);
    });
    tray = make("section", { class: "tray", "aria-label": words.title }, make("header", {}, make("strong", {}, words.title), close), make("ul", { "aria-live": "polite" }));
    document.body.append(tray);
  }

  function add(files) {
    if (!files.length) return;
    open();
    for (const file of files) {
      const row = make("li", {}, make("span", { class: "file" }, file.name), make("p", { class: "muted" }, words.reading));
      one("ul", tray).append(row);
      waiting.push([file, row]);
    }
    if (!running) run();
  }

  async function run() {
    running = true;
    let last = null;
    let count = 0;
    while (waiting.length) {
      const [file, row] = waiting.shift();
      last = await send(file, row);
      count += 1;
      row.scrollIntoView({ block: "nearest" });
    }
    running = false;
    // A single invoice, read without trouble: go straight to it
    if (count === 1 && last && !last.error && last.invoices.length === 1) location.assign(last.invoices[0].url);
    else if (!reading) refresh(true);
  }

  // The other page of a photo, or an older invoice, can come after: lines in doubt are asked again at once, all of them at the end
  async function refresh(all) {
    for (const [row, [address, doubt]] of [...told]) {
      const now = all || doubt ? await ask(address) : null;
      if (now && !now.waiting && row.isConnected) show(row, now);
    }
  }

  async function send(file, row) {
    const data = new FormData();
    data.append("csrf", form.elements.csrf.value);
    data.append("files", file);
    let result = null;
    let problem = words.lost;
    try {
      const answer = await fetch(form.action, { method: "POST", body: data, headers: { Accept: "application/json" } });
      const body = await answer.json();
      if (answer.ok) result = body.results[0];
      else problem = body.message || problem;
    } catch {
      // the connection was lost: the sentence says so
    }
    if (result && !result.waiting) show(row, result);
    else row.replaceChildren(one(".file", row), make("p", { class: result ? "muted" : "bad" }, result ? words.later : problem));
    if (result?.waiting) {
      added = true;
      follow(row, result.state_url);
    }
    return result;
  }

  // A scan is read a little later: ask until it is done, as long as the list is open
  async function follow(row, address) {
    reading += 1;
    let result = null;
    for (let turn = 0; turn < 400 && row.isConnected && (!result || result.waiting); turn += 1) {
      await pause(turn < 20 ? 3000 : 10000);
      result = await ask(address);
    }
    reading -= 1;
    if (!result || result.waiting || !row.isConnected) return;
    show(row, result);
    if (result.joined || (!running && !reading)) refresh(!running && !reading);
  }

  function show(row, result) {
    row.replaceChildren(one(".file", row));
    if (!result.again && result.state_url) told.set(row, [result.state_url, result.error || result.invoices.some((invoice) => invoice.problems.length)]);
    if (result.invoices.length) added = true;
    for (const invoice of result.invoices.slice(0, 5)) {
      const state = result.again ? words.again : invoice.dispute ? words.linked : invoice.problems.join(", ") || words.fine;
      row.append(
        make("p", {}, make("a", { href: invoice.dispute || invoice.url }, `${invoice.supplier}, ${invoice.number}`), " ", invoice.claim ? make("strong", { class: "bad" }, invoice.claim) : ""),
        make("p", { class: invoice.problems.length && !result.again ? "small" : "small muted" }, state),
      );
    }
    if (result.joined) row.append(make("p", { class: "small muted" }, result.joined));
    if (result.invoices.length > 5) row.append(make("p", { class: "small muted" }, `+ ${result.invoices.length - 5}`));
    if (result.error) row.append(make("p", { class: "bad" }, result.error), result.type_url ? make("a", { href: result.type_url }, words.type) : "");
  }
}

// --- what is being read -------------------------------------------------------------------------------------------------------

const pause = (time) => new Promise((done) => setTimeout(done, time));

async function ask(address) {
  try {
    const answer = await fetch(address, { headers: { Accept: "application/json" } });
    return answer.ok ? await answer.json() : null;
  } catch {
    return null; // no connection for now: the next turn asks again
  }
}

// The page shows a file that is being read: load it again once the reading has moved
async function watch() {
  const place = one("[data-watch]");
  if (!place) return;
  for (let turn = 0; turn < 400; turn += 1) {
    await pause(turn < 20 ? 3000 : 10000);
    if (document.hidden) continue;
    const now = await ask(place.dataset.watch);
    const moved = now && String(now.waiting) !== place.dataset.before;
    if (moved && !one(".tray") && !document.activeElement?.matches("input, textarea, select")) return void location.reload();
  }
}

// --- copying -------------------------------------------------------------------------------------------------------------

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    // An address without https has no clipboard: use the old way
    const area = make("textarea", { class: "sr", readonly: true });
    area.value = text;
    document.body.append(area);
    area.select();
    document.execCommand("copy");
    area.remove();
  }
}

function copies() {
  for (const button of all("button[data-copy]")) {
    button.addEventListener("click", async () => {
      const source = document.getElementById(button.dataset.from) || one("[data-copy-source]", button.parentElement);
      await copy(source.value);
      const word = [...button.childNodes].findLast((node) => node.nodeType === Node.TEXT_NODE && node.data.trim());
      const before = word.data;
      word.data = button.dataset.copy;
      setTimeout(() => (word.data = before), 1800);
    });
  }
}

// --- the message to a supplier -------------------------------------------------------------------------------------------

function letter() {
  const form = one("[data-letter]");
  if (!form) return;
  const link = one("[data-mailto]", form);
  const to = one("[data-to]", form);
  const subject = one("[data-subject]", form);
  const body = one("[data-body]", form);
  const long = one("[data-long]", form);
  const grow = () => {
    body.style.height = "auto";
    body.style.height = `${body.scrollHeight + 4}px`;
  };
  // Windows opens no address longer than about 2,000 characters: beyond, the text is copied instead
  const build = (text) => `mailto:${encodeURIComponent(to.value.trim()).replaceAll("%40", "@")}?subject=${encodeURIComponent(subject.value)}${text ? `&body=${encodeURIComponent(text)}` : ""}`;
  const update = () => {
    const full = build(body.value.replaceAll("\n", "\r\n"));
    const fits = full.length < 1950;
    link.href = fits ? full : build("");
    link.dataset.cut = fits ? "" : "yes";
  };
  link.addEventListener("click", () => {
    if (!link.dataset.cut) return;
    copy(body.value);
    long.hidden = false;
  });
  for (const field of [to, subject, body]) field.addEventListener("input", update);
  body.addEventListener("input", grow);
  update();
  grow();
}

// --- charts --------------------------------------------------------------------------------------------------------------

function charts() {
  for (const chart of all(".chart")) {
    const drawing = one("svg", chart);
    const points = all(".point", chart).map((node) => ({ node, x: Number(one(".dot", node).getAttribute("cx")), y: Number(one(".dot", node).getAttribute("cy")) }));
    const tip = make("div", { class: "tip", role: "status", hidden: true });
    chart.append(tip);
    let shown = null;
    const show = (point) => {
      if (shown === point) return;
      shown?.node.classList.remove("on");
      shown = point;
      tip.hidden = !point;
      if (!point) return;
      point.node.classList.add("on");
      const { value, label, detail } = point.node.dataset;
      tip.replaceChildren(make("strong", {}, value), label, ...(detail ? [make("br"), detail] : []));
      const scale = drawing.clientWidth / drawing.viewBox.baseVal.width;
      const half = tip.offsetWidth / 2;
      tip.style.left = `${Math.min(Math.max(point.x * scale, half), drawing.clientWidth - half)}px`;
      tip.style.top = `${point.y * scale}px`;
    };
    drawing.addEventListener("pointermove", (event) => {
      const box = drawing.getBoundingClientRect();
      const x = ((event.clientX - box.left) / box.width) * drawing.viewBox.baseVal.width;
      show(points.reduce((best, point) => (Math.abs(point.x - x) < Math.abs(best.x - x) ? point : best)));
    });
    drawing.addEventListener("pointerleave", () => show(null));
    for (const point of points) {
      point.node.addEventListener("focusin", () => show(point));
      point.node.addEventListener("focusout", () => show(null));
    }
  }
}

// --- small tools ---------------------------------------------------------------------------------------------------------

function choices() {
  for (const box of all("[data-choices]")) {
    const buttons = all("[data-show]", box);
    for (const button of buttons) {
      button.addEventListener("click", () => {
        for (const other of buttons) {
          other.setAttribute("aria-pressed", String(other === button));
          document.getElementById(other.dataset.show).hidden = other !== button;
        }
      });
    }
  }
}

function tables() {
  for (const box of all("[data-all]")) {
    const form = box.form;
    const rows = all('tbody input[type="checkbox"]', form);
    const total = one("[data-total]", form);
    const show = total && new Intl.NumberFormat(form.dataset.locale, { style: "currency", currency: form.dataset.sum });
    const update = () => {
      const chosen = rows.filter((row) => row.checked);
      box.checked = chosen.length === rows.length;
      box.indeterminate = chosen.length > 0 && chosen.length < rows.length;
      if (total) total.textContent = show.format(chosen.reduce((sum, row) => sum + Number(row.dataset.amount), 0));
    };
    box.addEventListener("change", () => {
      for (const row of rows) row.checked = box.checked;
      update();
    });
    for (const row of rows) row.addEventListener("change", update);
    update();
  }
}

function lines() {
  const table = one("[data-lines]");
  const more = one("[data-add-line]");
  if (!table || !more) return;
  const body = one("tbody", table);
  more.addEventListener("click", () => {
    const row = body.lastElementChild.cloneNode(true);
    for (const field of all("input", row)) field.value = "";
    body.append(row);
    one("input", row).focus();
  });
  body.addEventListener("click", (event) => {
    const button = event.target.closest("[data-remove-line]");
    if (!button) return;
    const row = button.closest("tr");
    if (body.children.length > 1) row.remove();
    else for (const field of all("input", row)) field.value = "";
  });
}

/** The browser knows the name of every country in every language. */
function countries() {
  const names = new Intl.DisplayNames([document.documentElement.lang], { type: "region" });
  for (const list of all("select[data-countries]")) {
    const options = all("option[value]", list).filter((option) => option.value);
    for (const option of options) option.textContent = names.of(option.value);
    options.sort((a, b) => a.textContent.localeCompare(b.textContent)).forEach((option) => list.append(option));
  }
}

/** What the owner of a business says of a problem, kept as soon as it is said. */
function answers() {
  const form = one("[data-answers]");
  if (!form) return;
  form.addEventListener("change", async (event) => {
    const place = event.target.closest("fieldset");
    const data = new FormData();
    data.append("csrf", form.elements.csrf.value);
    data.append(event.target.name, event.target.value);
    let result = null;
    try {
      const answer = await fetch(location.pathname, { method: "POST", body: data, headers: { Accept: "application/json" } });
      if (answer.ok) result = await answer.json();
    } catch {
      // the program was closed: the sentence says so
    }
    one(".bad", place)?.remove();
    if (result) one("[data-left]").textContent = result.text;
    else {
      event.target.checked = false;
      place.append(make("p", { class: "bad" }, form.dataset.lost));
    }
  });
}

/** Only the fields the chosen problem needs. */
function report() {
  const form = one("[data-report]");
  if (!form) return;
  const choice = one("select[name=code]", form);
  const update = () => {
    for (const field of all("[data-for]", form)) field.hidden = !field.dataset.for.split(" ").includes(choice.value);
  };
  choice.addEventListener("change", update);
  update();
}
