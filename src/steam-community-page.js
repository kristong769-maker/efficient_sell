"use strict";

const COMMUNITY_ORIGIN = /^https:\/\/steamcommunity\.com(?:\/|$)/i;
const STEAM_MARKET_LINK = "steam://url/CommunityMarket";

async function findCommunityPage(context) {
  return (await context.pages()).find((page) => !page.isClosed() && COMMUNITY_ORIGIN.test(page.url()));
}

function createCommunityPageResolver({ connect, openMarket, wait, timeoutMs = 15_000 }) {
  let opening;
  return async function getCommunityPage() {
    if (opening) return opening;

    opening = (async () => {
      const context = await connect();
      const existing = await findCommunityPage(context);
      if (existing) return existing;
      const deadline = Date.now() + timeoutMs;
      try {
        await openMarket();
      } catch {
        throw new Error("无法自动打开社区市场，请在 Steam 客户端中打开「社区 → 市场」后重试");
      }
      while (Date.now() < deadline) {
        const page = await findCommunityPage(context);
        if (page) return page;
        await wait(Math.min(250, Math.max(0, deadline - Date.now())));
      }
      throw new Error("等待 Steam 社区市场打开超时，请确认市场页面已加载后重试");
    })();
    try {
      return await opening;
    } finally {
      opening = undefined;
    }
  };
}

module.exports = { STEAM_MARKET_LINK, createCommunityPageResolver, findCommunityPage };
