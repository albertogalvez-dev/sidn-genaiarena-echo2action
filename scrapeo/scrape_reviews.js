const fs = require("fs");
const path = require("path");
const { parse } = require("csv-parse/sync");
const { stringify } = require("csv-stringify/sync");
const { chromium } = require("playwright");

const argv = parseArgs(process.argv.slice(2));
const defaultInputCsv = fs.existsSync("tiendas_neksus_por_localidad.csv")
  ? "tiendas_neksus_por_localidad.csv"
  : "tiendas_neksus_espana.csv";

const CONFIG = {
  inputCsv: argv.input || process.env.INPUT_CSV || defaultInputCsv,
  outputCsv: argv.output || process.env.OUTPUT_CSV || "google_reviews_one_store.csv",
  province: argv.province || process.env.PROVINCE || "",
  city: argv.city || process.env.CITY || "",
  onlyBrand: argv.onlyBrand || process.env.ONLY_BRAND || "",
  nameContains: argv.nameContains || process.env.NAME_CONTAINS || "",
  reviewSort: argv.reviewSort || process.env.REVIEW_SORT || "",
  resume: toBoolean(argv.resume ?? process.env.RESUME, true),
  start: toPositiveInteger(argv.start || process.env.START, 0),
  limit: toPositiveInteger(argv.limit || process.env.LIMIT, 1),
  storeTimeoutMs: toPositiveInteger(argv.storeTimeoutMs || process.env.STORE_TIMEOUT_MS, 180000),
  headless: toBoolean(argv.headless ?? process.env.HEADLESS, true),
  slowMo: toPositiveInteger(argv.slowMo || process.env.SLOW_MO, 0),
  waitMs: toPositiveInteger(argv.waitMs || process.env.WAIT_MS, 3000),
  maxScrolls: toPositiveInteger(argv.maxScrolls || process.env.MAX_SCROLLS, 60),
  browserChannel: argv.browserChannel || process.env.BROWSER_CHANNEL || "msedge",
  profileDir: argv.profileDir || process.env.PROFILE_DIR || ".edge-profile-neksus",
  debugReviewText: toBoolean(argv.debugReviewText ?? process.env.DEBUG_REVIEW_TEXT, false),
};

const ALLOWED_BRANDS = [
  "neksus",
  "masorange",
  "mas orange",
  "orange",
  "jazztel",
  "yoigo",
  "masmovil",
  "mas movil",
];

const BLOCKED_BRANDS = [
  "radiokable",
];

const BRAND_GROUPS = {
  neksus: ["neksus"],
  orange: ["orange"],
  jazztel: ["jazztel"],
  yoigo: ["yoigo"],
  masorange: ["masorange", "mas orange"],
  masmovil: ["masmovil", "mas movil"],
};

const REVIEW_SORT_LABELS = {
  relevant: ["mas relevantes", "most relevant"],
  newest: ["mas recientes", "newest"],
  highest: ["mayor puntuacion", "highest rating"],
  lowest: ["menor puntuacion", "lowest rating"],
};

function parseArgs(parts) {
  const parsed = {};

  for (let i = 0; i < parts.length; i += 1) {
    const part = parts[i];
    if (!part.startsWith("--")) {
      continue;
    }

    const equalIndex = part.indexOf("=");
    if (equalIndex >= 0) {
      parsed[part.slice(2, equalIndex)] = part.slice(equalIndex + 1);
      continue;
    }

    const key = part.slice(2);
    const next = parts[i + 1];
    if (!next || next.startsWith("--")) {
      parsed[key] = "true";
      continue;
    }

    parsed[key] = next;
    i += 1;
  }

  return parsed;
}

function toPositiveInteger(value, fallback) {
  const parsed = Number.parseInt(value, 10);
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : fallback;
}

function toBoolean(value, fallback) {
  if (value === undefined || value === null || value === "") {
    return fallback;
  }

  const normalized = String(value).trim().toLowerCase();
  if (["1", "true", "yes", "si", "on"].includes(normalized)) {
    return true;
  }
  if (["0", "false", "no", "off"].includes(normalized)) {
    return false;
  }

  return fallback;
}

function normalizeText(value) {
  return String(value || "")
    .replace(/\s+/g, " ")
    .trim()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

function stripBom(text) {
  return text.charCodeAt(0) === 0xfeff ? text.slice(1) : text;
}

function repairEncoding(value) {
  const text = String(value || "");
  if (!text || !/[ÃÂâ€]/.test(text)) {
    return text;
  }

  try {
    const repaired = Buffer.from(text, "latin1").toString("utf8");
    return repaired && !repaired.includes("\ufffd") ? repaired : text;
  } catch {
    return text;
  }
}

function normalizeLoadedValue(value) {
  if (Array.isArray(value)) {
    return value.map(normalizeLoadedValue);
  }

  if (value && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value).map(([key, nestedValue]) => [key, normalizeLoadedValue(nestedValue)]),
    );
  }

  return typeof value === "string" ? repairEncoding(value) : value;
}

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

