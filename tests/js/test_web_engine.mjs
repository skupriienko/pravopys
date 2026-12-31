import test from "node:test";
import assert from "node:assert/strict";
import crypto from "node:crypto";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";
import vm from "node:vm";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, "..", "..");

function loadBundledEngine() {
  const pyCode = [
    "import sys",
    `sys.path.insert(0, ${JSON.stringify(path.join(REPO_ROOT, "src"))})`,
    "from pravopys.web import build_standalone_js",
    "sys.stdout.write(build_standalone_js(include_lexicon=True))",
  ].join("; ");

  const pythonBin = process.env.PRAVOPYS_PYTHON || "python3";
  const jsSource = execFileSync(pythonBin, ["-c", pyCode], {
    encoding: "utf8",
    maxBuffer: 16 * 1024 * 1024,
  });

  const sandbox = {
    console,
    Uint32Array,
    Int32Array,
    Object,
    Array,
    String,
    RegExp,
    Math,
    WeakMap,
    Map,
    Set,
    Boolean,
    Number,
    Date,
  };
  sandbox.globalThis = sandbox;
  sandbox.window = sandbox;
  vm.runInNewContext(jsSource, sandbox);
  return { engine: sandbox.Pravopys2026, jsSource };
}

const { engine, jsSource } = loadBundledEngine();

test("frozen window.Pravopys2026 contract & standardMeta", () => {
  assert.equal(engine.version, "1.1.1");
  assert.equal(Object.isFrozen(engine), true);
  assert.equal(Object.isFrozen(engine.standardMeta), true);
  assert.equal(engine.standardMeta.effectiveDate, "2026-03-28");
  assert.equal(engine.standardMeta.decisionNo, "47");
  assert.equal(engine.standardMeta.decisionDate, "2026-03-01");
  assert.equal(engine.standardMeta.vruResolution, "4764-IX");
  assert.equal(engine.standardMeta.vruDate, "2026-01-15");
  assert.equal(engine.standardMeta.cmuResolution, "398");
  assert.equal(engine.standardMeta.cmuDate, "2026-03-27");
  assert.equal(engine.standardMeta.pages, 426);
  assert.equal(
    engine.standardMeta.pdfSha256,
    "e593956bfba6737d991a76fa86970db9c10a5cd7fd8895bae67f2b9a950c3a92"
  );
  assert.ok(engine.embeddedData && engine.embeddedData.tables);
});

test("zero XSS sinks and zero OPSEC leaks in standalone JS", () => {
  for (const banned of [
    ".innerHTML",
    ".outerHTML",
    ".insertAdjacentHTML",
    ".style",
    "document.write(",
    "eval(",
    "Function(",
    ".exec(",
  ]) {
    assert.equal(jsSource.includes(banned), false, `Found banned pattern: ${banned}`);
  }
  const blockedTok = new RegExp(["v", "u", "e"].join(""), "i");
  assert.equal(blockedTok.test(jsSource), false, "Found prohibited token in JS bundle");
});

test("homograph safety (0 corruptions) & unambiguous collocations", () => {
  const safeCases = [
    "біля Києва",
    "грати роль",
    "нарахування пені",
    "соціальний гніт",
    "Кримського півострова",
    "тона, мула, бона, мана, гуля",
  ];
  for (const phrase of safeCases) {
    const diags = engine.evaluate(phrase);
    assert.equal(diags.length, 0, `Unexpected diagnostic on safe homograph: ${phrase} -> ${JSON.stringify(diags)}`);
    const res = engine.applyFixes(phrase, { includeUnsafe: true });
    assert.equal(res.text, phrase);
  }

  assert.equal(engine.applyFixes("за гратами і під гратами").text, "за ґратами і під ґратами");
  assert.equal(engine.evaluate("за гратами").length, 1);
  assert.equal(engine.applyFixes("гніт свічки та мана небесна").text, "ґніт свічки та манна небесна");
});

