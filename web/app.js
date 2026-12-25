const MAX = 50000;
const $ = (id) => document.getElementById(id);

const TEXT = {
  ja: {
    from: "開始日", to: "終了日", preview: "先頭の行の見本", modeLabel: "作るもの",
    loading: "準備しています。初回は十数秒かかることがあります。設定は先に決められます。",
    slow: "準備に時間がかかっています。回線が遅いか、社内のネットワークが cdn.jsdelivr.net への接続を止めている可能性があります。",
    failed: "準備できませんでした。cdn.jsdelivr.net に接続できるネットワークで、ページを開き直してください。",
    empty: "設定を決めて「データを作る」を押すと、ここに見本が出ます。",
    queued: "準備ができしだい作ります。", working: "作っています…", saving: "ファイルを作っています…",
    done: (n, shown) => `${n} 件できました。` + (shown ? `下は先頭の ${shown} 件です。` : ""),
    stale: "設定が変わりました。保存されるのは変更前のデータです。もう一度作ると反映されます。",
    phone: "000 以外の電話番号は、実在の人の番号と重なることがあります。発信や SMS の送信には使わないでください。",
    domain: "自分で管理していないドメインのメールは、実在の人の宛先と重なることがあります。送信には使わないでください。",
    duplicate: "桁数に対して個数が多いので、同じ番号が 2 回以上出ています。",
    range: (min, max) => `${min.toLocaleString()}〜${max.toLocaleString()} の整数を入れてください。`,
    integer: "整数を入れてください。", dates: "開始日と終了日を入れ、開始日を先の日付にしないでください。",
    column: "列の名前を入れてください。「:」は使えません。",
    name: "列の名前", digits: "桁数", unit: "桁", remove: "削除",
  },
  en: {
    title: "Japanese Personal Dummy Data Generator",
    lead: "Make fictitious personal data for tests and demos, and save it as Excel or CSV. The data is made inside this browser and is not sent anywhere.",
    modeLabel: "What to make", modePeople: "People", modeDigits: "Numbers only",
    count: "Number of people", foreign: "Foreign nationals (%)", foreignHint: "Nationalities follow Japan's statistics on foreign residents.",
    phones: "Phone number range", phonesHint: "Each x becomes a digit from 0 to 9. Leave blank for numbers starting with 000, which do not exist in Japan.",
    columns: "Add number columns", branch: "＋ Branch no.", account: "＋ Account no.", card: "＋ Card no.", otherColumn: "＋ Other", more: "More settings",
    birth: "Dates of birth", from: "From", to: "To", domain: "Email domain",
    seed: "Data set number", seedHint: "The same number and settings always give the same data. Change it to get different data.",
    uniform: "Use rare surnames as often as common ones", make: "Make data",
    length: "Digits", amount: "How many", makeDigits: "Make numbers",
    digitsHint: "With 12 or 13–19 digits, only numbers that are invalid as Individual Numbers or card numbers are made, so card number checks will reject them.",
    result: "Result", xlsx: "Save as Excel", csv: "Save as CSV", again: "Get different data",
    excelHint: "To open it in Excel, choose “Save as Excel”. Opening a CSV directly in Excel drops leading zeros.",
    preview: "Sample of the first rows", rule: "Do not use the data for calls, SMS, email, post or payments.", guide: "User guide",
    loading: "Getting ready. The first visit can take ten seconds or more. You can choose your settings now.",
    slow: "This is taking a while. The connection may be slow, or your network may be blocking cdn.jsdelivr.net.",
    failed: "Could not get ready. Reload the page on a network that can reach cdn.jsdelivr.net.",
    empty: "Choose your settings and press “Make data” to see a sample here.",
    queued: "Your data will be made as soon as the page is ready.", working: "Making data…", saving: "Making the file…",
    done: (n, shown) => `Made ${n} rows.` + (shown ? ` The first ${shown} are shown below.` : ""),
    stale: "The settings have changed. Saving gives you the earlier data; make it again to apply them.",
    phone: "Phone numbers that do not start with 000 may belong to real people. Do not call them or send SMS.",
    domain: "Addresses at a domain you do not manage may belong to real people. Do not send email to them.",
    duplicate: "Some numbers appear more than once, because there are more rows than possible numbers.",
    range: (min, max) => `Enter a whole number from ${min.toLocaleString()} to ${max.toLocaleString()}.`,
    integer: "Enter a whole number.", dates: "Enter both dates, with the first no later than the second.",
    column: "Enter a column name without “:”.",
    name: "Column name", digits: "Digits", unit: "digits", remove: "Remove",
  },
};
// 列の見出し。ファイルの見出しは英語の名前（id など）のまま
const FIELDS = {
  ja: { id: "ID", last_name_kanji: "姓", first_name_kanji: "名", last_name_kana: "姓カナ", first_name_kana: "名カナ", birth_date: "生年月日",
        sex: "性別", nationality: "国籍", postal_code: "郵便番号", prefecture: "都道府県", city: "市区町村", town: "町域", street: "番地",
        building: "建物", address_kanji: "住所", address_kana: "住所カナ", phone: "電話番号", email: "メール", number: "番号" },
  en: { id: "ID", last_name_kanji: "Last name", first_name_kanji: "First name", last_name_kana: "Last name kana", first_name_kana: "First name kana",
        birth_date: "Date of birth", sex: "Sex", nationality: "Nationality", postal_code: "Postal code", prefecture: "Prefecture", city: "City",
        town: "Town", street: "Street", building: "Building", address_kanji: "Address", address_kana: "Address kana", phone: "Phone",
        email: "Email", number: "Number" },
};
// Python の側のエラー（日本語）の英語訳
const ERRORS_EN = [
  [/個しかなく/, "The phone range has fewer numbers than people. Use a wider range, or make fewer people."],
  [/電話番号|末尾にだけ/, "Write the phone range like 000-1234-xxxx: 10 or 11 digits starting with 0, with x only at the end."],
  [/列の名前が重なって/, "Two columns have the same name. Choose another name."],
  [/ドメイン/, "Write the email domain like example.com."],
];
// 日本語の画面の文は HTML に書いてあるものを使う
for (const el of document.querySelectorAll("[data-t]")) TEXT.ja[el.dataset.t] = el.textContent;

