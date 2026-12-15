"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {
  activeListingAssetKeys,
  buyerPriceForDesiredReceive,
  capMatchesToHighestBuyDemand,
  calculateFees,
  classifySellFailure,
  currencyMetadata,
  extractMarketItemNameId,
  highestBuyOrderFromListingHtml,
  highestBuyOrderFromHistogram,
  itemMatches,
  isMarketKey,
  isWeaponCase,
  marketAssetKey,
  marketBookFromListingHtml,
  marketListingKey,
  marketListingUrl,
  normalizeInventoryCategory,
  normalizeMarketPriceMode,
  parseDisplayPrice,
  parseEmbeddedJson,
  parseFormattedMarketPrice,
  parseWalletInfo,
  prepareSale
} = require("../src/steam-utils");

const wallet = {
  wallet_currency: 23,
  wallet_fee: 1,
  wallet_fee_percent: "0.05",
  wallet_fee_minimum: 1,
  wallet_fee_base: 0,
  wallet_publisher_fee_percent_default: "0.10"
};

test("按实际提交顺序计算部分库存的市场价格合计", () => {
  const items = [
    { assetId: "1", amount: 2, highestBuyOrderBuyerPrice: 115, highestBuyOrderSellerPrice: 100 },
    { assetId: "2", amount: 4, highestBuyOrderBuyerPrice: 230, highestBuyOrderSellerPrice: 200 }
  ];
  const selection = prepareSale(items, 3, "market_highest_buy", null, wallet);
  assert.deepEqual(selection.lots.map(({ assetId, amount }) => [assetId, amount]), [["1", 2], ["2", 1]]);
  assert.equal(selection.quantity, 3);
  assert.equal(selection.buyerTotal, 460);
  assert.equal(selection.sellerTotal, 400);
  assert.equal(items[1].amount, 4);
});

test("自定义报价按物品手续费计算并拒绝无效数量", () => {
  const items = [{ amount: 1, publisherFee: 0 }, { amount: 2, publisherFee: 0.1 }];
  const selection = prepareSale(items, "all", "receive", 100, wallet);
  assert.equal(selection.sellerTotal, 300);
  assert.equal(selection.buyerTotal, 335);
  for (const quantity of [0, 4, 1.5, null, ""]) {
    assert.throws(() => prepareSale(items, quantity, "receive", 100, wallet), /出售数量/);
  }
});

test("名称精确匹配忽略大小写和全半角", () => {
  assert.equal(itemMatches({ name: "Ｆｅｖｅｒ Case" }, "fever case", "exact"), true);
  assert.equal(itemMatches({ name: "Fever Case" }, "fever", "exact"), false);
  assert.equal(itemMatches({ name: "Fever Case" }, "fever", "contains"), true);
});

test("只识别 CS2 武器箱并排除其他容器", () => {
  const weaponCaseTag = {
    category: "Type",
    internal_name: "CSGO_Type_WeaponCase"
  };
  assert.equal(
    isWeaponCase(
      { market_hash_name: "Fever Case", tags: [weaponCaseTag] },
      730,
      2
    ),
    true
  );
  assert.equal(
    isWeaponCase(
      { market_hash_name: "CS:GO Weapon Case 2", tags: [weaponCaseTag] },
      "730",
      "2"
    ),
    true
  );
  assert.equal(
    isWeaponCase(
      {
        market_hash_name: "Stockholm 2021 Dust II Souvenir Package",
        tags: [weaponCaseTag]
      },
      730,
      2
    ),
    false
  );
  assert.equal(
    isWeaponCase(
      {
        market_hash_name: "Fever Case",
        tags: [{ category: "Type", internal_name: "CSGO_Type_StickerCapsule" }]
      },
      730,
      2
    ),
    false
  );
  assert.equal(
    isWeaponCase(
      { market_hash_name: "Fever Case", tags: [weaponCaseTag] },
      753,
      6
    ),
    false
  );
});

test("识别带类型标签或标准名称的可售钥匙", () => {
  assert.equal(
    isMarketKey({
      market_hash_name: "CS20 Case Key",
      tags: [{ internal_name: "CSGO_Tool_WeaponCase_KeyTag" }]
    }),
    true
  );
  assert.equal(
    isMarketKey({ market_hash_name: "Mann Co. Supply Crate Key", tags: [] }),
    true
  );
  assert.equal(
    isMarketKey({ name: "武器箱钥匙", tags: [] }),
    true
  );
  assert.equal(
    isMarketKey({ market_hash_name: "Keychain | Lil' Monster", tags: [] }),
    false
  );
  assert.equal(
    isMarketKey({ market_hash_name: "Fever Case", tags: [] }),
    false
  );
});

