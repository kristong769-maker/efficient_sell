"use strict";

const elements = Object.fromEntries(
  [
    "statusDot", "statusText", "logoutButton", "loginPanel", "loginTitle", "loginHint", "workspace", "loginButton",
    "category", "itemName", "matchMode", "categoryHint", "scanButton", "lowestButton",
    "highestButton", "previewPanel", "liveInventory", "matchCount", "contextCount",
    "assetCount", "warningBox", "itemGroups", "quantity", "allButton", "price",
    "marketReference", "referenceName", "referenceLowest", "referenceHighest",
    "referenceTime", "refreshReference", "referenceHint",
    "priceMode", "currencyCode", "quote", "confirmCheck", "sellButton", "progressPanel",
    "progressText", "progressNumbers", "progressBar", "resultSummary", "resultList", "toast",
    "quoteExpiry", "rescanButton", "resultFilter", "copyResultsButton", "scanStatus", "scanStatusText",
    "themeButton", "sellButtonLabel", "openDelist", "delistPanel", "refreshDelist",
    "delistQuery", "delistQuantity", "delistStatus", "delistItems", "delistSelected", "delistAll", "delistResults"
  ].map((id) => [id, document.getElementById(id)])
);

const categoryHints = {
  all: "扫描库存中的全部可售商品；此分类无需搜索。",
  weapon_case: "仅识别 CS2 武器箱；可留空扫描全部，或输入关键词缩小范围。",
  key: "识别库存中的可售钥匙；可留空扫描全部，或输入关键词缩小范围。",
  trading_card: "识别全部可售集换式卡牌；可按卡牌名关键词搜索。",
  specific: "请输入商品名称；建议使用精确匹配，避免误售相似商品。"
};

const themeKey = "steam-quick-sell-theme";

function applyTheme(mode) {
  const dark = mode === "dark";
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  elements.themeButton.textContent = dark ? "切换浅色" : "切换深色";
  elements.themeButton.setAttribute("aria-pressed", String(dark));
}

try {
  applyTheme(localStorage.getItem(themeKey));
} catch {
  applyTheme("light");
}

elements.themeButton.addEventListener("click", () => {
  const mode = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  applyTheme(mode);
  try {
    localStorage.setItem(themeKey, mode);
  } catch {
    // The theme still applies if browser storage is unavailable.
  }
});

let appToken = "";
let currentPreview = null;
let currency = null;
let quoteTimer = null;
let quoteRevision = 0;
let quoteReady = false;
let estimatedReceive = null;
let previewDeadline = null;
let scanBusy = false;
let saleBusy = false;
let delistBusy = false;
let delistSnapshot = null;
let loginPoll = null;
let statusTimer;
let statusRequest;
let steamClientMode = false;
let steamAccount = null;
let lastScanPayload = null;
let automaticPriceMode = null;
let referenceIndex = null;
let referenceTimer;
let referenceRequest;
let renderedResults = [];
let lastJob = null;

function show(element, visible = true) {
  element.classList.toggle("hidden", !visible);
}

function revealSection(section) {
  const { top } = section.getBoundingClientRect();
  if (top < 0 || top + 56 > window.innerHeight) {
    section.scrollIntoView({ block: "start" });
  }
}

function toast(message, milliseconds = 4500) {
  elements.toast.textContent = message;
  show(elements.toast);
  window.clearTimeout(toast.timer);
  toast.timer = window.setTimeout(() => show(elements.toast, false), milliseconds);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.method && options.method !== "GET" ? { "X-App-Token": appToken } : {}),
      ...(options.headers || {})
    }
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.error || `请求失败（${response.status}）`);
    error.status = response.status;
    throw error;
  }
  return data;
}

function refreshStatus() {
  statusRequest ??= updateStatus().finally(() => {
    statusRequest = null;
    if (steamClientMode) scheduleStatusCheck();
  });
  return statusRequest;
}

function scheduleStatusCheck() {
  window.clearTimeout(statusTimer);
  statusTimer = window.setTimeout(() => {
    if (scanBusy || saleBusy || delistBusy) scheduleStatusCheck();
    else refreshStatus().catch(() => {});
  }, steamAccount ? 12_000 : 3_000);
}