test("CMP035, CMP036, TYP001, STEM_REPLACEMENTS, INF116, DISPLAY_ONLY calques", () => {
  assert.equal(engine.applyFixes("контр-адмірал").text, "контрадмірал");
  assert.equal(engine.applyFixes("пан-європейський і супер-яхта").text, "пан’європейський і супер’яхта");
  for (const kept of ["екс-Югославія", "екс-НДР", "анти-АВН"]) {
    assert.equal(engine.evaluate(kept).length, 0);
    assert.equal(engine.applyFixes(kept).text, kept);
  }

  assert.equal(engine.applyFixes("пі́в-Ки́єва").text, "пі́в Ки́єва");
  for (const w of ["пів’яблука", "півяблука"]) {
    const ds = engine.evaluate(w);
    assert.deepEqual(Array.from(ds, (d) => d.code), ["CMP036"]);
    assert.equal(engine.applyFixes(w).text, "пів яблука");
  }
  for (const fused of ["півріччя", "півстоліття", "півсторіччя", "півфіналу", "півзахисту", "півмісяця", "півкулі", "півтіні", "півоберту", "півовалу", "піваркуша", "півлітра", "півострова"]) {
    assert.equal(engine.applyFixes(fused, { includeUnsafe: true }).text, fused);
  }

  for (const compound of ["IT-сектор", "VIP-клієнт", "COVID-сертифікат", "SIM-картка", "IP-адреса", "PR-кампанія", "SMS-повідомлення"]) {
    assert.equal(engine.evaluate(compound).length, 0, `False TYP001 on ${compound}`);
  }
  assert.equal(engine.applyFixes("Hовина і пiдпис").text, "Новина і підпис");

  assert.equal(
    engine.applyFixes("законопроекту спецпроектів інвестпроект проекції проектуванням траекторії фойє лойяльність фейєрверків").text,
    "законопроєкту спецпроєктів інвестпроєкт проєкції проєктуванням траєкторії фоє лояльність феєрверків"
  );

  assert.equal(engine.applyFixes("Давайте перевіримо це.", { includeUnsafe: true }).text, "Перевірмо це.");
  const relDiags = engine.evaluate("Це може відноситися до теми.");
  assert.equal(relDiags.length, 1);
  assert.equal(relDiags[0].safety, "display-only");
  assert.equal(relDiags[0].replacement, null);
  assert.equal(engine.applyFixes("Це може відноситися до теми.", { includeUnsafe: true }).text, "Це може відноситися до теми.");
});

test("inch-mark guard, TYP006, TYP007 Bidi stripping, confusable apostrophes, EUP024/EUP025", () => {
  const inch = 'Екран 15" і монітор 27".';
  assert.equal(engine.evaluate(inch).length, 0);
  assert.equal(engine.formatText(inch), inch);
  assert.equal(engine.applyFixes('Він сказав "рік 2026" про 15" екран.').text, 'Він сказав «рік 2026» про 15" екран.');
  assert.equal(
    engine.applyFixes('Відзначив: "екран 15" працює без збоїв".').text,
    'Відзначив: «екран 15" працює без збоїв».'
  );
  assert.equal(
    engine.formatText('Відзначив: "екран 15" працює без збоїв".'),
    'Відзначив: «екран 15" працює без збоїв».'
  );

  assert.equal(engine.applyFixes("Слово , слово .").text, "Слово, слово.");
  const dotfileSample = "Підтримуються лише файли .txt та .md, а також .json, .well-known і .5.";
  assert.equal(engine.evaluate(dotfileSample).length, 0);
  assert.equal(engine.applyFixes(dotfileSample).text, dotfileSample);
  assert.equal(engine.formatText(dotfileSample), dotfileSample);
  assert.equal(engine.evaluate("Київ : Наукова думка, 2019.").length, 0);
  assert.equal(engine.applyFixes("Сло\u00adво\u202eтест\u200b\ufeff.").text, "Словотест.");
  assert.equal(engine.applyFixes("м`яч м´яч м‘яч мʼяч м'яч").text, "м’яч м’яч м’яч м’яч м’яч");
  assert.equal(engine.applyFixes("книги і журнали з школи", { includeUnsafe: true }).text, "книги й журнали зі школи");
});

test("protected spans: piped wikilinks, unpiped wikilinks, astral emoji UTF-16 offsets, cursor guard", () => {
  assert.equal(
    engine.applyFixes("[[Проект (значення)|проект]] і [[Проект]]").text,
    "[[Проект (значення)|проєкт]] і [[Проект]]"
  );

  const emojiSample = "🇺🇦🚀 Цей проект працює!";
  const diags = engine.evaluate(emojiSample);
  assert.equal(diags.length, 1);
  assert.equal(emojiSample.slice(diags[0].start, diags[0].end), "проект");
  assert.equal(engine.applyFixes(emojiSample).text, "🇺🇦🚀 Цей проєкт працює!");

  // Cursor active-token protection & delta tracking
  const curRes = engine.applyFixes("Цей веб-сайт і проект", {
    cursorOffset: 19,
    protectActiveTokenAtCursor: true,
  });
  assert.equal(curRes.text, "Цей вебсайт і проект");
  assert.equal(curRes.appliedCount, 1);
  assert.equal(curRes.skippedCount, 1);
  assert.equal(curRes.newCursorOffset, 18);
});

