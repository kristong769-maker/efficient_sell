"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { fetchOwnMarketListings, parseModernListings, parseLegacyListings, planDelist } = require("../src/market-delist");
const { activeListingAssetKeys, marketAssetKey } = require("../src/steam-utils");

function modernPage(listingid, id, cTotal = 1) {
  const row = {
    listing: { listingid, asset: { appid: 753, contextid: "6", id, amount: "1" } },
    description: { name: "Rab" }
  };
  return JSON.stringify({ data: { eResult: 1, rgItems: [row], cTotal } });
}

test("预检通过新版接口逐页核对具体库存编号，不误拦同名卡牌", async () => {
  const offsets = [];
  const { listings } = await fetchOwnMarketListings(async (href, options) => {
    const url = new URL(href);
    assert.equal(url.pathname, "/market/actions");
    assert.equal(url.searchParams.get("q"), "QueryMyListings");
    assert.equal(options.headers["x-valve-request-type"], "queryAction");
    const [start, , filter] = JSON.parse(url.searchParams.get("qp"));
    assert.equal(filter.category, "active");
    offsets.push(start);
    return modernPage(String(100 + start), "921474836470000000" + start, 2);
  });
  assert.deepEqual(offsets, [0, 1]);
  const keys = activeListingAssetKeys(listings);
  assert.ok(keys.has(marketAssetKey(753, 6, "9214748364700000001")));
  assert.ok(!keys.has(marketAssetKey(753, 6, "9214748364700000002")));
  assert.ok(!keys.has(marketAssetKey(753, 6, "101")));
});

test("挂单不完整、重复、缺少库存编号或超过分页限制时，不能当作空挂单", async () => {
  const page = async () => modernPage("100", "456", 2);
  await assert.rejects(fetchOwnMarketListings(page), /挂单发生变化/);
  await assert.rejects(fetchOwnMarketListings(page, { maxPages: 1 }), /数量过多/);
  await assert.rejects(fetchOwnMarketListings(async () => JSON.stringify({
    data: { eResult: 1, rgItems: [], cTotal: 2 }
  })), /完整/);
  for (const id of [undefined, "0", Number.MAX_SAFE_INTEGER + 1]) {
    const { listings } = await fetchOwnMarketListings(async () => modernPage("100", id));
    assert.throws(() => activeListingAssetKeys(listings), /库存编号/);
  }
});

test("新版接口不可用时才回退旧版，网络错误或两边均 404 时停止", async () => {
  const legacy = await fetchOwnMarketListings(async (href) => {
    if (href.includes("/market/actions")) throw new Error("Steam 返回 HTTP 404");
    return JSON.stringify({ success: true, total_count: 1, listings: [{
      listingid: "123", asset: { appid: 753, contextid: "6", assetid: "234", amount: 1, name: "Rab" }
    }] });
  });
  assert.equal(legacy.protocol, "legacy");
  assert.ok(activeListingAssetKeys(legacy.listings).has("753|6|234"));
  for (const status of [404, 429]) {
    let attempts = 0;
    await assert.rejects(fetchOwnMarketListings(async () => {
      attempts++;
      throw new Error("Steam 返回 HTTP " + status);
    }), /HTTP/);
    assert.equal(attempts, status === 404 ? 2 : 1);
  }
});

test("新版市场按 rgItems 和 cTotal 分页，保留 64 位挂单编号", () => {
  const row = {
    listing: { listingid: "9214748364700000002", asset: { appid: 753, amount: 2 } },
    description: { name: "示例卡牌", market_hash_name: "Demo Card" }
  };
  const page = { data: { eResult: 1, rgItems: [row], cTotal: 51 } };
  assert.equal(parseModernListings(page, 49).more, true);
  const last = parseModernListings(page, 50);
  assert.equal(last.more, false);
  assert.equal(last.listings[0].listingId, "9214748364700000002");
  assert.equal(last.listings[0].amount, 2);
  assert.throws(() => parseModernListings({ data: { eResult: 1, rgItems: [] } }), /无效/);
});

test("旧版挂单只读取在售出售项，不采集求购单或待确认项", () => {
  const html = [
    "RemoveMarketListing('mylisting', '111', 753, '6', '234')",
    "RemoveMarketListing('mylisting_to_confirm', '222', 753, '6', '235')",
    "CancelMarketBuyOrder('333')"
  ].join(" ");
  const page = parseLegacyListings({
    success: true, start: 0, total_count: 1, results_html: html,
    assets: { 753: { 6: { 234: { amount: "1", name: "卡牌" } } } }
  }, 0);
  assert.deepEqual(page.listings.map(({ listingId, amount }) => [listingId, amount]), [["111", 1]]);
  assert.deepEqual([...activeListingAssetKeys(page.listings)], ["753|6|234"]);
  assert.equal(page.more, false);
});

test("关键词下架只选匹配项且严格遵守整条挂单的件数", () => {
  const listings = [
    { listingId: "1", name: "Ｃａｒｄ", amount: 4 },
    { listingId: "2", name: "卡牌", market_hash_name: "Demo Card", amount: 3 },
    { listingId: "3", name: "Card 3", amount: 3 },
    { listingId: "4", name: "武器箱", amount: 1 }
  ];
  const selected = planDelist(listings, { scope: "filtered", query: "card", quantity: 6 });
  assert.deepEqual(selected.map((row) => row.listingId), ["2", "3"]);
  assert.throws(() => planDelist(listings, { scope: "filtered", query: "card", quantity: 2 }), /整条挂单/);
  assert.throws(() => planDelist(listings, { scope: "filtered", query: "card", quantity: 11 }), /数量不足/);
  assert.deepEqual(planDelist(listings, { scope: "all", query: "card", quantity: 1 }), listings);
});