let lang = "ja";
let ready = false, failed = false, slow = false, busy = "";
let result = null, resultMode = "people", stale = false, problem = null;
const t = (key) => TEXT[lang][key];
const mode = () => document.querySelector("[name=mode]:checked").value;

// ---------------------------------------------------------------- Python とのやり取り

const worker = new Worker("worker.js?v=__VERSION__", { type: "module" });
const waiting = new Map();
let nextId = 0;
const call = (name, arg) => new Promise((resolve, reject) => {
  waiting.set(++nextId, { resolve, reject });
  worker.postMessage({ id: nextId, call: name, arg });
});
function fail() {
  failed = true;
  busy = "";
  render();
}
worker.onmessage = ({ data }) => {
  if (data.type === "ready") {
    ready = true;
    render();
  } else if (data.type === "failed") {
    console.error(data.detail);
    fail();
  } else {
    const { resolve, reject } = waiting.get(data.id);
    waiting.delete(data.id);
    data.type === "result" ? resolve(data.value) : reject(new Error(data.detail));
  }
};
worker.onerror = fail;
setTimeout(() => { slow = true; render(); }, 30000);

// ---------------------------------------------------------------- 表示

function render() {
  document.documentElement.lang = lang;
  document.title = t("title");
  for (const el of document.querySelectorAll("[data-t]")) el.textContent = t(el.dataset.t);
  for (const el of document.querySelectorAll("[data-aria]")) el.setAttribute("aria-label", t(el.dataset.aria));
  for (const b of document.querySelectorAll("[data-lang]")) b.setAttribute("aria-pressed", b.dataset.lang === lang);
  document.querySelector("[data-href=guide]").href =
    `https://github.com/Reafves/jp-dummy-data/blob/main/docs/guide${lang === "ja" ? "" : ".en"}.md`;
  for (const li of $("columns").children) labelColumn(li);
  for (const form of ["people", "digits"]) $(form).hidden = mode() !== form;

  for (const b of document.querySelectorAll("form > .primary, .downloads button")) b.disabled = failed || !!busy;
  const shown = result && !failed;
  $("status").textContent = failed ? "" : busy ? t(ready ? busy : "queued")
    : !ready ? t(slow ? "slow" : "loading")
    : result ? t("done")(result.total.toLocaleString(), result.total > result.preview.length ? result.preview.length : 0)
    : problem ? "" : t("empty");
  const message = failed ? t("failed") : problem ? problem() : "";
  $("error").hidden = !message;
  $("error").textContent = message;
  $("output").hidden = !shown;
  if (!shown) return;

  $("again").hidden = resultMode !== "people" || mode() !== "people";
  $("warnings").replaceChildren(...[...(stale ? ["stale"] : []), ...result.warnings].map((k) => make("li", t(k))));
  const head = make("tr");
  for (const f of result.fields) {
    const th = make("th", FIELDS[lang][f] ?? f);
    th.scope = "col";
    if (FIELDS[lang][f]) th.append(make("small", f));
    head.append(th);
  }
  document.querySelector("thead").replaceChildren(head);
  document.querySelector("tbody").replaceChildren(...result.preview.map((row) => {
    const tr = make("tr");
    tr.append(...row.map((v) => make("td", v)));
    return tr;
  }));
}

function make(tag, text = "") {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}

// ---------------------------------------------------------------- 番号の列

function labelColumn(li) {
  const [name, length] = li.querySelectorAll("input");
  name.setAttribute("aria-label", t("name"));
  name.placeholder = t("name");
  length.setAttribute("aria-label", t("digits"));
  li.querySelector("span").textContent = t("unit");
  li.querySelector("button").setAttribute("aria-label", `${t("remove")}: ${name.value}`);
}

