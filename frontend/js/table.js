import {$, node, button, set, face, card, icon, sound, roles} from "./common.js";
import {close, details, history, descriptions, showReport, confirmRestart} from "./panels.js";

let current, send, deadline, seatMap = new Map();
const seconds = () => Math.max(0, Math.ceil((deadline - performance.now()) / 1000));
const me = () => current.players.find(p => p.id === current.me);
const get = id => current.players.find(p => p.id === +id);
const host = () => current.host === current.me;
const live = () => current.players.filter(p => p.alive);
const night = () => current.phase === "night";
const voting = () => current.phase === "vote";

function layout(players) {
  const n = players.length;
  const grid = n > 10;
  const board = $("board");
  board.classList.toggle("grid", grid);
  board.classList.toggle("compact", n >= 8);
  const start = players.indexOf(me());
  const sorted = [...players.slice(start), ...players.slice(0, start)];
  if (grid) sorted.push(sorted.shift());
  set($("seats"));
  board.querySelector(".pinned")?.remove();
  seatMap.clear();
  sorted.forEach((p, i) => {
    const seat = node("button", "seat");
    const portrait = face(p.avatar);
    const name = node("span", "name", p.name);
    const pointer = node("span", "flags");
    const info = node("span", "markers");
    const tag = node("span", "tagline");
    portrait.append(pointer, info);
    seat.append(portrait, name, tag);
    if (grid && p === me()) seat.classList.add("pinned");
    if (!grid) {
      const a = i * 2 * Math.PI / n;
      const x = Math.sin(a), y = Math.cos(a);
      seat.style.left = 50 + 50 * x + "%";
      seat.style.top = 50 + 50 * y + "%";
    }
    seat.onclick = () => choose(p.id);
    seatMap.set(p.id, {seat, pointer, info, tag});
    (grid && p === me() ? board : $("seats")).append(seat);
  });
}
function choose(id) {
  if (voting() && me().alive && get(id).alive) send("vote", id);
  else if (night() && current.targets?.includes(id) && seconds()) send("choose", id);
  else details(current);
}
function seats(s) {
  const votes = s.votes || s.team || {};
  const selected = voting() ? votes[s.me] : s.choice;
  s.players.forEach(p => {
    const {seat, pointer, info, tag} = seatMap.get(p.id);
    const self = p.id === s.me;
    const ally = !self && p.alive && me().alive && me().role === "Мафия" && p.role === "Мафия";
    const speaking = p.id === s.speaker;
    const leader = s.leaders?.includes(p.id);
    const picked = selected === p.id;
    const flags = {self, ally, speaking, leader, picked, dead:!p.alive, lost:!p.online};
    for (const [key, value] of Object.entries(flags)) seat.classList.toggle(key, !!value);
    const label = [p.name, self ? "Ты" : "", !p.online ? "Нет связи" : ""];
    set(pointer);
    set(info);
    if (speaking) pointer.append(icon("mic"));
    else if (!p.alive) pointer.append(icon("skull"));
    else if (ally) pointer.append(icon("family"));
    else if (self) pointer.append(node("b", "", "Я"));
    else if (s.ready.includes(p.id)) pointer.append(icon("check"));
    if (s.totals?.[p.id]) {
      info.append(node("b", "total", s.totals[p.id]));
      label.push("Голоса " + s.totals[p.id]);
    } else if (picked) info.append(icon("check"));
    set(tag);
    const known = p.role && (!self || s.phase === "end") && (!me().alive || !p.alive || s.phase === "end");
    const voters = Object.keys(votes).filter(id => votes[id] === p.id);
    if (voters.length) {
      voters.slice(0, 3).forEach(id => tag.append(face(get(id).avatar)));
      if (voters.length > 3) tag.append(node("b", "", "+" + (voters.length-3)));
      label.push("Выбрали " + voters.map(id => get(id).name).join(", "));
    } else if (known) {
      tag.textContent = p.role;
      tag.classList.toggle("long", p.role === "Обольстительница");
      label.push(p.role);
    } else if (ally) tag.textContent = "Свой";
    else if (!p.online) tag.textContent = "Нет связи";
    seat.setAttribute("aria-label", label.filter(Boolean).join(". "));
  });
}

