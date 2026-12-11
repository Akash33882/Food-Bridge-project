export const state = { user: null, config: {categories: []}, language: localStorage.getItem("fb-language") || "en",
  map: null, charts: [], cleanup: null, route: "", dictionary: {}, generation: 0 };
export const $ = (selector, root = document) => root.querySelector(selector);
export const all = (selector, root = document) => Array.from(root.querySelectorAll(selector));
export const esc = (value = "") => String(value ?? "").replace(/[&<>"']/g, char => (
  {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[char]));
export const t = value => state.dictionary[value] || value;
export const tr = value => esc(t(value));
export const icon = name => '<i aria-hidden="true" data-lucide="' + esc(name) + '"></i>';
export const icons = () => { if (window.lucide) window.lucide.createIcons(); };
export const brand = (destination = "#/") => `<a class="brand" href="${destination}"><span class="logo">${icon("sprout")}</span><span class="brand-text">Food Bridge</span></a>`;
export const link = (text, url, symbol = "", variant = "outline") => `<a class="btn ${variant}" href="${esc(url)}">${symbol ? icon(symbol) : ""}${tr(text)}</a>`;
export const button = (text, action, symbol = "", variant = "outline") => `<button class="btn ${variant}" type="button" data-action="${esc(action)}">${symbol ? icon(symbol) : ""}${tr(text)}</button>`;
export const submit = (text = "Save", symbol = "") => `<button type="submit" class="btn primary">${symbol ? icon(symbol) : ""}${tr(text)}</button>`;
export const title = (name, subtitle = "", controls = "") => `<header class="heading between"><div><h1>${tr(name)}</h1>${subtitle ? `<p class="muted">${tr(subtitle)}</p>` : ""}</div>${controls}</header>`;
export const empty = (message, symbol = "inbox") => `<div class="empty">${icon(symbol)}${tr(message)}</div>`;
export const loading = () => `<div role="status" aria-label="${tr("Loading")}" class="grid three">${'<div class="skeleton"></div>'.repeat(3)}</div>`;
export const date = value => value ? new Intl.DateTimeFormat({en:"en-IN",kn:"kn-IN",hi:"hi-IN"}[state.language] || "en-IN",
  {day:"numeric",month:"short",year:"numeric",hour:"numeric",minute:"2-digit",timeZone:"Asia/Kolkata"}).format(new Date(value)) : "—";
export const number = value => new Intl.NumberFormat(({en:"en-IN",kn:"kn-IN",hi:"hi-IN"})[state.language] || "en-IN").format(value ?? 0);
export const indianInput = value => value ? new Date(new Date(value).getTime() + 330 * 60000).toISOString().slice(0, 16) : "";
export const indianDate = value => value ? new Date(value + ":00+05:30").toISOString() : null;
export function go(path) { window.location.hash = path.startsWith("#") ? path : "#" + path; }
export function notice(text, variant = "") { return `<p class="notice ${variant}">${tr(text)}</p>`; }
export function status(value = "") {
  const label = value === value.toUpperCase() ? value.toLowerCase().replace(/_/g, " ").replace(/^./, c => c.toUpperCase()) : value;
  const style = /expired|rejected|suspended|cancelled|disputed/i.test(value) ? "danger" :
    /pending|requested|draft|investigating/i.test(value) ? "warn" : "good";
  return `<span class="badge ${style}">${tr(label)}</span>`;
}
export function field(label, name, value = "", type = "text", options = "") {
  return `<label class="field ${type === "textarea" ? "wide" : ""}">${tr(label)}${type === "textarea" ?
    `<textarea name="${name}" ${options}>${esc(value)}</textarea>` :
    `<input name="${name}" type="${type}" value="${esc(value)}" ${options}>`}</label>`;
}
export function select(label, name, values, current = "", options = "") {
  return `<label class="field">${tr(label)}<select name="${name}" ${options}>${values.map(row => {
    const entry = Array.isArray(row) ? row : [row, row];
    return `<option value="${esc(entry[0])}" ${String(current) === String(entry[0]) ? "selected" : ""}>${tr(entry[1])}</option>`;
  }).join("")}</select></label>`;
}
export const check = (label, name, checked, extra = "") => `<label class="check wide"><input type="checkbox" name="${name}" ${checked ? "checked" : ""} ${extra}><span>${tr(label)}</span></label>`;
export const definition = values => `<dl>${values.map(([key, value]) => `<dt>${tr(key)}</dt><dd>${esc(value ?? "—")}</dd>`).join("")}</dl>`;
export function formData(form) { return Object.fromEntries(new FormData(form)); }
export function paint(content) { $("#view").innerHTML = `<div class="reveal">${content}</div>`; icons(); }
export function setTheme(value) { document.documentElement.dataset.theme = value; localStorage.setItem("fb-theme", value); }
export async function language(value) {
  const code = ["en","kn","hi"].includes(value) ? value : "en";
  try {
    state.dictionary = code === "en" ? {} : await fetch("/translations/" + code + ".json").then(r => r.json());
  } catch { state.dictionary = {}; }
  state.language = code;
  localStorage.setItem("fb-language", code);
  document.documentElement.lang = code;
}
let toastTimer, refreshTask;
export function toast(message, bad = false) {
  const target = $("#toast");
  clearTimeout(toastTimer);
  target.textContent = t(message);
  target.classList.toggle("bad", bad);
  target.hidden = false;
  toastTimer = setTimeout(() => { target.hidden = true; }, 4800);
}
async function refresh() {
  if (!refreshTask) refreshTask = fetch("/api/v1/auth/refresh", {method:"POST", headers:{"X-Food-Bridge":"1"}})
    .then(async result => {
      if (result.status === 409) {
        await new Promise(resolve => setTimeout(resolve, 300));
        result = await fetch("/api/v1/auth/refresh", {method:"POST", headers:{"X-Food-Bridge":"1"}});
      }
      return result.ok;
    }).finally(() => { refreshTask = null; });
  return refreshTask;
}
export async function api(path, options = {}) {
  const method = options.method || "GET";
  const multipart = options.data instanceof FormData;
  const headers = {"X-Food-Bridge":"1"};
  if (options.data && !multipart) headers["Content-Type"] = "application/json";
  const config = {method, headers, body:options.data ? (multipart ? options.data : JSON.stringify(options.data)) : undefined};
  let response;
  try {
    response = await fetch("/api/v1" + path, config);
    if (response.status === 401 && !path.startsWith("/auth/") && await refresh()) {
      response = await fetch("/api/v1" + path, config);
    }
  } catch {
    const error = new Error("Food Bridge could not reach the server.");
    error.status = 0;
    throw error;
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.detail || "This request could not be completed.");
    error.status = response.status;
    error.errors = data.errors || [];
    throw error;
  }
  return data;
}
export const send = (path, data, method = "POST") => api(path, {method,data});
export function showError(form, error) {
  let summary = $(".error", form);
  if (!summary) {
    summary = document.createElement("p");
    summary.className = "error";
    summary.setAttribute("role","alert");
    form.appendChild(summary);
  }
  all("[aria-invalid]", form).forEach(el => el.removeAttribute("aria-invalid"));
  for (const item of error.errors || []) {
    const fieldNode = form.elements.namedItem(item.field);
    if (fieldNode && fieldNode.setAttribute) fieldNode.setAttribute("aria-invalid", "true");
  }
  summary.textContent = t(error.message) + (error.errors || []).map(item => " " + t(item.field.replace(/_/g," ")) + " · " + t(item.message.replace(/^Value error, /, ""))).join("");
}
export function bindForm(form, operation) {
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const triggers = all("button", form);
    triggers.forEach(el => { el.disabled = true; });
    try { await operation(formData(form), form); }
    catch (error) { showError(form, error); }
    finally { triggers.forEach(el => { el.disabled = false; }); }
  });
}
export function modal(titleText, content, handler, submitText = "Save") {
  const root = $("#modal");
  root.innerHTML = `<h2 id="modal-title">${tr(titleText)}</h2><form class="dialog-form">${content}<div class="actions">${handler ? submit(submitText) : ""}${button("Close", "close-modal")}</div></form>`;
  root.showModal();
  if (handler) bindForm($("form", root), async (data, form) => { await handler(data, form); root.close(); });
  icons();
}
export function downloadText(filename, content) {
  const anchor = document.createElement("a");
  anchor.href = URL.createObjectURL(new Blob([content], {type:"text/plain;charset=utf-8"}));
  anchor.download = filename;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(anchor.href), 2000);
}
export function countdowns() {
  for (const target of all("[data-expiry]")) {
    const left = Math.max(0, new Date(target.dataset.expiry).getTime() - Date.now());
    const minutes = Math.floor(left / 60000), hours = Math.floor(minutes / 60);
    target.textContent = left === 0 ? t("Expired") : (hours > 0 ? hours + " h " : "") + minutes % 60 + " min";
    target.classList.toggle("text-warn", minutes <= 60);
  }
}
export function actionHandler(root, handlers) {
  root.addEventListener("click", async event => {
    const trigger = event.target.closest("[data-action]");
    if (!trigger || !handlers[trigger.dataset.action]) return;
    try { await handlers[trigger.dataset.action](trigger, event); }
    catch (error) { toast(error.message, true); }
  });
}