async function updateStatus() {
  const status = await api("/api/status", { signal: AbortSignal.timeout(12_000) });
  steamClientMode = status.mode === "steam_client";
  const stateText = {
    steam_stopped: "未检测到 Steam",
    client_unavailable: "Steam 本地连接不可用",
    awaiting_login: "等待 Steam 登录",
    awaiting_community: "等待 Steam 社区会话"
  }[status.state] || "未登录 Steam";
  if (steamClientMode) {
    if (scanBusy || saleBusy || delistBusy) return status.loggedIn;
    const account = status.account || null;
    if (steamAccount && steamAccount !== account) {
      currentPreview = null;
      clearReference();
      delistSnapshot = null;
      show(elements.previewPanel, false);
      show(elements.delistPanel, false);
      invalidateConfirmation();
    }
    steamAccount = account;
    elements.loginTitle.textContent = stateText;
    elements.loginHint.textContent = status.hint || "请在桌面 Steam 中登录。";
    elements.loginButton.textContent = "重新检测";
  }
  elements.statusDot.className = `dot ${status.loggedIn ? "online" : steamClientMode && status.state !== "steam_stopped" ? "" : "offline"}`;
  elements.statusText.textContent = status.loggedIn
    ? steamClientMode ? "Steam 已连接" : `已登录 · ${status.steamId}`
    : stateText;
  show(elements.logoutButton, status.loggedIn && !steamClientMode);
  show(elements.loginPanel, !status.loggedIn);
  show(elements.workspace, status.loggedIn);
  currency = status.currency;
  elements.currencyCode.textContent = currency ? `(${currency.code})` : "";
  if (status.warning) toast(status.warning, 7000);
  return status.loggedIn;
}

function updateCategoryControls(resetMode = false) {
  const searchable = elements.category.value !== "all";
  elements.itemName.disabled = !searchable;
  elements.itemName.placeholder = searchable ? "输入名称或关键词" : "此分类无需搜索";
  elements.matchMode.disabled = !searchable;
  if (resetMode) {
    elements.matchMode.value = elements.category.value === "specific"
      ? "exact"
      : "contains";
  }
  elements.categoryHint.textContent = categoryHints[elements.category.value] || "";
}

function setScanBusy(busy, activeMode = null, refreshing = false) {
  scanBusy = busy;
  updateDelistControls();
  elements.rescanButton.disabled = busy || !lastScanPayload;
  elements.category.disabled = busy;
  elements.itemName.disabled = busy;
  elements.matchMode.disabled = busy;
  for (const button of [elements.scanButton, elements.lowestButton, elements.highestButton]) {
    button.disabled = busy;
  }
  if (busy) {
    const scanMessages = {
      lowest: "正在扫描库存并读取市场底价…",
      highest_buy: "正在扫描库存并读取最高求购价…"
    };
    elements.scanStatusText.textContent = refreshing
      ? "任务结束，正在更新可上架库存…"
      : scanMessages[activeMode] || "正在扫描可售库存…";
  } else {
    updateCategoryControls();
  }
  show(elements.scanStatus, busy);
}

function setBusy(button, busy, busyText) {
  const label = button === elements.sellButton ? elements.sellButtonLabel : button;
  if (busy) {
    button.dataset.normalText = label.textContent;
    label.textContent = busyText;
    button.disabled = true;
  } else {
    label.textContent = button.dataset.normalText || label.textContent;
    button.disabled = false;
  }
}

function setPriceModeOptions(marketPriceMode) {
  elements.priceMode.replaceChildren();
  const options = marketPriceMode === "highest_buy"
    ? [["market_highest_buy", "最高求购价（优先立即成交）"]]
    : marketPriceMode === "lowest"
      ? [["market_lowest", "市场最低在售价"]]
      : [["buyer", "买家支付总价"], ["receive", "卖家实收金额"]];
  for (const [value, label] of options) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = label;
    elements.priceMode.append(option);
  }
  elements.priceMode.disabled = Boolean(marketPriceMode);
  elements.price.disabled = Boolean(marketPriceMode);
  if (marketPriceMode) elements.price.value = "";
}

function clearReference() {
  window.clearTimeout(referenceTimer);
  referenceRequest?.abort();
  referenceRequest = null;
  referenceIndex = null;
  show(elements.marketReference, false);
  show(elements.referenceHint, false);
}

