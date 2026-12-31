import {roles, toast} from "./common.js";

const key = "localmafia.profile.v1";
const validId = id => /^[0-9a-f]{32}$/.test(id);
const isAvatar = n => Number.isInteger(n) && n >= 0 && n < 12;
const isName = name => typeof name === "string" && Array.from(name).length <= 20 &&
  /^[\p{L}\p{N}_ .’'\-]*$/u.test(name) && (!name || /[\p{L}\p{N}]/u.test(name));

function validate(data) {
  if (data?.version !== 1 || !isName(data.name) || !isAvatar(data.avatar) ||
      !data.games || typeof data.games !== "object" || Array.isArray(data.games))
    throw new Error("Неверный файл профиля.");
  const games = {};
  for (const [id, row] of Object.entries(data.games)) {
    if (!validId(id) || !Array.isArray(row) || row.length !== 3 || !roles.includes(row[0]) ||
        typeof row[1] !== "boolean" || typeof row[2] !== "boolean")
      throw new Error("Повреждена история партий.");
    games[id] = row;
  }
  return {version:1, name:data.name, avatar:data.avatar, games};
}

function load() {
  const blank = {version:1, name:"", avatar:0, games:{}};
  try {
    const raw = localStorage.getItem(key);
    if (raw) return validate(JSON.parse(raw));
    const oldName = localStorage.getItem("nickname");
    const oldAvatar = Number(localStorage.getItem("avatar"));
    if (isName(oldName)) blank.name = oldName;
    if (isAvatar(oldAvatar)) blank.avatar = oldAvatar;
  } catch {
    toast("Не получилось прочитать профиль. Проверь доступ к данным браузера.");
  }
  return blank;
}

export let profile = load();
function save(next) {
  try {
    localStorage.setItem(key, JSON.stringify(next));
    profile = next;
    return true;
  } catch {
    toast("Не удалось сохранить профиль. Проверь свободное место и настройки браузера.");
    return false;
  }
}

export function identify(name, avatar) {
  name = name.normalize("NFKC").trim().replace(/ +/g, " ");
  if (!isName(name) || !isAvatar(avatar)) {
    toast("Для имени используй буквы, цифры, пробел, точку или дефис.");
    return false;
  }
  if (name === profile.name && avatar === profile.avatar) return true;
  return save({...profile, name, avatar});
}

export function record(result) {
  if (!result || !validId(result.id) || profile.games[result.id]) return;
  const {id, role, won, survived} = result;
  if (!roles.includes(role) || typeof won !== "boolean" || typeof survived !== "boolean") return;
  save({...profile, games:{...profile.games, [id]:[role, won, survived]}});
}

export function stats(data = profile) {
  const rows = roles.map(role => ({role, played:0, wins:0}));
  let wins = 0, survived = 0;
  const games = Object.values(data.games);
  for (const [role, won, alive] of games) {
    const row = rows[roles.indexOf(role)];
    row.played++;
    row.wins += Number(won);
    wins += Number(won);
    survived += Number(alive);
  }
  return {rows, played:games.length, wins, survived};
}

export function download() {
  const file = new Blob([JSON.stringify(profile)], {type:"application/json"});
  const a = document.createElement("a");
  a.download = "LocalMafia-profile.json";
  a.href = URL.createObjectURL(file);
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}

export async function readFile(file) {
  if (!file || file.size > 4 * 1024 * 1024) throw new Error("Файл не выбран или слишком велик.");
  return validate(JSON.parse(await file.text()));
}

export function merge(data) {
  return save({...data, games:{...data.games, ...profile.games}});
}