test("从我的市场挂单资产中提取唯一库存键", () => {
  const keys = activeListingAssetKeys({
    assets: {
      753: {
        6: {
          ignoredMapKey: { id: "123", name: "卡牌 A" },
          456: { assetid: "456", name: "卡牌 B" }
        }
      },
      730: {
        2: {
          789: { name: "武器箱" }
        }
      }
    }
  });
  assert.deepEqual(
    [...keys].sort(),
    [
      marketAssetKey(730, 2, 789),
      marketAssetKey(753, 6, 123),
      marketAssetKey(753, 6, 456)
    ].sort()
  );
});

test("出售失败按是否可重试及是否需要挂单核验分类", () => {
  assert.deepEqual(classifySellFailure(429, "Too many requests"), {
    fatal: false,
    retryable: true,
    requiresVerification: false
  });
  assert.deepEqual(classifySellFailure(408, "请求超时"), {
    fatal: false,
    retryable: true,
    requiresVerification: true
  });
  assert.deepEqual(classifySellFailure(503, "服务器繁忙"), {
    fatal: false,
    retryable: true,
    requiresVerification: true
  });
  assert.deepEqual(
    classifySellFailure(0, "socket closed", { transportError: true }),
    {
      fatal: false,
      retryable: true,
      requiresVerification: true
    }
  );
  assert.deepEqual(classifySellFailure(400, "物品不可出售"), {
    fatal: false,
    retryable: false,
    requiresVerification: false
  });
  assert.deepEqual(classifySellFailure(403, "Access denied"), {
    fatal: true,
    retryable: false,
    requiresVerification: false
  });
});

test("普通物品市场定价模式和跨游戏市场键", () => {
  assert.equal(normalizeInventoryCategory("all"), "all");
  assert.equal(normalizeInventoryCategory("weapon_case"), "weapon_case");
  assert.equal(normalizeInventoryCategory("unknown"), null);
  assert.equal(normalizeMarketPriceMode("lowest"), "lowest");
  assert.equal(normalizeMarketPriceMode("highest_buy"), "highest_buy");
  assert.equal(normalizeMarketPriceMode("custom"), null);
  assert.equal(marketListingKey(730, "Fever Case"), "730|Fever Case");
  assert.equal(
    marketListingUrl(730, "Fever Case | 特殊"),
    "https://steamcommunity.com/market/listings/730/Fever%20Case%20%7C%20%E7%89%B9%E6%AE%8A"
  );
  assert.notEqual(
    marketListingKey(730, "同名物品"),
    marketListingKey(753, "同名物品")
  );
});

test("最高求购数量按游戏和物品分别限制", () => {
  const matches = [
    {
      appId: "730",
      marketHashName: "同名物品",
      amount: 3,
      highestBuyOrderQuantity: 1,
      highestBuyOrderSellerPrice: 100
    },
    {
      appId: "753",
      marketHashName: "同名物品",
      amount: 4,
      highestBuyOrderQuantity: 2,
      highestBuyOrderSellerPrice: 200
    }
  ];
  assert.deepEqual(
    capMatchesToHighestBuyDemand(matches).map((item) => ({
      appId: item.appId,
      amount: item.amount
    })),
    [
      { appId: "730", amount: 1 },
      { appId: "753", amount: 2 }
    ]
  );
});

test("提取 Steam 页面中的嵌入 JSON", () => {
  const source = 'before var g_rgWalletInfo = {"wallet_currency":23,"nested":{"x":"}"}}; after';
  assert.deepEqual(parseEmbeddedJson(source, "g_rgWalletInfo"), {
    wallet_currency: 23,
    nested: { x: "}" }
  });
});

test("新版市场首页缺少钱包配置时，库存页可提供币种和费率，不缓存余额", () => {
  assert.equal(parseWalletInfo('<div data-config="currency"></div>'), null);
  const config = { ...wallet, wallet_currency: "18", wallet_country: "UA", wallet_balance: "123" };
  const html = "var g_rgWalletInfo = " + JSON.stringify(config) + "; var g_rgAppContextData = {};";
  const result = parseWalletInfo(html);
  assert.equal(currencyMetadata(result).code, "UAH");
  assert.equal(result.wallet_country, "UA");
  assert.equal(result.wallet_fee_percent, 0.05);
  assert.equal(result.wallet_fee, 1);
  assert.equal("wallet_balance" in result, false);
  assert.equal(parseWalletInfo('g_rgWalletInfo = {"wallet_currency":999,"wallet_fee":1};'), null);
  assert.equal(parseWalletInfo('g_rgWalletInfo = {"wallet_currency":18};'), null);
});

