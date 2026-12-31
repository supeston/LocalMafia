export const $ = id => document.getElementById(id);
export const node = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
};
export function set(element, ...items) {
  element.textContent = "";
  element.append(...items);
}

const paths = {
  person: "M6 1h4v1h1v5h-1v1H6V7H5V2h1zM4 9h8v1h2v2h1v3H1v-3h1v-2h2z",
  book: "M1 2h5v1h4V2h5v12h-5v1H6v-1H1zm2 2v8h3v1h1V5H6V4zm10 0h-3v1H9v8h1v-1h3z",
  plus: "M7 2h2v5h5v2H9v5H7V9H2V7h5z",
  door: "M8 1h7v14H8v-2h5V3H8zM0 7h6V4h1v1h1v1h1v1h1v2H9v1H8v1H7v1H6V9H0z",
  volume: "M1 6h3V5h1V4h1V3h2v10H6v-1H5v-1H4v-1H1zm9-1h1v1h1v4h-1v1h-1zm2-3h1v1h1v2h1v6h-1v2h-1v1h-1v-2h1V4h-1z",
  mute: "M1 6h3V5h1V4h1V3h2v10H6v-1H5v-1H4v-1H1zm9-1h2v2h2V5h2v2h-2v2h2v2h-2V9h-2v2h-2V9h2V7h-2z",
  close: "M2 2h2v2h2v2h4V4h2V2h2v2h-2v2h-2v4h2v2h2v2h-2v-2h-2v-2H6v2H4v2H2v-2h2v-2h2V6H4V4H2z",
  qr: "M1 1h6v6H1zm2 2v2h2V3zm6-2h6v6H9zm2 2v2h2V3zM1 9h6v6H1zm2 2v2h2v-2zm6-2h2v2H9zm4 0h2v4h-2zm-2 2h2v4H9v-2h2zm2 2h2v2h-2z",
  edit: "M11 1h2v1h1v1h1v2h-2V4h-1V3h-1zM3 9h1V8h1V7h1V6h1V5h1V4h2v1h1v1h1v2h-1v1h-1v1H9v1H8v1H7v1H6v1H2V9z",
  play: "M4 2h2v1h2v1h2v1h2v1h2v4h-2v1h-2v1H8v1H6v1H4z",
  crown: "M1 4h2v1h1v1h2V5h1V3h2v2h1v1h2V5h1V4h2v4h-1v3H2V8H1zm1 8h12v2H2z",
  log: "M3 1h10v2h2v12H3v-2H1V3h2zm2 3v1h6V4zm0 3v1h8V7zm0 3v1h8v-1z",
  eye: "M1 7h1V5h2V4h8v1h2v2h1v2h-1v2h-2v1H4v-1H2V9H1zm4-1v4h6V6zm2 1h2v2H7z",
  moon: "M5 1h5v1H8v2H7v4h1v2h2v1h4v-1h1v2h-2v2h-3v1H6v-1H4v-1H3v-2H2V5h1V3h2z",
  sun: "M7 0h2v3H7zM3 2h2v2H3zm8 0h2v2h-2zM6 4h4v1h1v1h1v4h-1v1h-1v1H6v-1H5v-1H4V6h1V5h1zM0 7h3v2H0zm13 0h3v2h-3zM3 12h2v2H3zm8 0h2v2h-2zm-4 1h2v3H7z",
  skull: "M4 1h8v1h2v2h1v6h-2v2h-1v3h-2v-2H9v2H7v-2H6v2H4v-3H3v-2H1V4h1V2h2zm0 5v3h3V6zm5 0v3h3V6z",
  family: "M4 3h3v1h2V3h3v1h1v4H3V4h1zm-2 7h12V9h2v2h-2v1H2v-1H0V9h2z",
  check: "M1 7h2v2h2v2h1V9h2V7h2V5h2V3h3v3h-2v2h-2v2H9v2H7v2H4v-2H2v-2H1z",
  mic: "M6 1h4v1h1v6h-1v1H6V8H5V2h1zM2 6h2v3h1v1h6V9h1V6h2v4h-1v1h-2v1H9v2h2v1H5v-1h2v-2H5v-1H3v-1H2z"
};
export function icon(key) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 16 16");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("fill-rule", "evenodd");
  path.setAttribute("d", paths[key]);
  svg.append(path);
  return svg;
}
document.querySelectorAll("[data-icon]").forEach(n => n.replaceWith(icon(n.dataset.icon)));

export function button(label, fn, cls = "action", symbol) {
  const b = node("button", cls, label);
  if (symbol) b.prepend(icon(symbol));
  b.onclick = fn;
  return b;
}
export function face(i) {
  const n = node("span", "face");
  n.style.backgroundPosition = (i % 4 * 100 / 3) + "% " + (Math.floor(i / 4) * 50) + "%";
  return n;
}
export const roles = ["Мирный", "Мафия", "Комиссар", "Доктор", "Обольстительница"];
export function card(role) {
  const i = roles.indexOf(role);
  const n = node("span", "card");
  n.style.backgroundPosition = (i % 3 * 50) + "% " + (i > 2 ? 100 : 0) + "%";
  return n;
}
let timeout;
export function toast(str) {
  clearTimeout(timeout);
  $("toast").hidden = false;
  $("toast").textContent = str;
  timeout = setTimeout(() => $("toast").hidden = true, 3000);
}
let context;
let muted = false;
try {
  muted = localStorage.getItem("mute") === "1";
} catch {
  toast("Браузер ограничил доступ к хранилищу.");
}
const refresh = () => {
  set($("sound"), icon(muted ? "mute" : "volume"));
  $("sound").setAttribute("aria-pressed", String(!muted));
};
export function sound(type) {
  if (type === "tap" && ["intro", "night"].includes(document.body.dataset.phase)) return;
  if (!context || muted || context.state !== "running") return;
  const pitch = {day: 540, night: 190, execute: 90, shot: 130, save: 820, end: 660};
  const osc = context.createOscillator(), gain = context.createGain();
  osc.type = type === "shot" ? "sawtooth" : "triangle";
  const t = context.currentTime, duration = type === "tap" ? .065 : .38;
  osc.frequency.setValueAtTime(pitch[type] || 380, t);
  osc.frequency.exponentialRampToValueAtTime(type === "save" ? 1120 : 50, t + duration);
  gain.gain.setValueAtTime(.1, t);
  gain.gain.exponentialRampToValueAtTime(.0001, t + duration);
  osc.connect(gain);
  gain.connect(context.destination);
  osc.start(t);
  osc.stop(t + duration);
}
function unlock() {
  const Audio = window.AudioContext || window.webkitAudioContext;
  if (!Audio) return;
  if (!context) context = new Audio();
  if (context.state !== "running") context.resume().catch(() => {});
}
document.addEventListener("touchend", unlock, {passive:true});
document.addEventListener("click", e => {
  unlock();
  if (e.target.closest("button") && !e.target.closest("#seats")) sound("tap");
}, true);
$("sound").onclick = () => {
  muted = !muted;
  try {
    localStorage.setItem("mute", muted ? "1" : "0");
  } catch {
    toast("Настройка звука действует до закрытия вкладки.");
  }
  refresh();
  if (!muted) sound("tap");
};
refresh();
