"use strict";

const { currencyMetadata, formatMinor } = require("./steam-utils");

// Reference prices are buyer totals, not fee-adjusted prices or executable quotes.
async function readPrice(bookPrice, read, currency, deadline, emptyLabel) {
  if (bookPrice === 0) return emptyLabel;
  if (bookPrice > 0) return formatMinor(bookPrice, currency);
  let timer;
  try {
    const price = await Promise.race([
      read(),
      new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error("行情超时")), deadline - Date.now());
      })
    ]);
    if (!Number.isSafeInteger(price?.buyerPrice) || price.buyerPrice <= 0) return null;
    return formatMinor(price.buyerPrice, currency);
  } catch (error) {
    return error.code === "NO_MARKET_PRICE" ? emptyLabel : null;
  } finally {
    clearTimeout(timer);
  }
}

function createMarketReference({ getSession, getWalletInfo, fetchBook, fetchLowest, fetchHighest, timeoutMs = 8000 }) {
  const requests = new WeakMap();
  return async function marketReference(preview, { groupIndex, refresh }) {
    if (!preview || Date.now() >= preview.expiresAt) throw new Error("库存预览已过期，请重新扫描");
    if (preview.marketPriceMode) throw new Error("仅自定义定价可查看参考行情");
    const group = Number.isInteger(groupIndex) && preview.groups[groupIndex];
    if (!group?.appId || !group.marketHashName) throw new Error("商品不在当前库存预览中");
    const session = await getSession();
    if (!session || session.steamId !== preview.steamId) throw new Error("Steam 账号已改变，请重新扫描");

    const previous = requests.get(group);
    if (previous?.pending) return previous.pending;
    if (!refresh && previous && Date.now() - previous.asOf < 30_000) return previous;
    const pending = (async () => {
      const wallet = preview.wallet || await getWalletInfo();
      const currency = currencyMetadata(wallet);
      const { appId, marketHashName } = group;
      const deadline = Date.now() + timeoutMs;
      const book = fetchBook ? await fetchBook(appId, marketHashName, currency).catch(() => null) : null;
      const [lowest, highest] = await Promise.all([
        readPrice(book?.lowest, () => fetchLowest(appId, marketHashName, currency.id, deadline),
          currency, deadline, "暂无在售"),
        readPrice(book?.highest, () => fetchHighest(appId, marketHashName, wallet, deadline),
          currency, deadline, "暂无求购")
      ]);
      return { lowest, highest, currency, asOf: Date.now() };
    })();
    requests.set(group, { pending });
    try {
      const result = await pending;
      if (result.lowest && result.highest) requests.set(group, result);
      return result;
    } finally {
      if (requests.get(group)?.pending === pending) requests.delete(group);
    }
  };
}

module.exports = { createMarketReference };