function addColumn(name, length) {
  const li = make("li"), a = make("input"), b = make("input"), remove = make("button", "×");
  a.type = "text";
  a.value = name;
  Object.assign(b, { type: "number", min: 1, max: 64, value: length });
  remove.type = "button";
  remove.onclick = () => {
    li.remove();
    changed();
    $("presets").querySelector("button").focus();
  };
  li.append(a, b, make("span"), remove);
  $("columns").append(li);
  labelColumn(li);
  changed();
  if (!name) a.focus();
}

// ---------------------------------------------------------------- 入力

class Invalid extends Error {
  constructor(input, text) {
    super();
    Object.assign(this, { input, text });
  }
}
function whole(input, min, max) {
  const v = input.value.trim() === "" ? NaN : Number(input.value);
  if (!Number.isSafeInteger(v) || v < min || v > max) {
    throw new Invalid(input, () => (max === Infinity ? t("integer") : t("range")(min, max)));
  }
  return v;
}

function peopleOptions() {
  const o = {
    count: whole($("count"), 1, MAX),
    foreignRate: whole($("foreign"), 0, 100) / 100,
    phones: $("phones").value.split(/[,、\s]+/).filter(Boolean),
    digits: [...$("columns").children].map((li) => {
      const [name, length] = li.querySelectorAll("input");
      if (!name.value.trim() || /[:：]/.test(name.value)) throw new Invalid(name, () => t("column"));
      return `${name.value.trim()}:${whole(length, 1, 64)}`;
    }),
    birthFrom: $("birthFrom").value, birthTo: $("birthTo").value, domain: $("domain").value.trim(),
    uniform: $("uniform").checked,
  };
  if (!o.birthFrom || !o.birthTo || o.birthFrom > o.birthTo) throw new Invalid($("birthFrom"), () => t("dates"));
  return { ...o, seed: whole($("seed"), -Infinity, Infinity) };
}

async function run(kind, options) {
  for (const el of document.querySelectorAll("[aria-invalid]")) el.removeAttribute("aria-invalid");
  problem = null;
  try {
    const arg = options();
    busy = "working";
    stale = false;
    render();
    result = await call(`make_${kind}`, arg);
    resultMode = kind;
  } catch (e) {
    result = null;
    if (e instanceof Invalid) {
      problem = e.text;
      const details = e.input.closest("details");
      if (details) details.open = true;
      e.input.setAttribute("aria-invalid", "true");
      e.input.focus();
    } else {
      problem = () => (lang === "en" && ERRORS_EN.find(([re]) => re.test(e.message))?.[1]) || e.message;
    }
  }
  busy = "";
  render();
  // 画面が狭いと結果は設定の下にあるので、見える所まで動かす
  const box = document.querySelector(".result");
  if (result && box.getBoundingClientRect().top > innerHeight * 0.6) box.scrollIntoView();
}

async function save(kind) {
  busy = "saving";
  render();
  try {
    const bytes = await call("export", kind);
    const type = kind === "xlsx" ? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" : "text/csv";
    const a = make("a");
    a.href = URL.createObjectURL(new Blob([bytes], { type }));
    a.download = `dummy-${resultMode}.${kind}`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  } catch (e) {
    problem = () => e.message;
  }
  busy = "";
  render();
}

function changed() {
  if (result && !stale) {
    stale = true;
    render();
  }
}

$("people").onsubmit = (e) => { e.preventDefault(); run("people", peopleOptions); };
$("digits").onsubmit = (e) => {
  e.preventDefault();
  run("digits", () => ({ length: whole($("length"), 1, 64), count: whole($("amount"), 1, MAX) }));
};
for (const id of ["people", "digits"]) $(id).addEventListener("input", changed);
for (const box of document.querySelectorAll(".quick[data-for]")) {
  box.onclick = ({ target }) => {
    if (target.tagName !== "BUTTON") return;
    $(box.dataset.for).value = target.textContent;
    changed();
  };
}
$("presets").onclick = ({ target }) => {
  if (target.dataset.length) addColumn(lang === "ja" ? target.dataset.name : target.dataset.nameEn, target.dataset.length);
};
for (const b of document.querySelectorAll("[data-kind]")) b.onclick = () => save(b.dataset.kind);
$("again").onclick = () => {
  $("seed").value = Math.floor(Math.random() * 1e9);
  run("people", peopleOptions);
};
for (const r of document.querySelectorAll("[name=mode]")) {
  r.onchange = () => {
    if (!busy) result = null;
    problem = null;
    stale = false;
    render();
  };
}
for (const b of document.querySelectorAll("[data-lang]")) b.onclick = () => { lang = b.dataset.lang; render(); };

if (!navigator.languages.some((l) => l.startsWith("ja"))) lang = "en";
render();
