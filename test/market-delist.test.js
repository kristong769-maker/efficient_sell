"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { parseModernListings, parseLegacyListings, planDelist } = require("../src/market-delist");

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
