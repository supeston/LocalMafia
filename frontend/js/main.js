import {$, node, set, icon, face, toast, sound} from "./common.js";
import {close, invitation, history} from "./panels.js";
import {clearGame, render} from "./table.js";
import {fill, quickPortrait, ranking, showProfile} from "./profile.js";
import {identify, profile, record, stats} from "./records.js";

let socket, state, retry, leaving, network, editing;
let resumeKey;
const sessionKey = "localmafia.seat";

function editPlayer(data) {
  if (socket?.readyState !== WebSocket.OPEN) return toast("Нет связи со столом.");
  editing = data;
  socket.send(JSON.stringify({cmd:"profile", turn:state.turn, ...data}));
}
$("portrait").onclick = quickPortrait;
$("my-profile").onclick = () => {
  if (identify($("name").value, profile.avatar)) showProfile();
};
$("network").onclick = $("share").onclick = () => invitation(network);
$("ranking").onclick = () => ranking(state);
$("profile").onsubmit = e => {
  e.preventDefault();
  if (!network) return toast("Подожди подключения к серверу.");
  const name = $("name").value.trim();
  if (!name) return toast("Введи псевдоним");
  const {wins, played} = stats();
  connect({cmd:"join", name, avatar:profile.avatar, wins, played});
};
function send(cmd, target) {
  if (socket?.readyState !== WebSocket.OPEN) return toast("Нет связи со столом");
  if (cmd === "leave") leaving = true;
  socket.send(JSON.stringify({cmd, target, turn:state.turn}));
}
$("ready").onclick = () => send(state.ready.includes(state.me) ? "unready" : "ready");
$("last-log").onclick = () => history(state);
$("leave").onclick = () => send("leave");

function lobby(s) {
  const players = s.players;
  const finished = s.phase === "end";
  const mine = s.ready.includes(s.me);
  $("gather").hidden = finished;
  $("outcome").hidden = !finished;
  $("winner").textContent = finished ? "Победа · " + s.winner : "";
  set($("menu"), icon("person"), "Профиль");
  $("menu").onclick = () => showProfile(editPlayer);
  $("count").textContent = "Игроки · " + players.length;
  const action = $("ready");
  action.disabled = players.length < 3 && !mine;
  action.classList.toggle("primary", !mine);
  action.setAttribute("aria-pressed", String(mine));
  set(action, icon(mine ? "close" : "check"), mine ? "Отменить готовность" : finished ? "Продолжить" : "Я готов");
  const count = "Готовы " + s.ready.length + " из " + players.length;
  $("waiting").textContent = players.length < 3 ? "Для игры нужно хотя бы трое" :
    count + (players.some(p => !p.online) ? " · Ждём связи" : " · Старт, когда готовы все");
  set($("roster"));
  for (const p of players) {
    const row = node("div", "guest" + (s.me === p.id ? " mine" : ""));
    const name = node("span", "nickname", p.name + (p.id === s.me ? " (ты)" : ""));
    if (finished && p.role) name.append(node("small", "last-role", p.role));
    row.append(face(p.avatar), name);
    if (!p.online) row.append(node("small", "", "Нет связи"));
    else if (s.ready.includes(p.id)) {
      const mark = node("small", "confirmed", "Готов");
      mark.prepend(icon("check"));
      row.append(mark);
    } else row.append(node("small", "", "Думает"));
    $("roster").append(row);
  }
  if ($("popup").dataset.page === "ranking") ranking(s);
}

function display(s) {
  const page = !s ? "home" : ["lobby", "end"].includes(s.phase) ? "lobby" : "game";
  if (document.body.dataset.page !== page) {
    close();
    clearGame();
    if (s?.phase === "end") sound("end");
    if (page !== "game") delete document.body.dataset.phase;
    editing = null;
    document.body.dataset.page = page;
  }
  state = s;
  ["home","lobby","game"].forEach(id => $(id).hidden = id !== page);
  $("menu").hidden = !s;
  if (!s) return;
  const own = s.players.find(p => p.id === s.me);
  record(s.result);
  if (identify(own.name, s.portrait)) fill();
  if (page === "lobby") {
    lobby(s);
    if (editing && editing.avatar === s.portrait &&
        editing.name.normalize("NFKC").replace(/ +/g, " ") === own.name) {
      editing = null;
      showProfile(editPlayer);
    }
  } else {
    $("menu").textContent = "Игроки";
    render(s, send);
  }
}

function remember(key) {
  resumeKey = key;
  try {
    if (key) localStorage.setItem(sessionKey, JSON.stringify({instance:network.instance, key}));
    else localStorage.removeItem(sessionKey);
  } catch {
    toast("Браузер не сохраняет место. Не закрывай вкладку.");
  }
}

function reset(reason, forget = true) {
  clearTimeout(retry);
  const old = socket;
  socket = null;
  if (old) old.close();
  if (forget) remember(null);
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
      editing = null;
      leaving = false;
      return toast(data.error);
    }
    if (data.session) remember(data.session);
    if (data.state) {
      $("offline").hidden = true;
      display(data.state);
    }
  };
  ws.onclose = e => {
    clearTimeout(timeout);
    if (socket !== ws) return;
    if (leaving && e.code === 1000) return reset();
    if (e.code === 4001) return reset("Игра уже открыта", false);
    if (!resumeKey) return reset("Сервер недоступен. Проверь сеть.");
    $("offline").hidden = false;
    retry = setTimeout(() => connect({cmd:"resume", key:resumeKey}), 1500);
  };
}

async function useStableAddress(info) {
  if (location.origin !== info.address || !info.stable) return false;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 16000);
  const delay = setTimeout(() => {
    $("finding").hidden = false;
    $("skip-search").onclick = () => controller.abort();
  }, 600);
  try {
    const response = await fetch(info.stable + "/network", {
      signal:controller.signal, credentials:"omit", cache:"no-store"
    });
    const other = await response.json();
    if (other.instance === info.instance) {
      $("finding").hidden = false;
      $("search-text").textContent = "Открываем профиль…";
      $("skip-search").onclick = () => {
        window.stop();
        location.replace("/?direct");
      };
      location.replace(info.stable);
      return true;
    }
  } catch {
    // Если сеть не пропускает mDNS, продолжаем играть по IP.
  } finally {
    clearTimeout(delay);
    clearTimeout(timeout);
  }
  $("finding").hidden = true;
  toast("Вход по IP. Для переноса открой «Мой профиль».");
  return false;
}

async function init() {
  display(null);
  fill();
  $("submit").disabled = true;
  let session;
  try {
    session = JSON.parse(localStorage.getItem(sessionKey));
  } catch {
    toast("Не удалось прочитать данные сеанса.");
  }
  try {
    const info = await (await fetch("/network", {cache:"no-store"})).json();
    if (session?.instance !== info.instance && location.search !== "?direct" &&
        await useStableAddress(info)) return;
    network = info;
  } catch {
    toast("Сервер недоступен. Повторяем подключение…");
    setTimeout(init, 2500);
    return;
  }
  if (session?.instance === network.instance && session.key) {
    resumeKey = session.key;
    connect({cmd:"resume", key:session.key});
  } else $("submit").disabled = false;
}
init();
