"use strict";

const COMMUNITY_ORIGIN = "https://steamcommunity.com";
const STORE_DOMAIN = "store.steampowered.com";

function loginState(cookies) {
  const now = Date.now() / 1000;
  const find = (domain, name) => cookies.find((cookie) =>
    cookie.name === name && cookie.domain?.replace(/^\./, "") === domain
    && cookie.path === "/" && (cookie.expires <= 0 || cookie.expires > now)
    && cookie.value
  );
  const account = (domain) => {
    const value = find(domain, "steamLoginSecure")?.value;
    if (!value) return null;
    const id = value.split(/\|\||%7C%7C/i, 1)[0];
    return /^\d{17}$/.test(id) ? id : null;
  };
  const steamId = account("steamcommunity.com");
  const sessionId = find("steamcommunity.com", "sessionid")?.value;
  if (steamId && sessionId) return { state: "connected", session: { steamId, sessionId } };
  if (steamId || account(STORE_DOMAIN)) return { state: "awaiting_community" };
  return { state: "awaiting_login" };
}

function createSteamClient({ port, fetchImpl = fetch, WebSocketImpl = globalThis.WebSocket, timeout = 3000 }) {
  const origin = `http://127.0.0.1:${port}`;
  let channel;
  let connecting;

  async function openChannel() {
    if (!WebSocketImpl) throw new Error("Node.js 未启用 WebSocket，建议使用 Node.js 22 或更高版本");
    const response = await fetchImpl(`${origin}/json/version`, {
      redirect: "error", signal: AbortSignal.timeout(timeout)
    });
    if (!response.ok) throw new Error("无法读取 Steam 客户端接口");
    const { webSocketDebuggerUrl } = await response.json();
    const endpoint = new URL(webSocketDebuggerUrl);
    if (endpoint.origin !== `ws://127.0.0.1:${port}` || endpoint.username || endpoint.password
      || !/^\/devtools\/browser\/[\w-]+$/.test(endpoint.pathname) || endpoint.search || endpoint.hash) {
      throw new Error("Steam 返回了无效的本地连接地址");
    }

    const socket = new WebSocketImpl(endpoint);
    const pending = new Map();
    let nextId = 0;
    function finish(id, error, result) {
      const entry = pending.get(id);
      if (!entry) return;
      pending.delete(id);
      clearTimeout(entry.timer);
      if (error) entry.reject(error);
      else entry.resolve(result);
    }
    function interrupted() {
      for (const id of pending.keys()) finish(id, new Error("Steam 客户端连接已断开"));
    }
    socket.addEventListener("close", interrupted);
    socket.addEventListener("error", interrupted);
    socket.addEventListener("message", ({ data }) => {
      let message;
      try { message = JSON.parse(data); } catch { return; }
      if (!message?.id) return;
      const error = message.error ? new Error("Steam 客户端未能处理请求") : null;
      finish(message.id, error, message.result);
    });
    await new Promise((resolve, reject) => {
      function settle(error) {
        clearTimeout(timer);
        socket.removeEventListener("open", ready);
        socket.removeEventListener("error", failed);
        socket.removeEventListener("close", failed);
        if (error) {
          socket.close();
          reject(error);
        } else resolve();
      }
      const ready = () => settle();
      const failed = () => settle(new Error("无法建立 Steam 客户端连接"));
      const timer = setTimeout(failed, timeout);
      socket.addEventListener("open", ready);
      socket.addEventListener("error", failed);
      socket.addEventListener("close", failed);
    });
    return {
      isOpen: () => socket.readyState === 1,
      send(method, params, options = {}) {
        if (socket.readyState !== 1) return Promise.reject(new Error("Steam 客户端连接已断开"));
        return new Promise((resolve, reject) => {
          const id = ++nextId;
          const timer = setTimeout(() => {
            finish(id, new Error("等待 Steam 客户端响应超时"));
          }, options.timeoutMs ?? timeout);
          pending.set(id, { resolve, reject, timer });
          try {
            socket.send(JSON.stringify({ id, method, params, sessionId: options.sessionId }));
          } catch (error) {
            finish(id, error);
          }
        });
      }
    };
  }

  function connect() {
    if (channel?.isOpen()) return Promise.resolve(channel);
    connecting ??= openChannel().then((current) => (channel = current)).finally(() => { connecting = null; });
    return connecting;
  }

  let checkingLogin;
  function checkLogin() {
    checkingLogin ??= (async () => {
      const current = await connect();
      const { cookies } = await current.send("Storage.getCookies");
      if (!Array.isArray(cookies)) throw new Error("Steam 客户端会话无效");
      return loginState(cookies);
    })().finally(() => { checkingLogin = null; });
    return checkingLogin;
  }

  async function pages() {
    const current = await connect();
    const { targetInfos } = await current.send("Target.getTargets");
    return targetInfos.filter((target) => target.type === "page").map((target) => ({
      url: () => target.url,
      isClosed: () => !current.isOpen(),
      async evaluate(fn, args) {
        if (new URL(target.url).origin !== COMMUNITY_ORIGIN) throw new Error("只允许使用 Steam 社区页面");
        const { sessionId } = await current.send("Target.attachToTarget", { targetId: target.targetId, flatten: true });
        try {
          const expression = `location.origin === ${JSON.stringify(COMMUNITY_ORIGIN)} ? `
            + `(${fn})(${JSON.stringify(args)}) : undefined`;
          const result = await current.send("Runtime.evaluate", {
            expression, awaitPromise: true, returnByValue: true
          }, { sessionId, timeoutMs: (args.timeoutMs || timeout) + 2000 });
          if (result.exceptionDetails || !result.result?.value) {
            throw new Error("Steam 社区请求失败，页面可能正在切换，请重试");
          }
          return result.result.value;
        } finally {
          void current.send("Target.detachFromTarget", { sessionId }).catch(() => {});
        }
      }
    }));
  }

  return { checkLogin, pages };
}

module.exports = { createSteamClient, loginState };
