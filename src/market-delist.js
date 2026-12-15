"use strict";

const { itemMatches } = require("./steam-utils");

function listingEntry(description, listingId, appId, amount) {
  const name = description?.name || description?.market_name || description?.market_hash_name;
  const units = Number(amount);
  if (typeof listingId !== "string" || !/^\d+$/.test(listingId)
    || !Number.isSafeInteger(units) || units < 1 || !name) {
    throw new Error("Steam 挂单缺少编号、商品名称或数量，请刷新挂单后重试");
  }
  return {
    listingId, amount: units, appId: String(appId ?? ""), name: String(name),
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
      description, listing?.listingid, listing?.asset?.appid, listing?.asset?.amount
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
      const entry = listingEntry(description, listing.listingid, asset?.appid, asset?.amount);
      listings.set(entry.listingId, entry);
    }
  } else {
    const actions = /\bRemoveMarketListing\(\s*['"]mylisting['"]\s*,\s*['"](\d+)['"]\s*,\s*['"]?(\d+)['"]?\s*,\s*['"]?(\d+)['"]?\s*,\s*['"](\d+)['"]/g;
    const html = String(payload.results_html || "").replace(/&quot;|&#34;/g, '"').replace(/&#39;|&apos;/g, "'");
    for (const [, id, appId, contextId, assetId] of html.matchAll(actions)) {
      const asset = payload.assets?.[appId]?.[contextId]?.[assetId];
      listings.set(id, listingEntry(asset, id, appId, asset?.amount));
    }
  }
  return { listings: [...listings.values()], total, more: start + listings.size < total };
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

module.exports = { parseModernListings, parseLegacyListings, planDelist };