test("idempotency, Myers diff + >10k fallback, pure-JS SHA-256, 7-Law FSM, sections, lexicon, feedback card", () => {
  const sample = 'Він сказав "Привіт" - 2010-2026 рр., Шевченко Т. Г. має 20 %  тут.';
  const f1 = engine.formatText(sample);
  const f2 = engine.formatText(f1);
  assert.equal(f2, f1);

  const a1 = engine.applyFixes("Цей проект і веб-сайт.").text;
  const a2 = engine.applyFixes(a1).text;
  assert.equal(a2, a1);

  // Diff reconstruction invariant + large line-diff fallback
  const diff = engine.computeDiff("Цей проект працює.", "Цей проєкт працює чудово.");
  assert.equal(diff.filter((d) => d.op !== "insert").map((d) => d.text).join(""), "Цей проект працює.");
  assert.equal(diff.filter((d) => d.op !== "delete").map((d) => d.text).join(""), "Цей проєкт працює чудово.");

  const bigA = "Слово рядок тест перевірка.\n".repeat(1600);
  const bigB = bigA + "Новий рядок.\n";
  const bigDiff = engine.computeDiff(bigA, bigB);
  assert.equal(bigDiff.filter((d) => d.op !== "delete").map((d) => d.text).join(""), bigB);

  // Pure-JS SHA-256 parity with Node crypto (including Cyrillic & astral emoji)
  for (const s of ["", "Привіт, світе!", "🇺🇦 Український правопис 2026 — проєкт!"]) {
    assert.equal(engine.sha256Hex(s), crypto.createHash("sha256").update(s, "utf8").digest("hex"));
  }

  // 7-Law FSM
  const fsm = engine.auditFsm("Цей проект і `code` [1].", "Цей проєкт і `code` [1].");
  assert.equal(fsm.passed, true);
  assert.equal(fsm.score, 100);
  assert.equal(fsm.laws.length, 7);
  assert.equal(fsm.receiptSha256.length, 64);

  // Sections (4.1 + 168 = 169) & Lexicon lookups
  const allSections = engine.searchSections("");
  assert.equal(allSections.length, 169);
  assert.equal(allSections[0].section, "4.1");
  assert.equal(engine.searchSections("36")[0].section, 36);

  for (const term of ["Київ", "автомобіль", "проєкт", "контрадмірал", "індик"]) {
    const hits = engine.searchLexicon(term, 10);
    assert.ok(hits.length >= 1, `Expected lexicon hit for ${term}`);
  }

  // Privacy-safe feedback card (zero manuscript leakage, snippet <= 64 chars)
  const longDiag = {
    code: "LOAN126",
    section: "§ 126",
    snippet: "дуже_довгий_фрагмент_".repeat(6),
    replacement: "проєкт",
  };
  const card = engine.buildFeedbackCard(longDiag, { profile: "general", variantPolicy: "preserve" });
  assert.equal(card.githubIssueUrl, "https://github.com/skupriienko/pravopys/issues/new/choose");
  assert.ok(card.clipboardText.includes("LOAN126"));
  assert.ok(card.clipboardText.includes("v1.1.1"));
  const snippetLine = card.clipboardText.split("\n").find((l) => l.startsWith("Фрагмент:"));
  assert.ok(snippetLine && snippetLine.length <= 80);

  // codePrefixAlias support
  const encDiags = engine.evaluate("На сьогодні видатний текст.", {
    checkEncyclopedic: true,
    codePrefixAlias: { ENC: "STYLE" },
  });
  assert.ok(encDiags.some((d) => d.code === "STYLE002" && d.prefix === "STYLE" && d.category === "encyclopedic"));
});

test("100,000-char WCET performance budget", () => {
  const unit = "Український проєкт розвитку мовної інфраструктури охоплює 168 параграфів та типографіку 2026 року. ";
  const repeats = Math.ceil(100000 / unit.length);
  const text100k = unit.repeat(repeats).slice(0, 100000);
  assert.equal(text100k.length, 100000);

  // Warmup V8 JIT
  engine.evaluate(text100k.slice(0, 5000));
  engine.evaluate(text100k);
  engine.evaluate(text100k);

  const runs = [];
  for (let r = 0; r < 5; r++) {
    const t0 = performance.now();
    engine.evaluate(text100k);
    runs.push(performance.now() - t0);
  }
  runs.sort((a, b) => a - b);
  const medianMs = runs[2];
  const budgetMs = Number(process.env.PRAVOPYS_WCET_MS || (process.env.CI ? 150 : 60));
  console.log(`[WCET 100k chars] median=${medianMs.toFixed(2)} ms (budget=${budgetMs} ms, runs=${runs.map((x) => x.toFixed(2)).join(", ")})`);
  assert.ok(medianMs < budgetMs, `100k-char evaluate() exceeded ${budgetMs} ms WCET: ${medianMs.toFixed(2)} ms`);
});