function selectReference(index, refresh = false) {
  const preview = currentPreview;
  if (!preview || automaticPriceMode || quoteExpired() || !preview.groups[index]) return;
  if (!refresh && referenceIndex === index) return;
  const rows = elements.itemGroups.children;
  rows[referenceIndex]?.setAttribute("aria-pressed", "false");
  clearReference();
  referenceIndex = index;
  rows[index].setAttribute("aria-pressed", "true");
  const name = preview.groups[index].name;
  elements.referenceName.textContent = `${index + 1}. ${name}`;
  elements.referenceName.title = name;
  elements.referenceLowest.textContent = "—";
  elements.referenceHighest.textContent = "—";
  elements.referenceTime.textContent = "正在读取行情…";
  elements.refreshReference.disabled = true;
  show(elements.marketReference);
  show(elements.referenceHint, preview.groups.length > 1);
  const request = new AbortController();
  referenceRequest = request;
  referenceTimer = window.setTimeout(async () => {
    const result = await api("/api/market/reference", {
      method: "POST",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(20_000)]),
      body: JSON.stringify({ previewId: preview.previewId, groupIndex: index, refresh })
    }).catch((error) => ({ error: error.status ? error.message : "行情连接失败，请重试" }));
    if (request.signal.aborted || preview !== currentPreview || quoteExpired()) return;
    elements.referenceLowest.textContent = result?.lowest || "读取失败";
    elements.referenceHighest.textContent = result?.highest || "读取失败";
    elements.referenceTime.textContent = result.lowest || result.highest
      ? new Date(result.asOf).toLocaleTimeString("zh-CN", { hour12: false }) + " 更新"
      : result.error || "行情暂不可用";
    if (result?.currency) elements.currencyCode.textContent = `(${result.currency.code})`;
    elements.refreshReference.disabled = false;
  }, refresh ? 0 : 180);
}

function renderGroups(groups, marketPriceMode) {
  clearReference();
  elements.itemGroups.replaceChildren();
  for (const [index, group] of groups.entries()) {
    const row = document.createElement(marketPriceMode ? "div" : "button");
    row.className = "item-row";
    if (!marketPriceMode) {
      row.type = "button";
      row.setAttribute("aria-pressed", "false");
      row.addEventListener("click", () => selectReference(index));
    }
    const image = group.iconUrl
      ? Object.assign(document.createElement("img"), { src: group.iconUrl, alt: "" })
      : Object.assign(document.createElement("div"), { className: "item-placeholder" });
    const info = document.createElement("div");
    const name = document.createElement("strong");
    name.textContent = group.name;
    const app = document.createElement("small");
    app.textContent = `${group.appName} · App ${group.appId}`;
    info.append(name, app);
    const facts = document.createElement("div");
    facts.className = "item-facts";
    if (marketPriceMode) {
      const price = document.createElement("span");
      price.className = "item-market-price";
      price.textContent = group.marketPriceFormatted || "暂无价格";
      facts.append(price);
    }
    const count = document.createElement("span");
    count.className = "item-count";
    count.textContent = `× ${group.count}`;
    facts.append(count);
    row.append(image, info, facts);
    elements.itemGroups.append(row);
  }
  elements.itemGroups.scrollTop = 0;
  if (!marketPriceMode && groups.length) selectReference(0);
}

function renderPreview(preview, refreshed = false) {
  currentPreview = preview;
  if (preview.currency) {
    currency = preview.currency;
    elements.currencyCode.textContent = "(" + currency.code + ")";
  }
  const serverTime = preview.serverTime ?? Date.now();
  previewDeadline = preview.expiresAt == null
    ? null
    : performance.now() + preview.expiresAt - serverTime;
  automaticPriceMode = preview.marketPriceMode || null;
  elements.matchCount.textContent = preview.usableCount;
  elements.contextCount.textContent = preview.scannedContexts;
  elements.assetCount.textContent = preview.scannedAssets;
  elements.quantity.max = Math.max(1, preview.usableCount);
  elements.quantity.value = preview.usableCount || 1;
  elements.allButton.disabled = !preview.usableCount;
  renderGroups(preview.groups, automaticPriceMode);
  setPriceModeOptions(automaticPriceMode);

  const warnings = [];
  if (preview.truncated) warnings.push(`匹配数量较多，本次最多处理 ${preview.usableCount} 件。`);
  if (preview.demandLimited) warnings.push("部分库存超过当前最高价求购数量，已按可立即成交数量保留。");
  if (preview.errors.length) warnings.push(`部分库存读取失败：${preview.errors.join("；")}`);
  if (preview.priceErrors.length) warnings.push(`部分商品没有取得有效市场价格：${preview.priceErrors.join("；")}`);
  if (!preview.totalFound) warnings.push(`没有找到可出售的${preview.categoryName || "商品"}。`);
  elements.warningBox.textContent = warnings.join(" ");
  show(elements.warningBox, warnings.length > 0);

  const now = new Date().toLocaleTimeString("zh-CN", { hour12: false });
  elements.liveInventory.textContent = refreshed
    ? `已更新 ${now} · 实时可上架 ${preview.usableCount} 件`
    : `库存快照 ${now} · 可上架 ${preview.usableCount} 件`;
  elements.confirmCheck.checked = false;
  elements.sellButtonLabel.textContent = "一键出售";
  refreshExpiry();
  scheduleQuote();
  show(elements.previewPanel);
}

