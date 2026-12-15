"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const { createSteamClient, loginState } = require("../src/steam-client");

const url = "ws://127.0.0.1:8080/devtools/browser/mock";
const steamId = "76561198000000000";
const community = "steamcommunity.com";
const store = "store.steampowered.com";
const cookie = (domain, name, value, options) => ({ domain, name, value, path: "/", expires: -1, ...options });
const login = (domain, options) => cookie(domain, "steamLoginSecure", `${steamId}%7C%7Cmock`, options);
const session = cookie(community, "sessionid", "mock-csrf");

test("Steam 未登录、仅有商店会话和社区已就绪是不同状态", () => {
  assert.equal(loginState([session]).state, "awaiting_login");
  assert.equal(loginState([login(store), session]).state, "awaiting_community");
  assert.equal(loginState([login(community)]).state, "awaiting_community");
  assert.deepEqual(loginState([login(`.${community}`), session]), {
    state: "connected", session: { steamId, sessionId: "mock-csrf" }
  });
  assert.equal(loginState([login("steamcommunity.com.example.test"), session]).state, "awaiting_login");
  assert.equal(loginState([login(community, { expires: 1 }), session]).state, "awaiting_login");
  assert.equal(loginState([login(community, { path: "/login" }), session]).state, "awaiting_login");
});

function mockSocket(respond) {
  const opened = [];
  const sent = [];
  return { opened, sent, Socket: class Socket extends EventTarget {
    constructor(endpoint) {
      super();
      opened.push(this);
      assert.equal(endpoint.href, url);
      queueMicrotask(() => {
        this.readyState = 1;
        this.dispatchEvent(new Event("open"));
      });
    }
    send(payload) {
      const message = JSON.parse(payload);
      sent.push(message);
      const response = respond(message);
      if (response !== undefined) queueMicrotask(() => this.dispatchEvent(
        new MessageEvent("message", { data: JSON.stringify({ id: message.id, result: response }) })
      ));
    }
    close() {
      this.readyState = 3;
      this.dispatchEvent(new Event("close"));
    }
  } };
}

const discovery = async () => Response.json({ webSocketDebuggerUrl: url });

test("并发检测共用单次查询，断开后能重新连接，不附加任何页面", async () => {
  let cookies = [];
  const mock = mockSocket(() => ({ cookies }));
  const client = createSteamClient({ port: 8080, fetchImpl: discovery, WebSocketImpl: mock.Socket });
  const states = await Promise.all([client.checkLogin(), client.checkLogin()]);
  assert.deepEqual(states.map(({ state }) => state), ["awaiting_login", "awaiting_login"]);
  assert.deepEqual(mock.sent.map(({ method }) => method), ["Storage.getCookies"]);
  cookies = [login(community), session];
  mock.opened[0].close();
  assert.equal((await client.checkLogin()).state, "connected");
  assert.equal(mock.opened.length, 2);
});

test("拒绝非配置本机地址，不把 WebSocket 连接发给外部", async () => {
  const client = createSteamClient({
    port: 8080,
    fetchImpl: async () => Response.json({ webSocketDebuggerUrl: url.replace("127.0.0.1", "example.test") }),
    WebSocketImpl: class { constructor() { assert.fail("不应连接"); } }
  });
  await assert.rejects(client.checkLogin(), /无效的本地连接地址/);
});

test("仅连接指定社区页面，页面跳转时拒绝发送请求并解除附加", async () => {
  const mock = mockSocket(({ method }) => ({
    "Target.getTargets": { targetInfos: [{ type: "page", targetId: "market", url: `https://${community}/market/` }] },
    "Target.attachToTarget": { sessionId: "mock-target-session" },
    "Runtime.evaluate": { result: { type: "undefined" } },
    "Target.detachFromTarget": {}
  })[method]);
  const client = createSteamClient({ port: 8080, fetchImpl: discovery, WebSocketImpl: mock.Socket });
  const [page] = await client.pages();
  await assert.rejects(page.evaluate(() => ({ ok: true }), { timeoutMs: 25 }), /页面可能正在切换/);
  assert.deepEqual(mock.sent.map(({ method }) => method), ["Target.getTargets", "Target.attachToTarget", "Runtime.evaluate", "Target.detachFromTarget"]);
  assert.equal(mock.sent[1].params.targetId, "market");
  assert.match(mock.sent[2].params.expression, /location\.origin === "https:\/\/steamcommunity\.com"/);
  assert.equal(mock.sent[3].params.sessionId, "mock-target-session");
});

test("Steam 接口无响应时检测有超时，后续可以继续检测", async () => {
  let respond = false;
  const mock = mockSocket(() => respond ? { cookies: [login(community), session] } : undefined);
  const client = createSteamClient({ port: 8080, fetchImpl: discovery, WebSocketImpl: mock.Socket, timeout: 20 });
  await assert.rejects(client.checkLogin(), /响应超时/);
  respond = true;
  assert.equal((await client.checkLogin()).state, "connected");
});