async function withTimeout(taskPromise, timeoutMs, label) {
  if (!timeoutMs || timeoutMs <= 0) {
    return taskPromise;
  }

  let timer;

  try {
    return await Promise.race([
      taskPromise,
      new Promise((_, reject) => {
        timer = setTimeout(() => {
          reject(new Error(`Tiempo agotado tras ${timeoutMs} ms en ${label}`));
        }, timeoutMs);
      }),
    ]);
  } finally {
    clearTimeout(timer);
  }
}

function inferProvinceFromFile(filePath) {
  const fileName = normalizeText(path.basename(filePath));
  if (fileName.includes("granada")) {
    return "Granada";
  }

  return "";
}

function readInputRows(filePath) {
  const absolutePath = path.resolve(filePath);
  const text = stripBom(fs.readFileSync(absolutePath, "utf8"));
  const extension = path.extname(absolutePath).toLowerCase();

  if (extension === ".csv") {
    return parse(text, { columns: true, skip_empty_lines: true })
      .map(row => normalizeLoadedValue(row));
  }

  const parsed = JSON.parse(text);
  const rows = Array.isArray(parsed) ? parsed : [parsed];
  return rows.map(row => normalizeLoadedValue(row));
}

function writeCsvRows(filePath, rows) {
  const absolutePath = path.resolve(filePath);
  const columns = [...new Set(rows.flatMap(row => Object.keys(row)))];
  const csv = stringify(rows, { header: true, columns });
  fs.writeFileSync(absolutePath, `\ufeff${csv}`, "utf8");
}

function firstNonEmpty(...values) {
  for (const value of values) {
    if (String(value || "").trim()) {
      return String(value).trim();
    }
  }
  return "";
}

function parseAuthorReviewCount(authorMeta) {
  const normalized = normalizeText(authorMeta);
  const match = normalized.match(/(\d[\d.]*)\s+resenas?/);
  if (!match) {
    return 0;
  }

  return Number.parseInt(match[1].replace(/[^\d]/g, ""), 10) || 0;
}

function simplifyAuthorMeta(authorMeta) {
  const count = parseAuthorReviewCount(authorMeta);
  if (!count) {
    return "";
  }

  return count === 1 ? "1 reseña" : `${count} reseñas`;
}

function hasMoreReviews(authorMeta) {
  const count = parseAuthorReviewCount(authorMeta);
  if (!count) {
    return "";
  }

  return count > 1 ? "true" : "false";
}

function buildStoreId(store) {
  return [
    firstNonEmpty(store.nombre, store.store_name),
    firstNonEmpty(store.direccion, store.direccion_exacta, store.address),
    firstNonEmpty(store.codigo_postal, store.postal_code),
    firstNonEmpty(store.localidad, store.ciudad, store.ciudad_original),
    firstNonEmpty(store.provincia_normalizada, store.provincia, store.provincia_original),
    firstNonEmpty(store.telefono, store.phone),
  ]
    .map(normalizeText)
    .join("|");
}

function buildStoreQuery(store) {
  if (String(store.google_query || "").trim()) {
    return String(store.google_query).trim();
  }

  return [
    store.nombre,
    firstNonEmpty(store.direccion, store.direccion_exacta, store.address),
    store.codigo_postal,
    firstNonEmpty(store.localidad, store.ciudad, store.ciudad_original),
    firstNonEmpty(store.provincia_normalizada, store.provincia, store.provincia_original),
    firstNonEmpty(store.pais, "Espana"),
    firstNonEmpty(store.telefono, store.phone),
  ]
    .filter(Boolean)
    .join(", ");
}

function isLikelySamePlace(storeName, placeTitle) {
  const left = normalizeText(storeName).replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim();
  const right = normalizeText(placeTitle).replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim();

  if (!left || !right) {
    return true;
  }

  return left.includes(right) || right.includes(left);
}

function getActiveBrands() {
  if (!CONFIG.onlyBrand) {
    return ALLOWED_BRANDS;
  }

  const normalizedBrand = normalizeText(CONFIG.onlyBrand).replace(/\s+/g, "");
  return BRAND_GROUPS[normalizedBrand] || [normalizeText(CONFIG.onlyBrand)];
}

function matchesActiveBrands(text) {
  const normalizedText = normalizeText(text);
  if (!normalizedText) {
    return false;
  }

  return getActiveBrands().some(brand => normalizedText.includes(brand));
}