async function scan(marketPriceMode = null, previousPayload = null) {
  if (scanBusy || saleBusy || delistBusy) return;
  const category = elements.category.value;
  const name = elements.itemName.value.trim();
  if (!previousPayload && category === "specific" && !name) {
    toast("请先输入要出售的商品名称");
    elements.itemName.focus();
    return;
  }
  const payload = previousPayload || {
    category,
    name: category === "all" ? "" : name,
    mode: elements.matchMode.value
  };
  if (previousPayload) {
    elements.category.value = payload.category;
    elements.itemName.value = payload.name;
    elements.matchMode.value = payload.mode;
    updateCategoryControls();
  }
  if (marketPriceMode) payload.marketPriceMode = marketPriceMode;
  lastScanPayload = payload;
  setScanBusy(true, payload.marketPriceMode);
  currentPreview = null;
  elements.allButton.disabled = true;
  refreshExpiry();
  invalidateConfirmation();
  show(elements.warningBox, false);
  elements.liveInventory.textContent = "正在更新库存…";
  try {
    const preview = await api("/api/preview", {
      method: "POST",
      body: JSON.stringify(payload)
    });
    renderPreview(preview);
    revealSection(elements.previewPanel);
  } catch (error) {
    elements.liveInventory.textContent = "扫描失败 · 请重新扫描";
    toast(error.message, 7000);
  } finally {
    setScanBusy(false);
    validateSellButton();
  }
}

function quoteExpired() {
  return previewDeadline !== null && performance.now() >= previewDeadline;
}

function refreshExpiry() {
  const label = elements.quoteExpiry;
  if (!currentPreview || previewDeadline === null) {
    if (!currentPreview && referenceIndex !== null) clearReference();
    label.textContent = "";
    return;
  }
  const remaining = Math.max(0, Math.ceil((previewDeadline - performance.now()) / 1000));
  label.classList.toggle("expiring", remaining <= 10);
  if (!remaining) {
    if (referenceIndex !== null) clearReference();
    if (label.textContent !== "报价已过期，请重新扫描") {
      label.textContent = "报价已过期，请重新扫描";
      invalidateConfirmation();
    }
    return;
  }
  const minutes = String(Math.floor(remaining / 60)).padStart(2, "0");
  const seconds = String(remaining % 60).padStart(2, "0");
  label.textContent = `${automaticPriceMode ? "市场报价" : "库存预览"} · 剩余 ${minutes}:${seconds}`;
}

function saleQuantity() {
  const quantity = Number(elements.quantity.value);
  return Number.isInteger(quantity) && quantity >= 1 && quantity <= currentPreview?.usableCount
    ? quantity
    : null;
}

function selectedPriceMode() {
  return automaticPriceMode ? `market_${automaticPriceMode}` : elements.priceMode.value;
}

async function updateQuote(revision, payload) {
  try {
    const result = await api("/api/quote", {
      method: "POST",
      body: JSON.stringify(payload)
    });
    if (revision !== quoteRevision || quoteExpired()) return;
    if (result.currency) {
      currency = result.currency;
      elements.currencyCode.textContent = "(" + currency.code + ")";
    }
    quoteReady = true;
    estimatedReceive = result.sellerTotal;
    elements.quote.textContent =
      `${result.quantity} 件预计总实收 ${result.sellerTotal} · 买家合计 ${result.buyerTotal}\n`
      + `每件实收 ${result.sellerReceives} · 手续费 ${result.fees}`
      + (result.quantity < currentPreview.usableCount ? "\n部分出售时按上方库存顺序选取。" : "");
    validateSellButton();
  } catch (error) {
    if (revision === quoteRevision && !quoteExpired()) elements.quote.textContent = error.message;
  }
}

function scheduleQuote() {
  window.clearTimeout(quoteTimer);
  const revision = ++quoteRevision;
  quoteReady = false;
  estimatedReceive = null;
  validateSellButton();
  const quantity = saleQuantity();
  if (!currentPreview || !currentPreview.usableCount) {
    elements.quote.textContent = currentPreview ? "当前没有可出售的物品" : "扫描后显示金额预估";
  } else if (quoteExpired()) {
    elements.quote.textContent = "请重新扫描以更新报价";
  } else if (quantity === null) {
    elements.quote.textContent = `请输入 1 到 ${currentPreview.usableCount} 件`;
  } else if (!automaticPriceMode && !elements.price.value.trim()) {
    elements.quote.textContent = "输入价格后显示手续费和总实收";
  } else {
    elements.quote.textContent = "正在计算预计实收…";
    const payload = {
      previewId: currentPreview.previewId,
      quantity,
      price: elements.price.value,
      priceMode: selectedPriceMode()
    };
    quoteTimer = window.setTimeout(() => updateQuote(revision, payload), 250);
  }
}