function center(s) {
  const middle = $("center");
  let symbol = ["night","intro"].includes(s.phase) ? "moon" : "sun";
  let label = live().length + " в игре";
  if (voting()) {
    symbol = "eye";
    label = "Кто за кого";
  } else if (s.phase === "words") {
    symbol = "mic";
    label = "Говорит";
  } else if (s.phase === "end") {
    symbol = "crown";
    label = "Победа";
  }
  set(middle, icon(symbol), node("span", "", label));
  middle.onclick = () => details(current);
}
function actions(s) {
  const tray = $("actions");
  const info = $("status");
  set(tray);
  const main = (title, cmd, cls = "action primary", target) =>
    tray.append(button(title, () => send(cmd, target), cls));
  const line = (title, hint = "") => {
    set(info, node("strong", "", title), node("span", "", hint));
  };
  if (s.phase === "end") {
    line("Победа · " + s.winner, "Все карты открыты");
    if (host()) main("Ещё партию", "restart");
    main("Выйти", "leave", "action");
  } else if (s.phase === "words") {
    const p = get(s.speaker);
    line(p.name + " · " + p.role, p.id === s.me ? "Твоё последнее слово" : "Слушаем последнее слово");
    if (s.me === p.id) main("Я закончил", "finish");
  } else if (!me().alive) {
    line("Ты наблюдаешь", "Роли открыты. Не подсказывай живым.");
    if (voting()) tray.append(button("Кто за кого", () => details(current)));
  } else if (s.phase === "intro") {
    const allies = live().filter(p => p.id !== s.me && p.role === "Мафия");
    line(allies.length ? "Свои · " + allies.map(p => p.name).join(", ") : "Ночь знакомства",
         "Зажми карту и запомни роль. Ходов пока нет.");
  } else if (s.phase === "day") {
    const need = Math.floor(live().length / 2) + 1;
    line("Обсудите подозрения", "Готовы " + s.ready.length + " из " + need + " нужных");
    main(s.ready.includes(s.me) ? "Отменить" : "Готов голосовать", "ready");
    if (host()) main("Начать сейчас", "advance", "action");
  } else if (voting()) {
    const count = Object.keys(s.votes).length;
    const tie = s.leaders.length > 1;
    const candidate = s.leaders.length ? get(s.leaders[0]).name : "";
    const lead = tie ? "Ничья · смените голос" : candidate ? "Лидирует " + candidate : "Кого казнить?";
    const hint = s.spent ? "Один лидер — сразу казнь" : s.left !== null ? "Последние секунды" :
      "Проголосовали " + count + " из " + live().length;
    line(lead, hint + " · " + (s.votes[s.me] ? "Твой выбор — " + get(s.votes[s.me]).name : "Коснись портрета"));
    tray.append(button("Кто за кого", () => details(current), "action", "eye"));
  } else if (night()) {
    const picked = s.choice === 0 ? "Пропуск" : get(s.choice)?.name;
    const others = Object.entries(s.team).filter(([id]) => +id !== s.me);
    let hint = "Коснись портрета. Выбор можно менять.";
    let title = "Кого подозреваешь?";
    if (me().role === "Мафия") {
      title = "Выбери жертву";
      if (others.length) hint = others.map(([id, target]) =>
        get(id).name + " → " + (get(target)?.name || "…")).join(" · ");
    } else if (me().role === "Доктор") {
      title = "Кого спасти?";
      hint = s.selfUsed ? "Лечить себя больше нельзя" : "Себя можно лечить один раз за игру";
    } else if (me().role === "Комиссар") {
      title = "В кого стрелять?";
      main("Не стрелять", "choose", "action", 0);
    } else hint = "Отметь игрока. Выбор виден только тебе.";
    line(picked ? "Твой выбор · " + picked : title, hint);
  }
  if (s.players.length > 10 && !tray.childElementCount)
    tray.append(button("Все игроки", () => details(current)));
}

function tick() {
  if (!current || current.left === null) return;
  const n = seconds();
  $("clock").textContent = n ? "0:" + String(n).padStart(2, "0") : night() ? "Утро…" : "0:00";
  $("clock").classList.toggle("urgent", n <= 5);
}
setInterval(tick, 180);

function hide() {
  $("peek").hidden = true;
  set($("peek"));
}
function reveal(e) {
  if (!current || $("game").hidden || !$("popup").hidden) return;
  if (e.type === "keydown" && e.repeat) return;
  if (e.cancelable) e.preventDefault();
  const role = me().role;
  set($("peek"), card(role), node("h2", "", role), node("p", "", descriptions[roles.indexOf(role)]));
  $("peek").hidden = false;
}
const hold = $("hold");
hold.oncontextmenu = e => e.preventDefault();
if (window.PointerEvent) {
  hold.onpointerdown = reveal;
  ["pointerup","pointercancel","pointerleave","lostpointercapture"].forEach(ev => hold.addEventListener(ev, hide));
} else {
  hold.ontouchstart = hold.onmousedown = reveal;
  hold.ontouchend = hold.ontouchcancel = hold.onmouseup = hold.onmouseleave = hide;
}
hold.onkeydown = e => { if (e.key === " " || e.key === "Enter") reveal(e); };
hold.onkeyup = hold.onblur = window.onblur = window.onpagehide = hide;
document.addEventListener("visibilitychange", hide);

export function clearGame() {
  hide();
  current = null;
}
export function render(s, dispatch) {
  const previous = current;
  const changed = s.turn !== previous?.turn;
  current = s;
  send = dispatch;
  if (changed) {
    hide();
    close();
    document.body.dataset.phase = s.phase;
    $("phase").textContent = s.title;
    $("round").textContent = (["night","intro"].includes(s.phase) ? "Ночь " : "День ") + s.round;
    if (s.phase === "night") $("phase").textContent = "Город спит";
    if (s.phase === "end") $("round").textContent = "Финал";
    const kind = s.news[0]?.kind;
    const fresh = s.news.length && s.history.length !== previous?.history.length && kind !== "intro";
    if (fresh) showReport(s);
    const cue = fresh ? s.news.find(n => n.kind === "save")?.kind || kind : s.phase;
    sound(cue);
    $("game").className = "cue-" + cue;
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const color = ["intro","night"].includes(s.phase) ? "#6b79f7" : "#ffbc77";
      $("felt").animate?.([{outline:"3px solid " + color, outlineOffset:"2px"},
        {outline:"0 solid transparent", outlineOffset:"20px"}], {duration:670, easing:"steps(10)"});
    }
  }
  if (changed || s.players.length !== seatMap.size) layout(s.players);
  if (s.left !== null) {
    deadline = performance.now() + s.left * 1000;
    tick();
  } else {
    $("clock").classList.remove("urgent");
    $("clock").textContent = live().length + "/" + s.players.length;
  }
  seats(s);
  center(s);
  actions(s);
  $("history").onclick = () => history(current);
  if ($("popup").dataset.page === "details") {
    const scroll = $("content").scrollTop;
    details(s);
    $("content").scrollTop = scroll;
  }
  $("menu").onclick = () => {
    details(current);
    if (host() && current.phase !== "end" && live().some(p => !p.online)) {
      $("content").append(button("Прервать партию", () => confirmRestart(send)));
    }
  };
}