function normalizeStoreMatchValue(value) {
  return normalizeText(value)
    .replace(/[^a-z0-9]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function rowMatchesStore(row, store) {
  const rowLocality = normalizeStoreMatchValue(firstNonEmpty(row.localidad_tienda, row.localidad, row.ciudad));
  const storeLocality = normalizeStoreMatchValue(firstNonEmpty(store.localidad, store.ciudad, store.ciudad_original));
  const rowAddress = normalizeStoreMatchValue(firstNonEmpty(row.direccion_tienda, row.direccion));
  const storeAddress = normalizeStoreMatchValue(firstNonEmpty(store.direccion, store.direccion_exacta, store.address));

  if (storeLocality && rowLocality && rowLocality !== storeLocality) {
    return false;
  }

  if (storeAddress && rowAddress) {
    return rowAddress.includes(storeAddress) || storeAddress.includes(rowAddress);
  }

  const rowName = normalizeStoreMatchValue(firstNonEmpty(row.tienda, row.nombre));
  const storeName = normalizeStoreMatchValue(firstNonEmpty(store.nombre, store.store_name));
  return !!rowName && !!storeName && (rowName.includes(storeName) || storeName.includes(rowName));
}

function isCompletedStoreRows(rows) {
  if (!rows.length) {
    return false;
  }

  const firstRow = rows[0];
  if (firstRow.estado_extraccion === "no_reviews") {
    return true;
  }

  if (firstRow.estado_extraccion !== "ok") {
    return false;
  }

  const totalReviews = Number.parseInt(firstRow.total_reviews || "0", 10) || 0;
  if (totalReviews <= 0) {
    return true;
  }

  const okRows = rows.filter(row => row.estado_extraccion === "ok").length;
  return okRows >= totalReviews;
}

function isAllowedPlaceTitle(placeTitle) {
  const normalizedTitle = normalizeText(placeTitle);
  if (!normalizedTitle) {
    return true;
  }

  if (BLOCKED_BRANDS.some(brand => normalizedTitle.includes(brand))) {
    return false;
  }

  return getActiveBrands().some(brand => normalizedTitle.includes(brand));
}

function loadStores() {
  const inferredProvince = inferProvinceFromFile(CONFIG.inputCsv);
  let rows = readInputRows(CONFIG.inputCsv)
    .map((row, index) => {
      const normalizedRow = {
        ...row,
        nombre: firstNonEmpty(row.nombre, row.store_name, row.name),
        direccion: firstNonEmpty(row.direccion, row.direccion_exacta, row.address),
        codigo_postal: firstNonEmpty(row.codigo_postal, row.postal_code),
        localidad: firstNonEmpty(row.localidad, row.ciudad, row.city, row.ciudad_original),
        provincia_normalizada: firstNonEmpty(
        row.provincia_normalizada,
        row.provincia,
        row.province,
        row.provincia_original,
        CONFIG.province,
        inferredProvince,
        ),
      };

      return {
        ...normalizedRow,
        store_id: buildStoreId(normalizedRow),
        input_row_number: String(index + 2),
        google_query: buildStoreQuery(normalizedRow),
      };
    });

  if (CONFIG.onlyBrand) {
    rows = rows.filter(row => matchesActiveBrands(firstNonEmpty(row.nombre, row.google_query)));
  }

  if (CONFIG.nameContains) {
    const expectedName = normalizeText(CONFIG.nameContains);
    rows = rows.filter(row => normalizeText(firstNonEmpty(row.nombre, row.google_query)).includes(expectedName));
  }

  if (CONFIG.province) {
    const expectedProvince = normalizeText(CONFIG.province);
    rows = rows.filter(row => normalizeText(firstNonEmpty(row.provincia_normalizada, row.provincia, row.provincia_original)) === expectedProvince);
  }

  if (CONFIG.city) {
    const expectedCity = normalizeText(CONFIG.city);
    rows = rows.filter(row => normalizeText(firstNonEmpty(row.localidad, row.ciudad, row.ciudad_original)) === expectedCity);
  }

  if (CONFIG.start > 0) {
    rows = rows.slice(CONFIG.start);
  }

  if (CONFIG.limit > 0) {
    rows = rows.slice(0, CONFIG.limit);
  }

  return rows;
}

async function acceptConsentIfPresent(page, targetUrl) {
  const clicked = await page.evaluate(() => {
    const normalize = value => String(value || "")
      .replace(/\s+/g, " ")
      .trim()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();

    const candidates = Array.from(document.querySelectorAll("button"));
    const button = candidates.find(element => {
      const text = normalize(`${element.getAttribute("aria-label") || ""} ${element.textContent || ""}`);
      return /aceptar todo|accept all|i agree|acepto/.test(text);
    });

    if (!button) {
      return false;
    }

    button.click();
    return true;
  }).catch(() => false);

  if (clicked) {
    await sleep(3000);
  }

  if (/consent\.google\.com/i.test(page.url())) {
    await page.goto(targetUrl, {
      waitUntil: "domcontentloaded",
      timeout: 60000,
    });
    await sleep(3000);
  }
}

async function openStorePlace(page, store) {
  const targetUrl = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(store.google_query)}`;

  await page.goto(targetUrl, {
    waitUntil: "domcontentloaded",
    timeout: 60000,
  });

  await acceptConsentIfPresent(page, targetUrl);
  await sleep(CONFIG.waitMs);

  if (/\/maps\/search\//i.test(page.url())) {
    const firstPlaceUrl = await page.evaluate(() => {
      const link = Array.from(document.querySelectorAll('a[href*="/maps/place/"]'))
        .find(element => element.href);
      return link ? link.href : "";
    }).catch(() => "");

    if (firstPlaceUrl) {
      await page.goto(firstPlaceUrl, {
        waitUntil: "domcontentloaded",
        timeout: 60000,
      });
      await sleep(CONFIG.waitMs);
    }
  }
}

async function clickMoreReviews(page) {
  for (let attempt = 0; attempt < 5; attempt += 1) {
    const clicked = await page.evaluate(() => {
      const normalize = value => String(value || "")
        .replace(/\s+/g, " ")
        .trim()
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLowerCase();

      const elements = Array.from(document.querySelectorAll("button, [role='tab'], a"));
      const target = elements.find(element => /mas resenas/.test(normalize(`${element.getAttribute("aria-label") || ""} ${element.textContent || ""}`)));

      if (!target) {
        return false;
      }

      target.click();
      return true;
    });

    if (clicked) {
      await page.waitForLoadState("domcontentloaded", { timeout: 10000 }).catch(() => {});
      await sleep(5000);
      return true;
    }

    await sleep(3000);
  }

  return false;
}

async function setReviewSort(page) {
  const sortMode = normalizeText(CONFIG.reviewSort);
  if (!sortMode || !REVIEW_SORT_LABELS[sortMode]) {
    return false;
  }

  const opened = await page.evaluate(() => {
    const normalize = value => String(value || "")
      .replace(/\s+/g, " ")
      .trim()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();

    const trigger = Array.from(document.querySelectorAll("button, [role='button'], div"))
      .find(element => /ordenar|sort|mas relevantes|most relevant|mas recientes|newest|mayor puntuacion|highest rating|menor puntuacion|lowest rating/.test(
        normalize(`${element.getAttribute("aria-label") || ""} ${element.textContent || ""}`),
      ));

    if (!trigger) {
      return false;
    }

    trigger.click();
    return true;
  }).catch(() => false);

  if (!opened) {
    return false;
  }

  await sleep(1000);

  const clicked = await page.evaluate(labels => {
    const normalize = value => String(value || "")
      .replace(/\s+/g, " ")
      .trim()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();

    const target = Array.from(document.querySelectorAll("button, [role='menuitemradio'], [role='option'], div, span, li"))
      .find(element => {
        const text = normalize(`${element.getAttribute("aria-label") || ""} ${element.textContent || ""}`);
        return labels.some(label => text.includes(label));
      });

    if (!target) {
      return false;
    }

    target.click();
    return true;
  }, REVIEW_SORT_LABELS[sortMode]).catch(() => false);

  if (!clicked) {
    return false;
  }

  await sleep(1500);
  return true;
}

function buildDirectReviewsUrl(placeUrl) {
  if (!/\/maps\/place\//i.test(placeUrl)) {
    return "";
  }

  if (placeUrl.includes("!9m1!1b1")) {
    return placeUrl;
  }

  let reviewUrl = placeUrl.replace("/data=!3m1!4b1!4m6!3m5!", "/data=!4m8!3m7!");
  reviewUrl = reviewUrl.replace(/(!8m2![^!]+![^!]+)!16s/, "$1!9m1!1b1!16s");
  return reviewUrl;
}

async function openDirectReviewsPage(page, placeUrl) {
  const reviewUrl = buildDirectReviewsUrl(placeUrl);
  if (!reviewUrl) {
    return "";
  }

  await page.goto(reviewUrl, {
    waitUntil: "domcontentloaded",
    timeout: 60000,
  });

  await acceptConsentIfPresent(page, reviewUrl);
  await sleep(CONFIG.waitMs);

  return reviewUrl;
}

async function getReviewTotals(page) {
  const bodyText = await page.evaluate(() => document.body?.innerText || "");
  const lines = bodyText
    .split("\n")
    .map(line => normalizeText(line))
    .filter(Boolean);

  let totalReviews = 0;
  let averageRating = "";

  for (const line of lines) {
    if (!averageRating && /^\d[.,]\d$/.test(line)) {
      averageRating = line.replace(",", ".");
    }

    if (/^\d[\d.]*\s+resenas?$/.test(line)) {
      const candidate = Number.parseInt(line.replace(/[^\d]/g, ""), 10);
      if (candidate > totalReviews) {
        totalReviews = candidate;
      }
      continue;
    }

    if (!averageRating) {
      const ratingMatch = line.match(/([\d.,]+)\s+estrellas/);
      if (ratingMatch) {
        averageRating = ratingMatch[1].replace(",", ".");
      }
    }

    const reviewMatch = line.match(/(\d[\d.]*)\s+resenas?/);
    if (reviewMatch) {
      const candidate = Number.parseInt(reviewMatch[1].replace(/[^\d]/g, ""), 10);
      if (candidate > totalReviews) {
        totalReviews = candidate;
      }
      continue;
    }

    const compactSummaryMatch = line.match(/[\d.,]+\((\d[\d.]*)\)/);
    if (compactSummaryMatch) {
      const candidate = Number.parseInt(compactSummaryMatch[1].replace(/[^\d]/g, ""), 10);
      if (candidate > totalReviews) {
        totalReviews = candidate;
      }
    }
  }

  return { totalReviews, averageRating };
}

async function scrollAllReviews(page, expectedReviews, stopAfterMs = 0) {
  const collectedReviews = new Map();
  let previousCollectedCount = 0;
  let previousScrollTop = -1;
  let previousScrollHeight = -1;
  let previousLastReviewId = "";
  let stagnantRounds = 0;
  const startedAt = Date.now();
  const collectEvery = 1;
  const waitBetweenScrolls = expectedReviews > 700 ? 1200 : expectedReviews > 300 ? 900 : 800;
  const maxStagnantRounds = expectedReviews > 700 ? 40 : expectedReviews > 300 ? 25 : 12;
  const maxSteps = expectedReviews > 0
    ? Math.max(CONFIG.maxScrolls, Math.ceil(expectedReviews * 2.2))
    : CONFIG.maxScrolls;

  for (let step = 0; step < maxSteps; step += 1) {
    if (stopAfterMs > 0 && Date.now() - startedAt >= stopAfterMs) {
      break;
    }

    const shouldCollect = step === 0 || step % collectEvery === 0 || stagnantRounds >= 2;
    if (shouldCollect) {
      await expandAllReviewTexts(page);
      mergeReviews(collectedReviews, await extractReviews(page));
    }

    if (expectedReviews > 0 && collectedReviews.size >= expectedReviews) {
      break;
    }

    const state = await page.evaluate(() => {
      const normalize = value => String(value || "")
        .replace(/\s+/g, " ")
        .trim()
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLowerCase();

      const cards = Array.from(document.querySelectorAll(".jftiEf.fontBodyMedium, .jftiEf"))
        .filter(card => card.querySelector(".d4r55"));

      const panel =
        document.querySelector("div.m6QErb.DxyBCb.kA9KIf.dS8AEf.XiKgde") ||
        Array.from(document.querySelectorAll("div"))
          .filter(element => element.scrollHeight > element.clientHeight + 100)
          .filter(element => element.querySelector(".jftiEf"))
          .sort((left, right) => right.scrollHeight - left.scrollHeight)[0] ||
        null;

      if (!panel) {
        return { found: false, count: cards.length };
      }

      cards.forEach(card => {
        Array.from(card.querySelectorAll("button"))
          .filter(button => {
            const text = normalize(`${button.getAttribute("aria-label") || ""} ${button.textContent || ""}`);
            return /ver mas|^mas$/.test(text);
          })
          .forEach(button => {
            try {
              button.click();
            } catch {}
          });
      });

      Array.from(panel.querySelectorAll("button"))
        .filter(button => /ver mas|^mas$/.test(normalize(`${button.getAttribute("aria-label") || ""} ${button.textContent || ""}`)))
        .forEach(button => {
          try {
            button.click();
          } catch {}
        });

      const currentTop = panel.scrollTop;
      const delta = Math.max(Math.floor(panel.clientHeight * 0.85), 720);
      const nextTop = Math.min(currentTop + delta, Math.max(panel.scrollHeight - panel.clientHeight, 0));
      panel.scrollTop = nextTop;

      const lastCard = cards[cards.length - 1] || null;
      const lastReviewId = lastCard?.getAttribute("data-review-id") || "";

      return {
        found: true,
        count: cards.length,
        scrollTop: panel.scrollTop,
        scrollHeight: panel.scrollHeight,
        clientHeight: panel.clientHeight,
        lastReviewId,
      };
    });

    if (!state.found) {
      break;
    }

    const scrollMoved = state.scrollTop > previousScrollTop;
    const scrollHeightChanged = state.scrollHeight > previousScrollHeight;
    const lastReviewChanged = state.lastReviewId && state.lastReviewId !== previousLastReviewId;
    const collectedChanged = collectedReviews.size > previousCollectedCount;

    if (!scrollMoved && !scrollHeightChanged && !lastReviewChanged && !collectedChanged) {
      stagnantRounds += 1;
    } else {
      stagnantRounds = 0;
    }

    previousCollectedCount = collectedReviews.size;
    previousScrollTop = state.scrollTop;
    previousScrollHeight = state.scrollHeight;
    previousLastReviewId = state.lastReviewId;

    if (stagnantRounds >= maxStagnantRounds) {
      break;
    }

    await sleep(waitBetweenScrolls);
  }

  await expandAllReviewTexts(page);
  mergeReviews(collectedReviews, await extractReviews(page));

  return {
    reviews: Array.from(collectedReviews.values()),
    timedOut: stopAfterMs > 0 && Date.now() - startedAt >= stopAfterMs,
  };
}

async function expandAllReviewTexts(page) {
  for (let attempt = 0; attempt < 4; attempt += 1) {
    const clickedCount = await page.evaluate(() => {
      const normalize = value => String(value || "")
        .replace(/\s+/g, " ")
        .trim()
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLowerCase();

      let count = 0;
      const buttons = Array.from(document.querySelectorAll(".jftiEf button, .jftiEf [role='button']"));

      for (const button of buttons) {
        const text = normalize(`${button.getAttribute("aria-label") || ""} ${button.textContent || ""}`);
        if (!/ver mas|^mas$|more|read more/.test(text)) {
          continue;
        }

        try {
          button.click();
          count += 1;
        } catch {}
      }

      return count;
    });

    if (!clickedCount) {
      break;
    }

    await sleep(500);
  }
}

async function debugTruncatedCards(page) {
  const cards = await page.evaluate(() => {
    const clean = value => String(value || "").replace(/\s+/g, " ").trim();

    return Array.from(document.querySelectorAll(".jftiEf.fontBodyMedium, .jftiEf"))
      .filter(card => card.querySelector(".d4r55"))
      .map(card => {
        const author = clean(card.querySelector(".d4r55")?.textContent);
        const reviewNodes = Array.from(card.querySelectorAll(".MyEned, .wiI7pd"))
          .filter(element => !element.closest(".CDe7pd"))
          .map(element => ({
            className: element.className,
            text: clean(element.textContent),
            ariaLabel: clean(element.getAttribute("aria-label")),
            title: clean(element.getAttribute("title")),
          }))
          .filter(node => node.text || node.ariaLabel || node.title);
        const ownerNodes = Array.from(card.querySelectorAll(".CDe7pd .MyEned, .CDe7pd .wiI7pd"))
          .map(element => ({
            className: element.className,
            text: clean(element.textContent),
            ariaLabel: clean(element.getAttribute("aria-label")),
            title: clean(element.getAttribute("title")),
          }))
          .filter(node => node.text || node.ariaLabel || node.title);
        const buttons = Array.from(card.querySelectorAll("button, [role='button']"))
          .map(button => ({
            text: clean(button.textContent),
            ariaLabel: clean(button.getAttribute("aria-label")),
            title: clean(button.getAttribute("title")),
          }))
          .filter(node => node.text || node.ariaLabel || node.title);

        return { author, reviewNodes, ownerNodes, buttons };
      })
      .filter(card =>
        card.reviewNodes.some(node => /…$/.test(node.text)) ||
        card.ownerNodes.some(node => /…$/.test(node.text)),
      )
      .slice(0, 5);
  });

  if (!cards.length) {
    console.log("  Debug truncado: no se han encontrado tarjetas con puntos suspensivos.");
    return;
  }

  console.log(`  Debug truncado: ${JSON.stringify(cards, null, 2)}`);
}

async function extractPlaceSummary(page) {
  return page.evaluate(() => {
    const clean = value => String(value || "").replace(/\s+/g, " ").trim();
    const title =
      clean(document.querySelector("h1")?.textContent) ||
      clean(document.querySelector('main[aria-label]')?.getAttribute("aria-label")) ||
      clean(document.title.replace(/\s*-\s*Google Maps\s*$/i, ""));

    const addressButton = Array.from(document.querySelectorAll("button, a"))
      .find(element => /^Direccion:|^Dirección:/i.test((element.getAttribute("aria-label") || "").trim()));
    const address = clean((addressButton?.getAttribute("aria-label") || "").replace(/^Direccion:|^Dirección:/i, ""));

    return {
      google_place_title: title,
      google_address_visible: address,
      google_maps_url: location.href,
      google_reviews_url: location.href,
    };
  });
}

function getReviewKey(row) {
  return row.review_id || `${row.author}|${row.review_date}|${row.review_text}`;
}

function mergeReviews(reviewMap, rows) {
  for (const row of rows) {
    const key = getReviewKey(row);
    if (!key) {
      continue;
    }

    const existing = reviewMap.get(key);
    const rowSize = [
      row.author_meta,
      row.review_text,
      row.owner_response_text,
    ].join(" ").length;
    const existingSize = existing
      ? [
        existing.author_meta,
        existing.review_text,
        existing.owner_response_text,
      ].join(" ").length
      : -1;

    if (!existing || rowSize >= existingSize) {
      reviewMap.set(key, row);
    }
  }
}

function mergeStoreRows(existingRows, newRows) {
  if (!existingRows.length) {
    return newRows;
  }

  if (!newRows.length) {
    return existingRows;
  }

  const existingState = firstNonEmpty(existingRows[0].estado_extraccion);
  const newState = firstNonEmpty(newRows[0].estado_extraccion);

  if (newState !== "ok") {
    return existingRows.length ? existingRows : newRows;
  }

  if (existingState !== "ok") {
    return newRows;
  }

  const merged = new Map();
  mergeReviews(merged, existingRows);
  mergeReviews(merged, newRows);
  return Array.from(merged.values());
}

async function extractReviews(page) {
  const rows = await page.evaluate(() => {
    const clean = value => String(value || "").replace(/\s+/g, " ").trim();

    return Array.from(document.querySelectorAll(".jftiEf.fontBodyMedium, .jftiEf"))
      .filter(card => card.querySelector(".d4r55"))
      .map(card => {
        const getLongestText = elements => elements
          .map(element => clean(element?.textContent))
          .filter(Boolean)
          .sort((left, right) => right.length - left.length)[0] || "";

        const ratingLabel =
          card.querySelector(".kvMYJc")?.getAttribute("aria-label") ||
          card.querySelector('[aria-label*="estrella"]')?.getAttribute("aria-label") ||
          "";

        const ratingMatch = ratingLabel.match(/([\d.,]+)/);
        const reviewText = getLongestText(
          Array.from(card.querySelectorAll(".MyEned, .wiI7pd"))
            .filter(element => !element.closest(".CDe7pd")),
        );
        const ownerResponse = getLongestText(
          Array.from(card.querySelectorAll(".CDe7pd .MyEned, .CDe7pd .wiI7pd")),
        );

        return {
          review_id: clean(card.getAttribute("data-review-id")),
          author: clean(card.querySelector(".d4r55")?.textContent),
          author_meta: clean(card.querySelector(".RfnDt")?.textContent),
          rating: ratingMatch ? ratingMatch[1].replace(",", ".") : "",
          review_date: clean(card.querySelector(".rsqaWe")?.textContent),
          review_text: reviewText,
          owner_response_text: ownerResponse,
          has_owner_response: ownerResponse ? "true" : "false",
        };
      });
  });

  const seen = new Set();
  const uniqueRows = [];

  for (const row of rows) {
    const key = getReviewKey(row);
    if (!key || seen.has(key)) {
      continue;
    }

    seen.add(key);
    uniqueRows.push(row);
  }

  return uniqueRows;
}

function buildOutputRows(store, placeSummary, reviewTotals, reviews) {
  const fallbackAddress = [
    firstNonEmpty(store.direccion, store.address),
    firstNonEmpty(store.codigo_postal, store.postal_code),
    firstNonEmpty(store.localidad, store.ciudad, store.ciudad_original),
  ]
    .filter(Boolean)
    .join(", ");
  const base = {
    tienda: placeSummary.google_place_title || firstNonEmpty(store.nombre, store.store_name),
    direccion_tienda: placeSummary.google_address_visible || fallbackAddress,
    localidad_tienda: firstNonEmpty(store.localidad, store.ciudad, store.ciudad_original),
    provincia_tienda: firstNonEmpty(store.provincia_normalizada, store.provincia, store.provincia_original),
    total_reviews: String(reviewTotals.totalReviews || 0),
    google_average_rating: reviewTotals.averageRating || "",
    estado_extraccion: "ok",
    error_extraccion: "",
  };

  if (!reviews.length) {
    return [{
      ...base,
      estado_extraccion: "no_reviews",
      author: "",
      author_meta: "",
      author_has_more_reviews: "",
      rating: "",
      review_date: "",
      review_text: "",
      owner_response_text: "",
      has_owner_response: "",
    }];
  }

  return reviews.map(review => ({
    ...base,
    author: review.author,
    author_meta: simplifyAuthorMeta(review.author_meta),
    author_has_more_reviews: hasMoreReviews(review.author_meta),
    rating: review.rating,
    review_date: review.review_date,
    review_text: review.review_text,
    owner_response_text: review.owner_response_text,
    has_owner_response: review.has_owner_response,
  }));
}

async function scrapeOneStore(page, store) {
  await openStorePlace(page, store);

  const pageState = await page.evaluate(() => {
    const text = document.body?.innerText || "";
    const normalized = text
      .replace(/\s+/g, " ")
      .trim()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();

    return {
      url: location.href,
      hasMoreReviews: normalized.includes("mas resenas"),
      hasLimitedView: normalized.includes("vista limitada"),
      hasReviewCards: !!document.querySelector(".jftiEf.fontBodyMedium, .jftiEf"),
      snippet: text.slice(0, 1200),
    };
  });

  console.log(`  Estado pagina: more_reviews=${pageState.hasMoreReviews} limited=${pageState.hasLimitedView} cards=${pageState.hasReviewCards}`);

  let reviewUrl = await openDirectReviewsPage(page, pageState.url);
  if (!reviewUrl) {
    const opened = await clickMoreReviews(page);
    if (!opened) {
      throw new Error(`No se ha encontrado el acceso a la vista completa de reseñas. URL actual: ${pageState.url}`);
    }
    reviewUrl = page.url();
  }

  const reviewsState = await page.evaluate(() => {
    const text = document.body?.innerText || "";
    const normalized = text
      .replace(/\s+/g, " ")
      .trim()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();

    return {
      url: location.href,
      limited: normalized.includes("vista limitada"),
      cards: Array.from(document.querySelectorAll(".jftiEf.fontBodyMedium, .jftiEf")).filter(card => card.querySelector(".d4r55")).length,
    };
  });

  console.log(`  Vista reseñas: limited=${reviewsState.limited} cards=${reviewsState.cards}`);
  if (reviewsState.limited) {
    throw new Error(`La vista directa de reseñas no ha cargado correctamente. URL actual: ${reviewsState.url}`);
  }

  if (CONFIG.reviewSort) {
    const sortApplied = await setReviewSort(page);
    console.log(`  Orden reseñas: ${CONFIG.reviewSort} (${sortApplied ? "aplicado" : "no aplicado"})`);
  }

  const placeSummary = await extractPlaceSummary(page);
  if (!isAllowedPlaceTitle(placeSummary.google_place_title)) {
    throw new Error(`La ficha encontrada no pertenece a una marca permitida: ${placeSummary.google_place_title}`);
  }

  const reviewTotals = await getReviewTotals(page);

  console.log(`  URL reseñas: ${placeSummary.google_reviews_url}`);
  console.log(`  Total detectado antes del scroll: ${reviewTotals.totalReviews || 0} reseñas`);

  const scrollResult = await scrollAllReviews(page, reviewTotals.totalReviews, CONFIG.storeTimeoutMs);
  const reviews = scrollResult.reviews;
  if (CONFIG.debugReviewText) {
    await debugTruncatedCards(page);
  }
  if (!reviewTotals.totalReviews && reviews.length) {
    reviewTotals.totalReviews = reviews.length;
  }

  console.log(`  Reseñas extraídas: ${reviews.length}`);
  if (scrollResult.timedOut) {
    console.log("  Aviso: tiempo de captura agotado; se guarda el parcial para fusionarlo en pasadas siguientes.");
  }
  if (reviewTotals.totalReviews && reviews.length < reviewTotals.totalReviews) {
    const missingReviews = reviewTotals.totalReviews - reviews.length;
    console.log(`  Aviso: faltan ${missingReviews} reseñas respecto al total visible de Google.`);
  }
  return buildOutputRows(store, placeSummary, reviewTotals, reviews);
}

async function launchStoreSession() {
  const browser = await chromium.launch({
    channel: CONFIG.browserChannel,
    headless: CONFIG.headless,
    slowMo: CONFIG.slowMo,
    args: ["--disable-blink-features=AutomationControlled"],
  });

  const context = await browser.newContext({
    locale: "es-ES",
    viewport: { width: 1440, height: 1080 },
  });

  await context.addInitScript(() => {
    Object.defineProperty(navigator, "webdriver", {
      get: () => false,
    });
  });

  const page = await context.newPage();
  return { browser, context, page };
}

async function main() {
  const stores = loadStores();

  if (!stores.length) {
    console.log("No hay tiendas para procesar con la configuracion actual.");
    return;
  }

  console.log(`Entrada: ${path.resolve(CONFIG.inputCsv)}`);
  console.log(`Salida: ${path.resolve(CONFIG.outputCsv)}`);
  console.log(`Tiendas seleccionadas: ${stores.length}`);
  console.log(`Canal navegador: ${CONFIG.browserChannel}`);
  console.log(`Resume: ${CONFIG.resume ? "on" : "off"}`);

  let allRows = [];
  if (CONFIG.resume && fs.existsSync(path.resolve(CONFIG.outputCsv))) {
    allRows = readInputRows(CONFIG.outputCsv);
    console.log(`Filas previas cargadas: ${allRows.length}`);
  }

  for (let index = 0; index < stores.length; index += 1) {
    const store = stores[index];
    const label = [
      firstNonEmpty(store.nombre, store.store_name),
      firstNonEmpty(store.direccion, store.address),
      firstNonEmpty(store.localidad, store.ciudad, store.ciudad_original),
    ]
      .filter(Boolean)
      .join(" | ");

    console.log(`\n[${index + 1}/${stores.length}] ${label}`);

    const existingRowsForStore = allRows.filter(row => rowMatchesStore(row, store));
    if (existingRowsForStore.length && isCompletedStoreRows(existingRowsForStore)) {
      console.log(`  Saltando: la tienda ya estaba completada en ${path.basename(CONFIG.outputCsv)}.`);
      continue;
    }

    if (existingRowsForStore.length) {
      console.log(`  Reintentando tienda incompleta: se conservan ${existingRowsForStore.length} filas previas para fusionarlas.`);
    }

    let browser;
    let context;

    try {
      const session = await launchStoreSession();
      browser = session.browser;
      context = session.context;

      const rows = await scrapeOneStore(session.page, store);
      const mergedRows = mergeStoreRows(existingRowsForStore, rows);
      allRows = allRows.filter(row => !rowMatchesStore(row, store));
      allRows.push(...mergedRows);
    } catch (error) {
      if (!existingRowsForStore.length) {
        allRows.push({
          tienda: firstNonEmpty(store.nombre, store.store_name),
          direccion_tienda: [
            firstNonEmpty(store.direccion, store.address),
            firstNonEmpty(store.codigo_postal, store.postal_code),
            firstNonEmpty(store.localidad, store.ciudad, store.ciudad_original),
          ].filter(Boolean).join(", "),
          localidad_tienda: firstNonEmpty(store.localidad, store.ciudad, store.ciudad_original),
          provincia_tienda: firstNonEmpty(store.provincia_normalizada, store.provincia, store.provincia_original),
          total_reviews: "",
          google_average_rating: "",
          estado_extraccion: "error",
          error_extraccion: error.message,
          author: "",
          author_meta: "",
          author_has_more_reviews: "",
          rating: "",
          review_date: "",
          review_text: "",
          owner_response_text: "",
          has_owner_response: "",
        });
      }

      console.error(`  Error: ${error.message}`);
    } finally {
      await context?.close().catch(() => {});
      await browser?.close().catch(() => {});
      writeCsvRows(CONFIG.outputCsv, allRows);
      await sleep(500);
    }
  }

  writeCsvRows(CONFIG.outputCsv, allRows);
}

main().catch(error => {
  console.error("Fallo fatal:", error);
  process.exitCode = 1;
});