function invalidateConfirmation() {
  elements.confirmCheck.checked = false;
  scheduleQuote();
}

function validateSellButton() {
  elements.sellButton.disabled = !(currentPreview && !scanBusy && !saleBusy && !delistBusy
    && !quoteExpired() && elements.confirmCheck.checked && quoteReady && saleQuantity() !== null);
}

async function sell() {
  if (elements.sellButton.disabled) return;
  const quantity = Number(elements.quantity.value);
  if (
    !Number.isInteger(quantity)
    || quantity < 1
    || quantity > currentPreview.usableCount
  ) {
    toast(`出售数量必须在 1 到 ${currentPreview.usableCount} 之间`);
    return;
  }
  const priceDescription = automaticPriceMode === "highest_buy"
    ? "最高求购价"
    : automaticPriceMode === "lowest"
      ? "市场最低在售价"
      : "自定义价格";
  const customWarning = !automaticPriceMode && currentPreview.groups.length > 1
    ? "\n\n匹配到的不同商品都会使用当前输入的同一价格。"
    : "";
  if (!window.confirm(
    `确认以${priceDescription}出售 ${quantity} 件商品吗？\n预计总实收 ${estimatedReceive}${customWarning}`
  )) return;
  if (quoteExpired()) {
    refreshExpiry();
    return;
  }
  saleBusy = true;
  updateDelistControls();
  elements.rescanButton.disabled = true;
  elements.logoutButton.disabled = true;
  elements.category.disabled = true;
  elements.itemName.disabled = true;
  elements.matchMode.disabled = true;
  elements.scanButton.disabled = true;
  elements.lowestButton.disabled = true;
  elements.highestButton.disabled = true;
  setBusy(elements.sellButton, true, "正在创建任务…");
  try {
    const job = await api("/api/sell", {
      method: "POST",
      body: JSON.stringify({
        previewId: currentPreview.previewId,
        confirmToken: currentPreview.confirmToken,
        quantity,
        price: elements.price.value,
        priceMode: selectedPriceMode()
      })
    });
    currentPreview = null;
    delistSnapshot = null;
    renderDelistListings();
    elements.delistStatus.textContent = "上架任务已开始，请稍后刷新在售挂单";
    elements.allButton.disabled = true;
    refreshExpiry();
    invalidateConfirmation();
    elements.resultFilter.value = "all";
    renderedResults = [];
    elements.resultList.replaceChildren();
    show(elements.progressPanel);
    renderJob(job);
    revealSection(elements.progressPanel);
    await monitorJob(job.id);
  } catch (error) {
    toast(error.message, 7000);
  } finally {
    saleBusy = false;
    elements.logoutButton.disabled = false;
    setScanBusy(false);
    setBusy(elements.sellButton, false);
    elements.sellButtonLabel.textContent = "一键出售";
    validateSellButton();
    updateDelistControls();
  }
}

function matchingListings() {
  const normalize = (value) => String(value ?? "").normalize("NFKC").trim().toLocaleLowerCase();
  const query = normalize(elements.delistQuery.value);
  return (delistSnapshot?.listings || []).filter((listing) => (
    !query || [listing.name, listing.market_name, listing.market_hash_name].some((name) => normalize(name).includes(query))
  ));
}

function listingUnits(listings) {
  return listings.reduce((sum, listing) => sum + listing.amount, 0);
}

function updateDelistControls() {
  const blocked = scanBusy || saleBusy || delistBusy;
  const available = listingUnits(matchingListings());
  const quantity = Number(elements.delistQuantity.value);
  elements.openDelist.disabled = blocked;
  elements.refreshDelist.disabled = blocked;
  elements.delistQuery.disabled = delistBusy;
  elements.delistQuantity.disabled = delistBusy;
  elements.delistQuantity.max = Math.max(1, available);
  elements.delistSelected.disabled = blocked || !Number.isInteger(quantity) || quantity < 1 || quantity > available;
  elements.delistAll.disabled = blocked || !delistSnapshot?.listings.length;
}

