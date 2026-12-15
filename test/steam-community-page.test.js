"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const { createCommunityPageResolver } = require("../src/steam-community-page");

function page(url, isClosed = false) {
  return { url: () => url, isClosed: () => isClosed, async waitForLoadState() {} };
}

test("存在已开社区页面时直接复用，不打开新页面", async () => {
  const existing = page("https://steamcommunity.com/market/");
  const resolve = createCommunityPageResolver({
    connect: async () => ({ pages: () => [page("https://store.steampowered.com/"), existing] }),
    openMarket: () => assert.fail("不应打开市场")
  });
  assert.equal(await resolve(), existing);
});

test("无社区页面时并发请求只自动打开一次并等待加载", async () => {
  const market = page("https://steamcommunity.com/market/");
  const pages = [page("about:blank"), page("https://steamcommunity.com/market/", true)];
  let opens = 0;
  let waits = 0;
  const resolve = createCommunityPageResolver({
    connect: async () => ({ pages: () => pages }),
    openMarket: async () => { opens += 1; },
    wait: async () => { waits += 1; pages.push(market); }
  });
  assert.deepEqual(await Promise.all([resolve(), resolve()]), [market, market]);
  assert.equal(opens, 1);
  assert.equal(waits, 1);
});

test("打开失败后允许重试，并忽略非 Steam 域名", async () => {
  const pages = [page("https://steamcommunity.com.example.org/")];
  const market = page("https://steamcommunity.com/market/");
  let opens = 0;
  const resolve = createCommunityPageResolver({
    connect: async () => ({ pages: () => pages }),
    openMarket: async () => {
      if (++opens === 1) throw new Error("launcher unavailable");
      pages.push(market);
    }
  });
  await assert.rejects(resolve(), /无法自动打开社区市场/);
  assert.equal(await resolve(), market);
});