test("订单簿同时读取底价与最高求购价，检查币种和空档位", () => {
  const currency = currencyMetadata({ wallet_currency: 18 });
  const book = { amtMaxBuyOrder: 400, amtMinSellOrder: 425, eCurrency: 18,
    cBuyOrders: 33, cSellOrders: 27, rgCompactBuyOrders: [400, 7] };
  const html = JSON.stringify(JSON.stringify({ state: { data: book } }));
  assert.deepEqual(marketBookFromListingHtml(html, currency), { lowest: 425, highest: 400 });
  assert.equal(marketBookFromListingHtml(html, currencyMetadata(wallet)), null);
  assert.deepEqual(marketBookFromListingHtml(JSON.stringify({
    ...book, amtMaxBuyOrder: 0, cBuyOrders: 0
  }), currency), { lowest: 425, highest: 0 });
  assert.equal(marketBookFromListingHtml('{"amtMaxBuyOrder":400', currency), null);
  assert.equal(parseFormattedMarketPrice("4₴", currency), 400);
});

test("提取市场物品编号并读取最高求购档位", () => {
  const html = "<script>Market_LoadOrderSpread( 176955247 );</script>";
  assert.equal(extractMarketItemNameId(html), "176955247");
  assert.deepEqual(
    highestBuyOrderFromHistogram({
      success: 1,
      highest_buy_order: "66700",
      highest_buy_order_formatted: "Rp 667",
      buy_order_graph: [[667, 12, "12 个求购单"], [650, 28, "28 个求购单"]]
    }),
    {
      buyerPrice: 66700,
      quantity: 12,
      formatted: "Rp 667"
    }
  );
  assert.equal(
    highestBuyOrderFromHistogram({
      success: 1,
      highest_buy_order: "0",
      buy_order_graph: []
    }),
    null
  );
});

test("从新版市场页面读取最高求购价和该档数量", () => {
  const idrCurrency = currencyMetadata({ wallet_currency: 10 });
  const html = [
    '<span class="summary"><span>3,481</span> requests to buy at ',
    '<span>Rp 1 587</span> or lower</span>',
    '<table><thead><tr><th>Price</th></tr></thead><tbody>',
    '<tr><td><span>Rp 1 587</span></td><td><span>3</span></td></tr>',
    '</tbody></table>'
  ].join("");
  assert.deepEqual(highestBuyOrderFromListingHtml(html, idrCurrency), {
    buyerPrice: 158700,
    quantity: 3,
    formatted: "Rp 1 587"
  });
  assert.equal(parseFormattedMarketPrice("$0.14", currencyMetadata(wallet)), 14);
  assert.equal(parseFormattedMarketPrice("€1.234,56", currencyMetadata(wallet)), 123456);
});

test("人民币显示价格转换为最小单位", () => {
  const currency = currencyMetadata(wallet);
  assert.equal(parseDisplayPrice("1.23", currency), 123);
  assert.throws(() => parseDisplayPrice("1.234", currency));
});

test("IDR 不显示小数但 Steam 内部仍使用百分之一单位", () => {
  const idrWallet = {
    wallet_currency: 10,
    wallet_fee: 1,
    wallet_fee_percent: "0.05",
    wallet_fee_minimum: "18000",
    wallet_fee_base: "0",
    wallet_publisher_fee_percent_default: "0.10"
  };
  const currency = currencyMetadata(idrWallet);
  assert.equal(currency.decimals, 0);
  assert.equal(currency.factor, 100);
  assert.equal(parseDisplayPrice("18001", currency), 1800100);
  assert.throws(() => parseDisplayPrice("18001.5", currency));

  const fees = calculateFees(1800100, idrWallet);
  assert.equal(fees.buyerPays, 1800100);
  assert.equal(fees.sellerReceives, 1565305);
  assert.equal(fees.steamFee + fees.publisherFee, 234795);
});

test("手续费计算和实收价反算一致", () => {
  const fees = calculateFees(115, wallet);
  assert.deepEqual(fees, {
    buyerPays: 115,
    sellerReceives: 100,
    steamFee: 5,
    publisherFee: 10
  });
  const inverse = buyerPriceForDesiredReceive(100, wallet);
  assert.equal(inverse.buyerPays, 115);
  assert.equal(inverse.sellerReceives, 100);

  const rounded = calculateFees(114, wallet);
  assert.equal(rounded.buyerPays, 112);
  assert.equal(rounded.sellerReceives, 99);
});