function renderDelistListings() {
  const matching = matchingListings();
  const list = elements.delistItems;
  const rows = document.createDocumentFragment();
  for (const listing of matching) {
    const row = document.createElement("div");
    row.className = "result-line";
    const name = document.createElement("span");
    name.textContent = listing.name;
    const count = document.createElement("span");
    count.textContent = "× " + listing.amount;
    row.append(name, count);
    rows.append(row);
  }
  list.replaceChildren(rows);
  list.scrollTop = 0;
  if (delistSnapshot) {
    elements.delistStatus.textContent = "匹配 " + listingUnits(matching) + " 件 · 全部在售 "
      + listingUnits(delistSnapshot.listings) + " 件";
  }
  updateDelistControls();
}

function setDelistBusy(busy) {
  delistBusy = busy;
  elements.logoutButton.disabled = busy;
  for (const button of [elements.scanButton, elements.lowestButton, elements.highestButton]) {
    button.disabled = busy;
  }
  elements.rescanButton.disabled = busy || !lastScanPayload;
  validateSellButton();
  updateDelistControls();
}

async function loadDelistListings() {
  if (scanBusy || saleBusy || delistBusy) return;
  show(elements.delistPanel);
  revealSection(elements.delistPanel);
  setDelistBusy(true);
  delistSnapshot = null;
  renderDelistListings();
  elements.delistStatus.textContent = "正在读取在售挂单…";
  try {
    delistSnapshot = await api("/api/market/listings", { method: "POST", body: "{}" });
    renderDelistListings();
  } catch (error) {
    elements.delistStatus.textContent = "读取挂单失败：" + error.message;
  } finally {
    setDelistBusy(false);
  }
}

async function delist(scope) {
  if ((scope === "all" ? elements.delistAll : elements.delistSelected).disabled) return;
  const quantity = scope === "all" ? listingUnits(delistSnapshot.listings) : Number(elements.delistQuantity.value);
  const query = elements.delistQuery.value.trim();
  const target = scope === "all" ? "全部在售挂单，不受关键词影响"
    : query ? "关键词「" + query + "」匹配的挂单" : "当前列表中的挂单";
  if (!window.confirm("确认下架 " + quantity + " 件物品吗？\n范围：" + target + "\n下架按整条挂单执行。")) return;
  setDelistBusy(true);
  let accepted = false;
  elements.delistStatus.textContent = "正在创建下架任务…";
  show(elements.delistResults, false);
  try {
    let job = await api("/api/delist", {
      method: "POST", body: JSON.stringify({ snapshotId: delistSnapshot.id, scope, query, quantity })
    });
    accepted = true;
    delistSnapshot = null;
    currentPreview = null;
    elements.liveInventory.textContent = "库存已变动，请重新扫描";
    refreshExpiry();
    invalidateConfirmation();
    const id = job.id;
    let nextPoll = 0;
    while (job.state !== "finished") {
      if (nextPoll) await new Promise((resolve) => window.setTimeout(resolve, nextPoll));
      try {
        job = await api("/api/jobs/" + id, { signal: AbortSignal.timeout(10_000) });
        elements.delistStatus.textContent = job.statusText + " · " + job.completed + " / " + job.total + " 件";
        nextPoll = 900;
      } catch (error) {
        if (error.status === 404) throw error;
        elements.delistStatus.textContent = "暂时无法读取进度，正在重试…";
        nextPoll = 1500;
      }
    }
    delistSnapshot = job.snapshot || null;
    renderDelistListings();
    const summary = "已下架 " + job.succeeded + " 件 · 失败 " + job.failed
      + " 件 · 待核实 " + job.uncertain + " 件 · 跳过 " + job.skipped + " 件";
    elements.delistStatus.textContent = summary + (delistSnapshot
      ? " · 剩余在售 " + listingUnits(delistSnapshot.listings) + " 件"
      : " · 请刷新挂单")
      + (job.fatalError ? " · " + job.fatalError : job.refreshError ? " · " + job.refreshError : "");
    const rows = job.results.map((result) => {
      const row = document.createElement("div");
      row.className = "result-line";
      row.textContent = result.name + " × " + result.amount + " · " + result.message;
      return row;
    });
    elements.delistResults.replaceChildren(...rows);
    show(elements.delistResults, rows.length > 0);
  } catch (error) {
    if (accepted) renderDelistListings();
    elements.delistStatus.textContent = error.message;
  } finally {
    setDelistBusy(false);
  }
}

