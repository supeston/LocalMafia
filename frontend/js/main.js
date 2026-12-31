import {$, node, set, button, icon, face, toast} from "./common.js";
import {close, panel, invitation} from "./panels.js";
import {render, clearGame} from "./table.js";

let socket, state, retry, joining, leaving;
let avatar = Number(localStorage.getItem("avatar") || 0);
const saved = () => JSON.parse(localStorage.getItem("mafiaSession") || "null");
const roomCode = new URL(location.href).searchParams.get("room");
$("name").value = localStorage.getItem("nickname") || "";

function select(i) {
  avatar = i;
  const edit = icon("edit");
  set($("portrait"), face(i), edit);
  localStorage.setItem("avatar", i);
  close();
}
$("portrait").onclick = () => {
  const box = panel("Твой портрет");
  const grid = node("div", "portraits");
  for (let i = 0; i < 12; i++) {
    const b = button("", () => select(i), avatar === i ? "chosen" : "");
    b.setAttribute("aria-label", "Портрет " + (i+1));
    b.append(face(i));
    grid.append(b);
  }
  box.append(grid, node("p", "", "Если портрет уже занят, получишь другой."));
};
select(avatar);
function mode(join) {
  joining = join;
  $("code").hidden = !join;
  $("code").required = join;
  set($("submit"), icon(join ? "door" : "plus"), join ? "Войти в комнату" : "Создать комнату");
  set($("join"), ...(join ? ["Назад"] : [icon("door"), "Войти по коду"]));
}
$("join").onclick = () => {
  mode(!joining);
  if (joining) $("code").focus();
};
$("code").oninput = () => {
  $("code").value = $("code").value.replace(/[^0-9]/g, "");
};
$("network").onclick = () => invitation();
$("profile").onsubmit = e => {
  e.preventDefault();
  const name = $("name").value.trim();
  if (!name) return toast("Введи псевдоним");
  connect({cmd:joining ? "join" : "create", name, avatar, code:$("code").value});
};
function send(cmd, target) {
  if (!socket || socket.readyState !== WebSocket.OPEN) return toast("Нет связи с комнатой");
  if (cmd === "leave") leaving = true;
  socket.send(JSON.stringify({cmd, target, turn:state.turn}));
}
$("start").onclick = () => send("start");
$("leave").onclick = () => send("leave");

function lobby(s) {
  const players = s.players;
  const own = s.host === s.me;
  const ok = players.length >= 3 && players.every(p => p.online);
  $("invite").textContent = s.code;
  $("room").onclick = $("invite").onclick = $("share").onclick = () => invitation(s.code);
  $("count").textContent = "Игроки · " + players.length;
  $("start").hidden = !own;
  $("start").disabled = !ok;
  $("waiting").textContent = !players.every(p => p.online) ? "Ждём подключения · до 35 сек." :
    players.length < 3 ? "Для игры нужно хотя бы трое" : own ? "Все на месте? Раздавай карты." : "Ведущий скоро начнёт игру";
  set($("roster"));
  for (const p of players) {
    const row = node("div", "guest");
    row.append(face(p.avatar), node("span", "nickname", p.name + (p.id === s.me ? " (ты)" : "")));
    if (!p.online) row.append(node("small", "", "Нет связи"));
    else if (s.host === p.id) row.append(icon("crown"), node("small", "", "Ведущий"));
    else row.append(node("i", "online"));
    $("roster").append(row);
  }
}

function display(s) {
  const page = !s ? "home" : s.phase === "lobby" ? "lobby" : "game";
  if (document.body.dataset.page !== page) {
    close();
    clearGame();
    document.body.dataset.page = page;
  }
  state = s;
  ["home","lobby","game"].forEach(id => $(id).hidden = id !== page);
  $("room").hidden = !s;
  if (s) {
    $("room").textContent = "№ " + s.code;
    const own = s.players.find(p => p.id === s.me);
    localStorage.setItem("nickname", own.name);
    $("name").value = own.name;
    if (page === "lobby") lobby(s);
    else render(s, send);
  }
}

function reset(reason, forget = true) {
  clearTimeout(retry);
  const old = socket;
  socket = null;
  if (old) old.close();
  if (forget) localStorage.removeItem("mafiaSession");
  $("offline").hidden = true;
  $("submit").disabled = false;
  display(null);
  if (reason) toast(reason);
}

function connect(hello) {
  clearTimeout(retry);
  leaving = false;
  $("submit").disabled = true;
  $("offline").hidden = hello.cmd !== "resume";
  const protocol = location.protocol === "https:" ? "wss:" : "ws:";
  const ws = socket = new WebSocket(protocol + "//" + location.host + "/ws");
  const timeout = setTimeout(() => {
    if (ws.readyState === WebSocket.CONNECTING) ws.close();
  }, 7000);
  ws.onopen = () => {
    clearTimeout(timeout);
    ws.send(JSON.stringify(hello));
  };
  ws.onmessage = e => {
    if (socket !== ws) return;
    const data = JSON.parse(e.data);
    if (data.replaced) return reset("Игра открыта на другой вкладке", false);
    if (data.fatal) return reset(data.fatal);
    if (data.error) {
      leaving = false;
      return toast(data.error);
    }
    if (data.session) {
      localStorage.setItem("mafiaSession", JSON.stringify({cmd:"resume", code:data.code, key:data.session}));
      window.history.replaceState(null, "", "/");
    }
    if (data.state) {
      $("offline").hidden = true;
      display(data.state);
    }
  };
  ws.onclose = e => {
    clearTimeout(timeout);
    if (socket !== ws) return;
    if (leaving && e.code === 1000) {
      mode(false);
      return reset();
    }
    if (e.code === 4001) return reset("Игра уже открыта", false);
    const resume = saved();
    if (!resume) return reset("Сервер недоступен. Проверь сеть.");
    $("offline").hidden = false;
    retry = setTimeout(() => connect(resume), 1500);
  };
}
display(null);
if (roomCode && /^\d{5}$/.test(roomCode)) {
  mode(true);
  $("code").value = roomCode;
}
const session = saved();
if (session && (!roomCode || roomCode === session.code)) connect(session);
