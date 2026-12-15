"use strict";

const { itemMatches } = require("./steam-utils");
const UNSUPPORTED_QUERY = /HTTP (?:400|404|405|501)\b/;

function listingEntry(description, listingId, asset) {
  const name = description?.name || description?.market_name || description?.market_hash_name;
  const units = Number(asset?.amount);
  if (typeof listingId !== "string" || !/^\d+$/.test(listingId)
    || !Number.isSafeInteger(units) || units < 1 || !name) {
    throw new Error("Steam 挂单缺少编号、商品名称或数量，请刷新挂单后重试");
  }
  return {
    listingId, amount: units, appId: String(asset.appid ?? ""), name: String(name),
    contextId: asset.contextid, assetId: asset.id ?? asset.assetid,
    market_name: description.market_name, market_hash_name: description.market_hash_name
  };
}

function parseModernListings(payload, start = 0) {
  const data = payload?.data;
  const rows = data?.rgItems ?? data?.rgListings;
  const total = data?.cTotal ?? data?.cTotalListings;
  if (data?.eResult !== 1 || !Array.isArray(rows)
    || !Number.isSafeInteger(total) || total < 0) {
    throw new Error("Steam 返回了无效的在售挂单数据");
  }
  return {
    listings: rows.map(({ listing, description }) => listingEntry(
      description, listing?.listingid, listing?.asset
    )),
    total,
    more: data.bMore ?? start + rows.length < total
  };
}

function parseLegacyListings(payload, start) {
  if (payload?.success !== true && Number(payload?.success) !== 1) {
    throw new Error("Steam 返回了无效的在售挂单数据");
  }
  const total = Number(payload.total_count ?? payload.num_active_listings);
  const currentStart = Number(payload.start ?? start);
  if (!Number.isSafeInteger(total) || total < 0 || currentStart !== start) {
    throw new Error("Steam 在售挂单分页数据无效");
  }
  const listings = new Map();
  if (Array.isArray(payload.listings)) {
    for (const listing of payload.listings) {
      const asset = listing.asset;
      const description = listing.description || payload.assets?.[asset?.appid]?.[asset?.contextid]?.[asset?.id]
        || asset;
      const entry = listingEntry(description, listing.listingid, asset);
      listings.set(entry.listingId, entry);
    }
  } else {
    const actions = /\bRemoveMarketListing\(\s*['"]mylisting['"]\s*,\s*['"](\d+)['"]\s*,\s*['"]?(\d+)['"]?\s*,\s*['"]?(\d+)['"]?\s*,\s*['"](\d+)['"]/g;
    const html = String(payload.results_html || "").replace(/&quot;|&#34;/g, '"').replace(/&#39;|&apos;/g, "'");
    for (const [, id, appId, contextId, assetId] of html.matchAll(actions)) {
      const asset = payload.assets?.[appId]?.[contextId]?.[assetId];
      listings.set(id, listingEntry(asset, id, { appid: appId, contextid: contextId, id: assetId, amount: asset?.amount }));
    }
  }
  return { listings: [...listings.values()], total, more: start + listings.size < total };
}

async function fetchOwnMarketListings(getText, { preferredProtocol, timeoutMs = 75_000, maxPages = Infinity } = {}) {
  const deadline = Date.now() + timeoutMs;
  let protocol = preferredProtocol || "modern";
  let expectedTotal;
  const listings = new Map();
  for (let page = 0; page < maxPages; page += 1) {
    const remaining = deadline - Date.now();
    if (remaining <= 0) throw new Error("读取在售挂单超时，请刷新重试");
    const start = listings.size;
    let next;
    if (protocol === "modern") {
      const url = new URL("https://steamcommunity.com/market/actions");
      url.searchParams.set("q", "QueryMyListings");
      url.searchParams.set("qp", JSON.stringify([start, 50, {
        bGetAllData: true, category: "active"
      }]));
      try {
        next = parseModernListings(JSON.parse(await getText(url.href, {
          timeoutMs: Math.min(7000, remaining),
          headers: { "x-valve-request-type": "queryAction" }
        })), start);
      } catch (error) {
        if (start || preferredProtocol || !UNSUPPORTED_QUERY.test(error.message)) throw error;
        protocol = "legacy";
      }
    }
    if (protocol === "legacy") {
      if (Date.now() >= deadline) throw new Error("读取在售挂单超时，请刷新重试");
      const url = new URL("https://steamcommunity.com/market/mylistings");
      url.search = new URLSearchParams({ start: String(start), count: "100" });
      next = parseLegacyListings(JSON.parse(await getText(url.href, {
        timeoutMs: Math.max(1, Math.min(7000, deadline - Date.now()))
      })), start);
    }
    if (Date.now() >= deadline) throw new Error("读取在售挂单超时，请刷新重试");
    expectedTotal ??= next.total;
    if (expectedTotal !== next.total
      || new Set(next.listings.map((listing) => listing.listingId)).size !== next.listings.length
      || next.listings.some((listing) => listings.has(listing.listingId))) {
      throw new Error("读取期间挂单发生变化，请刷新后重试");
    }
    for (const listing of next.listings) listings.set(listing.listingId, listing);
    if (!next.more && listings.size === expectedTotal) return { protocol, listings: [...listings.values()] };
    if (!next.listings.length || !next.more || listings.size >= expectedTotal) {
      throw new Error("未读取到完整的在售挂单，请刷新后重试");
    }
  }
  throw new Error("当前市场挂单数量过多，无法完成安全扫描");
}

function planDelist(listings, { scope, query, quantity }) {
  if (scope === "all") {
    if (!listings.length) throw new Error("当前没有可下架的挂单");
    return listings;
  }
  if (scope !== "filtered" || typeof query !== "string" || query.length > 160
    || !Number.isSafeInteger(quantity) || quantity < 1) {
    throw new Error("请输入有效的关键词和下架数量");
  }
  const matching = query.trim()
    ? listings.filter((entry) => itemMatches(entry, query, "contains"))
    : listings;
  const available = matching.reduce((sum, entry) => sum + entry.amount, 0);
  if (quantity > available) throw new Error("匹配的挂单数量不足，请调整关键词或数量");
  const selected = [];
  let remaining = quantity;
  for (const entry of matching) {
    if (entry.amount > remaining) continue;
    selected.push(entry);
    remaining -= entry.amount;
    if (!remaining) return selected;
  }
  // A larger stack chosen early can block an exact combination later on.
  const sums = new Map([[0, null]]);
  let remainingChecks = 1_000_000;
  for (const entry of matching) {
    if (entry.amount > quantity) continue;
    for (const [sum, previous] of [...sums]) {
      const next = sum + entry.amount;
      if (next === quantity) {
        const result = [entry];
        for (let node = previous; node; node = node.previous) result.push(node.entry);
        return result.reverse();
      }
      if (next < quantity && !sums.has(next)) sums.set(next, { entry, previous });
      if (--remainingChecks <= 0) {
        throw new Error("整条挂单组合过多，请缩小搜索范围或调整数量");
      }
    }
  }
  throw new Error("Steam 按整条挂单下架，无法凑齐指定件数；请调整数量");
}

module.exports = { fetchOwnMarketListings, parseModernListings, parseLegacyListings, planDelist };