function renderJob(job) {
  lastJob = job;
  const percent = job.total ? Math.round(job.completed / job.total * 100) : 0;
  elements.progressText.textContent = job.preflightFailed
    ? "任务未开始"
    : job.statusText || (job.state === "finished" ? "任务完成" : "正在逐件上架…");
  elements.progressNumbers.textContent = `${job.completed} / ${job.total}`;
  elements.progressBar.style.width = `${percent}%`;
  elements.resultSummary.textContent = job.preflightFailed
    ? job.fatalError || "后台校验未通过，请重新扫描后再试。"
    : (
      `已接受 ${job.succeeded} 件 · 失败 ${job.failed} 件`
      + ` · 待核实 ${job.uncertain || 0} 件`
      + ` · 临时重试 ${job.transientRetries || 0} 次`
      + ` · 每件买家支付 ${job.buyerPaysFormatted}`
      + ` · 预计实收 ${job.sellerReceivesFormatted}`
    );
  if (job.verifiedSucceeded > 0 && !job.preflightFailed) {
    elements.resultSummary.textContent +=
      ` · 核验确认成功 ${job.verifiedSucceeded} 件`;
  }
  renderResults();
  if (job.state === "finished" && job.needsConfirmation > 0) {
    elements.resultSummary.textContent +=
      ` · 有 ${job.needsConfirmation} 件需要在 Steam 手机令牌或邮箱中确认`;
  }
  if (job.fatalError && !job.preflightFailed) {
    elements.resultSummary.textContent += ` · ${job.fatalError}`;
  }
}

function filteredResults() {
  return (lastJob?.results || []).filter((result) => {
    if (elements.resultFilter.value === "attention") return !result.ok;
    if (elements.resultFilter.value === "confirmation") return result.needsConfirmation;
    return true;
  });
}

function renderResults() {
  // The API returns results oldest first; reuse unchanged rows across polls.
  const previousRows = new Map();
  for (const { key, row } of renderedResults) {
    if (!previousRows.has(key)) previousRows.set(key, []);
    previousRows.get(key).push(row);
  }
  const nextRows = filteredResults().reverse().map((result) => {
    const key = JSON.stringify([
      result.assetId, result.name, result.amount, result.message, result.ok,
      result.needsConfirmation, result.uncertain
    ]);
    const existingRow = previousRows.get(key)?.shift();
    if (existingRow) return { key, row: existingRow };
    const line = document.createElement("div");
    line.className = "result-line";
    const name = document.createElement("span");
    name.textContent = result.amount > 1 ? `${result.name} × ${result.amount}` : result.name;
    const status = document.createElement("span");
    status.className = result.uncertain || result.needsConfirmation ? "pending" : result.ok ? "ok" : "bad";
    status.textContent = result.message;
    line.append(name, status);
    return { key, row: line };
  });
  if (
    nextRows.length === renderedResults.length
    && nextRows.every(({ row }, index) => row === renderedResults[index].row)
  ) return;

  const list = elements.resultList;
  const previousScroll = list.scrollTop;
  const top = list.getBoundingClientRect().top;
  const survivingRows = new Set(nextRows.map(({ row }) => row));
  const anchor = previousScroll > 0 && renderedResults.find(({ row }) => (
    survivingRows.has(row) && row.getBoundingClientRect().bottom > top
  ));
  const anchorTop = anchor ? anchor.row.getBoundingClientRect().top : 0;
  list.replaceChildren(...nextRows.map(({ row }) => row));
  if (anchor) {
    list.scrollTop += anchor.row.getBoundingClientRect().top - anchorTop;
  } else {
    list.scrollTop = previousScroll;
  }
  renderedResults = nextRows;
}

async function refreshInventoryAfterJob(job) {
  if (!lastScanPayload) return;
  setScanBusy(true, lastScanPayload.marketPriceMode, true);
  elements.progressText.textContent = "任务完成，正在更新库存…";
  try {
    const preview = await api("/api/preview", {
      method: "POST",
      body: JSON.stringify(lastScanPayload)
    });
    elements.progressText.textContent = "任务结束 · 库存已更新";
    renderPreview(preview, true);
    setScanBusy(false);
    toast(
      `${job.failed || job.uncertain ? "任务结束，请查看结果" : "上架任务完成"}；当前实时可上架 ${preview.usableCount} 件`,
      7000
    );
  } catch (error) {
    elements.progressText.textContent = "任务完成，库存更新失败";
    elements.sellButtonLabel.textContent = "一键出售";
    elements.sellButton.disabled = true;
    setScanBusy(false);
    toast(`任务已完成，但库存自动更新失败：${error.message}`, 8000);
  }
}

