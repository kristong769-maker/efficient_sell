"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { createMarketReference } = require("../src/market-reference");
const { formatMinor } = require("../src/steam-utils");

function setup(overrides = {}) {
  const calls = [];
  const preview = {
    expiresAt: Date.now() + 30_000,
    steamId: "test",
    groups: ["730", "753"].map((appId) => ({ appId, marketHashName: "同名商品" }))
  };
  const reference = createMarketReference({
    getSession: async () => ({ steamId: "test" }),
    getWalletInfo: async () => ({ wallet_currency: 23 }),
    fetchLowest: async (appId, name, currency) => {
      calls.push([appId, name, currency]);
      return { buyerPrice: 120 };
    },
    fetchHighest: async (appId, name, wallet) => {
      calls.push([appId, name, wallet.wallet_currency]);
      return { buyerPrice: 99 };
    },
    ...overrides
  });
  return { reference, calls, preview };
}

test("参考价按当前预览中的游戏和商品查询，合并重复请求，支持手动刷新", async () => {
  const { reference, calls, preview } = setup();
  const original = structuredClone(preview);
  const payload = { groupIndex: 1, appId: "123", marketHashName: "其他物品" };
  const [first, second] = await Promise.all([reference(preview, payload), reference(preview, payload)]);
  assert.deepEqual(first, second);
  assert.equal(first.currency.code, "CNY");
  assert.equal(first.lowest, formatMinor(120, first.currency));
  assert.equal(first.highest, formatMinor(99, first.currency));
  await reference(preview, payload);
  assert.deepEqual(calls, [["753", "同名商品", 23], ["753", "同名商品", 23]]);
  await reference(preview, { ...payload, refresh: true });
  assert.equal(calls.length, 4);
  await reference(preview, { groupIndex: 0 });
  assert.equal(calls[4][0], "730");
  assert.deepEqual(preview, original);
});

test("有订单簿时不重复查询，只回退缺失的档位，保留暂无求购", async () => {
  const book = { lowest: 130, highest: 111 };
  const { reference, calls, preview } = setup({ fetchBook: async () => book });
  const first = await reference(preview, { groupIndex: 0 });
  assert.equal(first.lowest, formatMinor(130, first.currency));
  assert.equal(first.highest, formatMinor(111, first.currency));
  assert.equal(calls.length, 0);
  book.lowest = null;
  book.highest = 0;
  const second = await reference(preview, { groupIndex: 0, refresh: true });
  assert.equal(second.lowest, formatMinor(120, second.currency));
  assert.equal(second.highest, "暂无求购");
  assert.equal(calls.length, 1);
});

test("一侧行情超时仍显示另一侧，区分没有求购和读取失败", async () => {
  const { reference, preview } = setup({
    timeoutMs: 20,
    fetchHighest: () => new Promise(() => {})
  });
  const partial = await reference(preview, { groupIndex: 0 });
  assert.equal(partial.lowest, formatMinor(120, partial.currency));
  assert.equal(partial.highest, null);
  const noOrders = setup({
    fetchHighest: async () => { throw Object.assign(new Error(), { code: "NO_MARKET_PRICE" }); },
    fetchLowest: async () => { throw new Error("HTTP 429"); }
  });
  const result = await noOrders.reference(noOrders.preview, { groupIndex: 0 });
  assert.equal(result.highest, "暂无求购");
  assert.equal(result.lowest, null);
});

test("失效预览、切换账号、自动模式及无效商品不会请求行情", async () => {
  const { preview, calls, reference } = setup();
  const payload = { groupIndex: 0 };
  await assert.rejects(reference(undefined, payload), /已过期/);
  await assert.rejects(reference({ ...preview, expiresAt: 1 }, payload), /已过期/);
  await assert.rejects(reference({ ...preview, steamId: "other" }, payload), /账号/);
  await assert.rejects(reference({ ...preview, marketPriceMode: "lowest" }, payload), /自定义/);
  for (const groupIndex of [2, -1, "0", null, 0.5]) {
    await assert.rejects(reference(preview, { groupIndex }), /不在当前/);
  }
  assert.equal(calls.length, 0);
});
