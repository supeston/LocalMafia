import {$, button, node, set, icon, face, card, toast} from "./common.js";
import {close, panel} from "./panels.js";
import {profile, stats, identify, readFile, merge, download} from "./records.js";

export function fill() {
  $("name").value = profile.name;
  set($("portrait"), face(profile.avatar), icon("edit"));
}

function selectPortrait(avatar, choose) {
  const grid = node("div", "portraits");
  for (let i = 0; i < 12; i++) {
    const b = button("", () => {
      for (const other of grid.children) other.classList.remove("chosen");
      b.classList.add("chosen");
      choose(i);
    }, avatar === i ? "chosen" : "");
    b.setAttribute("aria-label", "Портрет " + (i + 1));
    b.append(face(i));
    grid.append(b);
  }
  return grid;
}

export function quickPortrait() {
  panel("Твой портрет").append(selectPortrait(profile.avatar, avatar => {
    if (identify($("name").value, avatar)) {
      fill();
      close();
    }
  }));
}

function edit(send) {
  const box = panel("Изменить профиль", "editor");
  let avatar = profile.avatar;
  const name = node("input", "edit-name");
  name.setAttribute("aria-label", "Твой псевдоним");
  name.maxLength = 20;
  name.value = profile.name;
  name.placeholder = "Твой псевдоним";
  const save = () => {
    if (send) {
      if (!name.value.trim()) return toast("Введи псевдоним");
      send({name:name.value.trim(), avatar});
    } else if (identify(name.value, avatar)) {
      fill();
      showProfile();
    }
  };
  name.onkeydown = e => { if (e.key === "Enter") save(); };
  box.append(name, selectPortrait(avatar, i => avatar = i),
    node("small", "note", "Если портрет занят, за столом временно появится другой."),
    button("Сохранить", save, "action primary", "check"));
}

function transfer() {
  const box = panel("Перенос профиля");
  const input = node("input");
  input.type = "file";
  input.accept = ".json,application/json";
  input.hidden = true;
  box.append(node("p", "", "В одном браузере открывай игру по адресу localmafia.local с тем же портом. Так профиль останется с тобой при смене Wi-Fi."),
    node("p", "", "Если доступен только IP или ты меняешь браузер, сохрани файл и открой его на новом адресе. В файле только ник, портрет и результаты."),
    button("Скачать профиль", download, "action primary"),
    button("Загрузить из файла", () => input.click()), input);
  input.onchange = async () => {
    if (!input.files.length) return;
    try {
      const data = await readFile(input.files[0]);
      if (!input.isConnected || $("popup").hidden) return;
      const preview = panel("Загрузить профиль?");
      const line = node("div", "player-head");
      line.append(face(data.avatar), node("strong", "", data.name || "Без имени"));
      preview.append(line,
        node("p", "", "Партий в файле — " + stats(data).played + ". Имя и портрет будут заменены. Результаты объединятся без повторов."),
        button("Загрузить", () => {
          if (!merge(data)) return;
          fill();
          showProfile();
        }, "action primary"), button("Отмена", transfer));
    } catch {
      input.value = "";
      toast("Выбери корректный файл профиля LocalMafia.");
    }
  };
}

export function showProfile(send) {
  const box = panel("Мой профиль", "profile");
  const head = node("div", "player-head");
  const text = node("div");
  text.append(node("strong", "", profile.name || "Без имени"),
    button("Изменить", () => edit(send), "link", "edit"));
  head.append(face(profile.avatar), text);
  const {rows, played, wins, survived} = stats();
  const totals = node("div", "totals");
  for (const [amount, title] of [[played, "Партий"], [wins, "Побед"], [played - wins, "Поражений"]]) {
    const item = node("div");
    item.append(node("b", "", amount), node("small", "", title));
    totals.append(item);
  }
  const pct = played ? Math.round(100 * wins / played) : 0;
  const rate = node("div", "between rate");
  rate.append(node("span", "", "Доля побед"), node("b", "", played ? pct + "%" : "—"));
  const bar = node("div", "bar");
  const inner = node("i");
  inner.style.width = pct + "%";
  bar.append(inner);
  const title = node("div", "role-row labels");
  title.append(node("span", "", "Роль"), node("span", "", "Игр"),
    node("span", "", "Побед"), node("span", "", "Пораж."));
  box.append(head, totals, rate, bar, title);
  for (const row of rows) {
    const line = node("div", "role-row");
    const label = node("div");
    label.append(card(row.role), node("span", "", row.role));
    line.append(label, node("b", "", row.played), node("b", "", row.wins),
      node("b", "", row.played-row.wins));
    box.append(line);
  }
  box.append(node("small", "note", played ? "Остался в живых к финалу — " + survived + " из " + played :
    "Здесь появятся результаты завершённых партий."));
  if (!send) head.append(button("Перенос", transfer, "link transfer", "door"));
}

export function ranking(s) {
  const box = panel("Топ по победам", "ranking");
  const list = [...s.players].sort((a,b) => b.wins-a.wins || a.played-b.played || a.id-b.id);
  let place = 1;
  list.forEach((p,i) => {
    if (i && p.wins !== list[i-1].wins) place = i + 1;
    const row = node("div", "ballot rank" + (p.id === s.me ? " mine" : ""));
    const info = node("div");
    info.append(node("strong", "", p.name + (p.id === s.me ? " (ты)" : "")),
      node("small", "", "Партий — " + p.played));
    row.append(place === 1 && p.wins ? icon("crown") : node("span", "", place),
      face(p.avatar), info, node("b", "", p.wins));
    box.append(row);
  });
  box.append(node("small", "note", "Справа — победы за всё время по данным профилей за столом. При равенстве побед место общее."));
}