async function monitorJob(jobId) {
  while (true) {
    let job;
    try {
      job = await api(`/api/jobs/${jobId}`, { signal: AbortSignal.timeout(10_000) });
    } catch (error) {
      if (error.status === 404) {
        elements.progressText.textContent = "任务记录不可用，请先核对 Steam 市场";
        throw error;
      }
      elements.progressText.textContent = "暂时无法读取进度，正在重试…";
      await new Promise((resolve) => window.setTimeout(resolve, 1500));
      continue;
    }
    renderJob(job);
    if (job.state === "finished") {
      if (job.preflightFailed) {
        setScanBusy(false);
        elements.sellButtonLabel.textContent = "一键出售";
        elements.sellButton.disabled = true;
        toast(`任务未开始：${job.fatalError || "请重新扫描后再试"}`, 8000);
        return;
      }
      await refreshInventoryAfterJob(job);
      return;
    }
    await new Promise((resolve) => window.setTimeout(resolve, 900));
  }
}

elements.loginButton.addEventListener("click", async () => {
  if (steamClientMode) {
    elements.loginButton.disabled = true;
    try {
      await refreshStatus();
    } catch (error) {
      toast(error.message, 7000);
    } finally {
      elements.loginButton.disabled = false;
    }
    return;
  }
  setBusy(elements.loginButton, true, "等待 Steam 登录…");
  try {
    await api("/api/login", { method: "POST", body: "{}" });
    window.clearInterval(loginPoll);
    loginPoll = window.setInterval(async () => {
      try {
        const result = await api("/api/login/finish", { method: "POST", body: "{}" });
        if (result.loggedIn) {
          window.clearInterval(loginPoll);
          setBusy(elements.loginButton, false);
          await refreshStatus();
        }
      } catch {
        // Keep polling while the official login page is open.
      }
    }, 1400);
  } catch (error) {
    setBusy(elements.loginButton, false);
    toast(error.message, 7000);
  }
});

elements.logoutButton.addEventListener("click", async () => {
  if (saleBusy || scanBusy || delistBusy) return;
  if (!window.confirm("退出只会清除此工具保存的 Steam 会话，不会退出 Steam 客户端。继续吗？")) return;
  await api("/api/logout", { method: "POST", body: "{}" });
  currentPreview = null;
  lastJob = null;
  lastScanPayload = null;
  delistSnapshot = null;
  show(elements.delistPanel, false);
  refreshExpiry();
  invalidateConfirmation();
  show(elements.previewPanel, false);
  show(elements.progressPanel, false);
  await refreshStatus();
});

elements.category.addEventListener("change", () => updateCategoryControls(true));
elements.scanButton.addEventListener("click", () => scan());
elements.refreshReference.addEventListener("click", () => selectReference(referenceIndex, true));
elements.lowestButton.addEventListener("click", () => scan("lowest"));
elements.highestButton.addEventListener("click", () => scan("highest_buy"));
elements.openDelist.addEventListener("click", loadDelistListings);
elements.refreshDelist.addEventListener("click", loadDelistListings);
elements.delistQuery.addEventListener("input", renderDelistListings);
elements.delistQuantity.addEventListener("input", updateDelistControls);
elements.delistSelected.addEventListener("click", () => delist("filtered"));
elements.delistAll.addEventListener("click", () => delist("all"));
elements.rescanButton.addEventListener("click", () => {
  if (lastScanPayload) scan(null, { ...lastScanPayload });
});
elements.itemName.addEventListener("keydown", (event) => {
  if (event.key === "Enter") scan();
});
elements.allButton.addEventListener("click", () => {
  if (currentPreview) elements.quantity.value = currentPreview.usableCount;
  invalidateConfirmation();
});
elements.price.addEventListener("input", invalidateConfirmation);
elements.priceMode.addEventListener("change", invalidateConfirmation);
elements.quantity.addEventListener("input", invalidateConfirmation);
elements.resultFilter.addEventListener("change", () => {
  elements.resultList.scrollTop = 0;
  renderResults();
});
elements.copyResultsButton.addEventListener("click", async () => {
  const rows = filteredResults().reverse().map((result) => (
    `${result.name} × ${result.amount} · ${result.message}`
  ));
  try {
    await navigator.clipboard.writeText([
      elements.progressText.textContent, elements.resultSummary.textContent, ...rows
    ].join("\n"));
    toast("已复制当前结果");
  } catch (error) {
    toast(`复制失败：${error.message}`);
  }
});
elements.confirmCheck.addEventListener("change", validateSellButton);
elements.sellButton.addEventListener("click", sell);
window.setInterval(refreshExpiry, 250);

(async function initialize() {
  updateCategoryControls();
  try {
    appToken = (await api("/api/bootstrap")).appToken;
    await refreshStatus();
  } catch (error) {
    toast(`初始化失败：${error.message}`, 10000);
  }
})();
