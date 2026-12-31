import {$, node, button, set, face, card, roles, icon} from "./common.js";

export const descriptions = [
  "Ищи мафию за разговором. Ночью отметь подозреваемого. Это видишь только ты.",
  "Запомни своих. Ночью все живые мафиози должны выбрать одну жертву. Разные цели или пропуск означают промах.",
  "Стреляй или пропускай ход. При попадании в мафию гибнет цель. При ошибке гибнешь ты, цель от выстрела не страдает. Проверки ролей нет.",
  "Спасай одного игрока от всех ударов, включая выстрел и ошибку Комиссара. Можно лечить одного и того же подряд, себя — лишь раз за партию.",
  "Ты за город. Твой голос весит два. Ночью отметь подозреваемого для себя, на исход ночи это не влияет."
];
export function close() {
  $("popup").hidden = true;
  $("popup").dataset.page = "";
}
export function panel(title, page = "") {
  $("caption").textContent = title;
  $("popup").dataset.page = page;
  $("popup").hidden = false;
  set($("content"));
  $("content").scrollTop = 0;
  return $("content");
}
$("close").onclick = close;
$("popup").onclick = e => { if (e.target === $("popup")) close(); };
document.addEventListener("keydown", e => { if (e.key === "Escape") close(); });

const text = str => node("p", "", str);
const heading = str => node("h3", "", str);
$("rules").onclick = () => {
  const content = panel("Как играть");
  content.append(heading("За одним столом"), text(
    "От трёх игроков. Подключитесь к одной сети Wi-Fi. Откройте игру и введите имена. Кто первым сел за стол, тот и ведёт игру. Ведущий тоже получает роль."
  ), heading("Роли"));
  roles.forEach((role, i) => {
    const row = node("div", "rule");
    const desc = text(descriptions[i]);
    desc.prepend(node("strong", "", role));
    row.append(card(role), desc);
    content.append(row);
  });
  content.append(
    heading("Состав"),
    text("3–6 игроков — одна Мафия, 7–9 — две, от 10 — три. Втроём также играют Мирный и случайно Доктор или Комиссар. От четырёх есть все три особые роли города. Остальные — Мирные."),
    heading("Ночь"),
    text("Зажми карту, чтобы увидеть роль. В первую ночь 15 секунд на знакомство, ходов нет. Дальше ночью у всех 30 секунд. Касайся портрета, чтобы выбрать или сменить цель. Без выбора ход пропадает. Рассвет наступает с небольшой задержкой."),
    text("Ходы одновременные. Утром город узнаёт, кто погиб, чем закончился выстрел и было ли спасение. Имя спасённого остаётся тайной."),
    heading("День и голосование"),
    text("Обсуждайте без таймера. Когда готовы больше половины живых или ведущий откроет голосование, выбери живого игрока. Можно голосовать за себя. Воздержаться нельзя."),
    text("Когда все проголосовали и есть единственный лидер, идут последние 10 секунд. Менять выбор можно, отсчёт один. При равенстве голосование продолжается. Если время уже вышло, единственного лидера казнят сразу."),
    heading("Последнее слово"),
    text("Роль выбывшего видна сразу. Каждому дают до 30 секунд по очереди. Выбывшие видят все роли и больше не голосуют. Не подсказывай живым."),
    heading("Победа"),
    text("Город побеждает, когда мафии не осталось. Мафия побеждает при строгом большинстве или один на один с обычным Мирным. При равенстве, в том числе против Обольстительницы, игра продолжается.")
  );
};

export function invitation(network) {
  if (!network) return;
  const box = panel("Подключение");
  const img = node("img", "qr");
  img.alt = "Ссылка для камеры телефона";
  img.src = "/invite";
  box.append(text("Подключись к той же сети Wi-Fi и наведи камеру телефона на изображение."), img);
  if (network.stable) box.append(node("strong", "address", network.stable));
  box.append(node("small", "address", network.address));
}
export function breakdown(s, container, data) {
  const find = id => s.players.find(p => p.id === +id);
  const totals = Object.entries(data.totals).sort((a,b) => b[1] - a[1]);
  for (const [id, total] of totals) {
    const target = find(id);
    const row = node("div", "ballot");
    if (target) row.append(face(target.avatar));
    const info = node("div");
    info.append(node("strong", "", target ? target.name : data.names[id]));
    const voters = Object.keys(data.votes).filter(k => data.votes[k] === +id);
    info.append(node("small", "", voters.map(k => find(k)?.name || data.names[k]).join(", ")));
    row.append(info, node("b", "", total));
    container.append(row);
  }
}
export function details(s) {
  const box = panel(s.phase === "vote" ? "Кто за кого" : "За столом", "details");
  if (s.phase === "vote") {
    box.append(text("Под каждым кандидатом указаны те, кто за него голосует. Справа — сумма с учётом двойного голоса."));
    breakdown(s, box, s);
    const waiting = s.players.filter(p => p.alive && !s.votes[p.id]);
    if (waiting.length) box.append(text("Ещё выбирают — " + waiting.map(p => p.name).join(", ")));
  } else {
    s.players.forEach(p => {
      const row = node("div", "ballot");
      const info = node("div");
      const show = p.id !== s.me || s.phase === "end";
      info.append(node("strong", "", p.name),
        node("small", "", [p.alive ? "" : "Выбыл", show ? p.role : "Ты", p.online ? "" : "Нет связи"].filter(Boolean).join(" · ")));
      row.append(face(p.avatar), info);
      if (p.id === s.host) row.append(icon("crown"));
      box.append(row);
    });
  }
}
export function history(s) {
  const box = panel("Журнал");
  let previous;
  for (const event of s.history) {
    const label = event.time + " " + event.round;
    if (label !== previous) box.append(heading(label));
    previous = label;
    box.append(node("p", event.kind, event.text));
    if (event.votes) breakdown(s, box, event);
  }
  box.scrollTop = box.scrollHeight;
}
export function showReport(s) {
  const box = panel(s.news.some(n => n.kind === "execute") ? "Приговор" : "Рассвет", "report");
  for (const event of s.news) {
    const row = node("div", "event " + event.kind);
    const art = {shot:"plus", save:"plus", death:"skull", execute:"skull"};
    row.append(icon(art[event.kind] || "sun"), text(event.text));
    box.append(row);
  }
  box.append(button("За стол", close, "action primary"));
}
export function confirmRestart(send) {
  const box = panel("Прервать партию?");
  box.append(text("Кто-то потерял связь. Можно дождаться возвращения игрока или вернуться к сбору игроков. Прерванная партия не войдёт в статистику."),
    button("Завершить без зачёта", () => { close(); send("restart"); }, "action primary"));
}
