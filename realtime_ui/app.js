const state = {
  room: null,
  roomCode: null,
  playerId: null,
  socket: null,
  pingTimer: null,
  reconnectTimer: null,
  suppressReconnect: false,
  launchedGameRoomCode: null,
  preopenedGameWindow: null,
  strategyLibrary: [],
  editingLibraryStrategyId: null,
  roomStrategyDirty: false,
  roomStrategyMode: "builtin",
  roomBuiltinStrategyKey: "",
  roomCustomStrategyId: "",
};

const sessionKey = "monopoly_realtime_session";
const strategyLibraryKey = "monopoly_realtime_strategy_library_v1";
const initialView = new URLSearchParams(window.location.search).get("view");
const skipReconnect = initialView === "library";

const DEFAULT_CUSTOM_SOURCE = `def decide(ctx):
    phase = ctx["phase"]
    cash = ctx["player"]["cash"]
    space = ctx["space"]

    if phase == "land" and space and space["price"]:
        should_buy = cash - space["price"] >= 260 and space["price"] <= 280
        return {"buy_property": should_buy}

    if phase == "auction" and space and space["price"]:
        max_bid = min(max(0, cash - 240), int(space["price"] * 0.95))
        return {"max_auction_bid": max_bid}

    if phase == "jail":
        return {
            "pay_to_leave_jail": cash >= 320 or ctx["player"]["jail_turns"] >= 2,
            "use_jail_card": ctx["player"]["get_out_of_jail_cards"] > 0,
        }

    if phase == "invest":
        return {"build_budget": max(0, cash - 320)}

    if phase == "unmortgage":
        return {"unmortgage_budget": max(0, cash - 280)}

    return {}
`;

const el = {
  connectionBadge: document.getElementById("connectionBadge"),
  authPanel: document.getElementById("authPanel"),
  authMessageBox: document.getElementById("authMessageBox"),
  roomPanel: document.getElementById("roomPanel"),
  createName: document.getElementById("createName"),
  createRoomButton: document.getElementById("createRoomButton"),
  joinRoomCode: document.getElementById("joinRoomCode"),
  joinName: document.getElementById("joinName"),
  joinRoomButton: document.getElementById("joinRoomButton"),
  libraryStrategyList: document.getElementById("libraryStrategyList"),
  libraryStrategyName: document.getElementById("libraryStrategyName"),
  libraryStrategyDescription: document.getElementById("libraryStrategyDescription"),
  libraryStrategySource: document.getElementById("libraryStrategySource"),
  newLibraryStrategyButton: document.getElementById("newLibraryStrategyButton"),
  duplicateLibraryStrategyButton: document.getElementById("duplicateLibraryStrategyButton"),
  deleteLibraryStrategyButton: document.getElementById("deleteLibraryStrategyButton"),
  resetLibraryTemplateButton: document.getElementById("resetLibraryTemplateButton"),
  saveLibraryStrategyButton: document.getElementById("saveLibraryStrategyButton"),
  roomCodeLabel: document.getElementById("roomCodeLabel"),
  roomStatusLabel: document.getElementById("roomStatusLabel"),
  copyRoomButton: document.getElementById("copyRoomButton"),
  animationRange: document.getElementById("animationRange"),
  animationLabel: document.getElementById("animationLabel"),
  applyAnimationButton: document.getElementById("applyAnimationButton"),
  readyButton: document.getElementById("readyButton"),
  unreadyButton: document.getElementById("unreadyButton"),
  startButton: document.getElementById("startButton"),
  pauseButton: document.getElementById("pauseButton"),
  resumeButton: document.getElementById("resumeButton"),
  dissolveButton: document.getElementById("dissolveButton"),
  playersList: document.getElementById("playersList"),
  builtinStrategyForm: document.getElementById("builtinStrategyForm"),
  customStrategyForm: document.getElementById("customStrategyForm"),
  builtinStrategySelect: document.getElementById("builtinStrategySelect"),
  roomCustomStrategySelect: document.getElementById("roomCustomStrategySelect"),
  roomCustomStrategyHint: document.getElementById("roomCustomStrategyHint"),
  openStrategyLibraryButton: document.getElementById("openStrategyLibraryButton"),
  saveStrategyButton: document.getElementById("saveStrategyButton"),
  openGamePageButton: document.getElementById("openGamePageButton"),
  gameLaunchText: document.getElementById("gameLaunchText"),
  messageBox: document.getElementById("messageBox"),
  strategyModeRadios: Array.from(document.querySelectorAll('input[name="strategyMode"]')),
};

function saveSession() {
  if (!state.roomCode || !state.playerId) return;
  localStorage.setItem(sessionKey, JSON.stringify({ roomCode: state.roomCode, playerId: state.playerId }));
}

function loadSession() {
  try {
    return JSON.parse(localStorage.getItem(sessionKey));
  } catch {
    return null;
  }
}

function clearSession() {
  localStorage.removeItem(sessionKey);
}

function clearReconnectTimer() {
  if (state.reconnectTimer) {
    clearTimeout(state.reconnectTimer);
    state.reconnectTimer = null;
  }
}

async function request(path, payload) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    let detail = "请求失败";
    try {
      const data = await response.json();
      detail = data.detail || detail;
    } catch {}
    throw new Error(detail);
  }
  return response.json();
}

function currentPlayer() {
  return state.room?.players?.find((player) => player.player_id === state.playerId) || null;
}

function isHost() {
  return state.room?.host_player_id === state.playerId;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function setMessage(text = "", type = "error") {
  const colorMap = {
    success: "var(--success)",
    info: "var(--muted)",
    error: "var(--danger)",
  };
  const color = colorMap[type] || colorMap.error;
  [el.messageBox, el.authMessageBox].forEach((node) => {
    node.textContent = text;
    node.style.color = color;
  });
}

function resetClientState(message = "", type = "info") {
  state.suppressReconnect = true;
  closeSocket();
  clearSession();
  state.room = null;
  state.roomCode = null;
  state.playerId = null;
  state.launchedGameRoomCode = null;
  state.roomStrategyDirty = false;
  state.roomStrategyMode = "builtin";
  state.roomBuiltinStrategyKey = "";
  state.roomCustomStrategyId = "";
  renderApp();
  setMessage(message, type);
}

function roomStatusLabel(status) {
  const statusMap = {
    lobby: "大厅中",
    running: "进行中",
    paused: "已暂停",
    finished: "已结束",
    closed: "已关闭",
  };
  return statusMap[status] || status;
}

function nowId() {
  if (window.crypto?.randomUUID) {
    return window.crypto.randomUUID();
  }
  return `strategy_${Date.now()}_${Math.random().toString(16).slice(2, 10)}`;
}

function createStrategyDraft(overrides = {}) {
  return {
    id: overrides.id || nowId(),
    name: overrides.name || "我的自定义策略",
    description: overrides.description || "大厅里编写的自定义托管策略。",
    source: overrides.source || DEFAULT_CUSTOM_SOURCE,
    updated_at: overrides.updated_at || new Date().toISOString(),
  };
}

function readStrategyLibrary() {
  try {
    const payload = JSON.parse(localStorage.getItem(strategyLibraryKey));
    if (!Array.isArray(payload)) return [];
    return payload
      .filter((item) => item && typeof item.name === "string" && typeof item.source === "string")
      .map((item) => createStrategyDraft(item));
  } catch {
    return [];
  }
}

function writeStrategyLibrary(items) {
  state.strategyLibrary = items.map((item) => createStrategyDraft(item));
  localStorage.setItem(strategyLibraryKey, JSON.stringify(state.strategyLibrary));
  renderStrategyLibrary();
  syncRoomStrategyControls();
}

function ensureStrategyLibrarySeeded() {
  const current = readStrategyLibrary();
  if (current.length > 0) {
    state.strategyLibrary = current;
    return;
  }
  const starter = createStrategyDraft({
    name: "校园稳健策略",
    description: "默认示例，可直接修改后再用于房间托管。",
  });
  writeStrategyLibrary([starter]);
}

function selectedLibraryStrategy() {
  return state.strategyLibrary.find((item) => item.id === state.editingLibraryStrategyId) || null;
}

function loadLibraryDraft(strategy) {
  const item = strategy || createStrategyDraft();
  state.editingLibraryStrategyId = strategy ? strategy.id : null;
  el.libraryStrategyName.value = item.name;
  el.libraryStrategyDescription.value = item.description;
  el.libraryStrategySource.value = item.source;
  renderStrategyLibrary();
}

function renderStrategyLibrary() {
  if (state.strategyLibrary.length === 0) {
    el.libraryStrategyList.innerHTML = "<div class='empty-state'>还没有保存的本地策略。</div>";
  } else {
    el.libraryStrategyList.innerHTML = state.strategyLibrary.map((item) => {
      const active = item.id === state.editingLibraryStrategyId ? " active" : "";
      return `
        <button class="strategy-library-item${active}" type="button" data-strategy-id="${item.id}">
          <strong>${escapeHtml(item.name)}</strong>
          <span>${escapeHtml(item.description)}</span>
        </button>
      `;
    }).join("");
  }
  el.deleteLibraryStrategyButton.disabled = !state.editingLibraryStrategyId;
}

function libraryStrategyForRoomPlayer(player) {
  if (!player) return null;
  return state.strategyLibrary.find((item) => item.source === player.custom_strategy_source)
    || state.strategyLibrary.find((item) => item.name === player.custom_strategy_name)
    || null;
}

function syncRoomStrategyDraft(force = false) {
  if (!state.room) return;
  const me = currentPlayer();
  if (!me) return;

  const matched = libraryStrategyForRoomPlayer(me) || state.strategyLibrary[0] || null;
  const builtinFallback = state.room.builtin_strategies[0]?.key || "steady";

  if (force || !state.roomStrategyDirty) {
    state.roomStrategyMode = me.strategy_mode || "builtin";
    state.roomBuiltinStrategyKey = me.builtin_strategy_key || builtinFallback;
    state.roomCustomStrategyId = matched?.id || "";
    return;
  }

  if (!state.room.builtin_strategies.some((item) => item.key === state.roomBuiltinStrategyKey)) {
    state.roomBuiltinStrategyKey = builtinFallback;
  }
  if (state.roomStrategyMode === "custom" && state.roomCustomStrategyId) {
    const exists = state.strategyLibrary.some((item) => item.id === state.roomCustomStrategyId);
    if (!exists) {
      state.roomCustomStrategyId = state.strategyLibrary[0]?.id || "";
    }
  }
}

function syncRoomStrategyControls() {
  if (!state.room) return;
  const me = currentPlayer();
  if (!me) return;

  syncRoomStrategyDraft();

  const isCustom = state.roomStrategyMode === "custom";
  el.strategyModeRadios.forEach((radio) => {
    radio.checked = radio.value === state.roomStrategyMode;
  });
  el.builtinStrategyForm.classList.toggle("hidden", isCustom);
  el.customStrategyForm.classList.toggle("hidden", !isCustom);

  el.builtinStrategySelect.innerHTML = state.room.builtin_strategies.map((item) => (
    `<option value="${item.key}">${escapeHtml(item.name)} | ${escapeHtml(item.description)}</option>`
  )).join("");
  el.builtinStrategySelect.value = state.roomBuiltinStrategyKey;

  if (state.strategyLibrary.length === 0) {
    el.roomCustomStrategySelect.innerHTML = "<option value=''>请先在大厅策略库保存至少一个策略</option>";
    el.roomCustomStrategySelect.disabled = true;
    el.roomCustomStrategyHint.textContent = "当前浏览器里没有本地自定义策略。";
    return;
  }

  el.roomCustomStrategySelect.disabled = false;
  el.roomCustomStrategySelect.innerHTML = state.strategyLibrary.map((item) => (
    `<option value="${item.id}">${escapeHtml(item.name)} | ${escapeHtml(item.description)}</option>`
  )).join("");

  const fallbackId = state.strategyLibrary[0]?.id || "";
  if (!state.roomCustomStrategyId) {
    state.roomCustomStrategyId = fallbackId;
  }
  el.roomCustomStrategySelect.value = state.roomCustomStrategyId || fallbackId;
  if (state.roomStrategyMode === "custom") {
    const selected = state.strategyLibrary.find((item) => item.id === el.roomCustomStrategySelect.value);
    const baseText = state.roomStrategyDirty
      ? `待保存：${selected?.name || "未选择"}`
      : `当前房间已绑定：${me.custom_strategy_name}`;
    el.roomCustomStrategyHint.textContent = baseText;
  } else {
    const selected = state.strategyLibrary.find((item) => item.id === el.roomCustomStrategySelect.value);
    el.roomCustomStrategyHint.textContent = `当前选中：${selected?.name || "-"}`;
  }
}

function gamePageUrl() {
  const query = new URLSearchParams({
    roomCode: state.roomCode,
    playerId: state.playerId,
  });
  return `/play?${query.toString()}`;
}

function openGamePage() {
  if (!state.roomCode || !state.playerId) return;
  const url = gamePageUrl();
  if (state.preopenedGameWindow && !state.preopenedGameWindow.closed) {
    state.preopenedGameWindow.location.replace(url);
    state.preopenedGameWindow.focus();
    return;
  }
  const popup = window.open(url, "_blank");
  if (popup) {
    state.preopenedGameWindow = popup;
    return;
  }
  window.location.assign(url);
}

function maybeLaunchGamePage() {
  if (!state.room || state.room.status === "lobby") return;
  if (state.launchedGameRoomCode === state.room.room_code) return;
  state.launchedGameRoomCode = state.room.room_code;
  openGamePage();
}

function renderPlayers() {
  if (!state.room) {
    el.playersList.innerHTML = "";
    return;
  }
  el.playersList.innerHTML = state.room.players.map((player) => {
    const strategyName = player.strategy_mode === "builtin"
      ? state.room.builtin_strategies.find((item) => item.key === player.builtin_strategy_key)?.name || player.builtin_strategy_key
      : player.custom_strategy_name;
    return `
      <div class="player-row">
        <div>
          <strong>${escapeHtml(player.name)}</strong>
          <div>${player.player_id === state.room.host_player_id ? "房主" : "玩家"}</div>
        </div>
        <div>
          <div class="status-chip ${player.ready ? "ready" : ""}">${player.ready ? "已准备" : "未准备"}</div>
          <div class="status-chip ${player.connected ? "" : "offline"}">${player.connected ? "在线" : "离线"}</div>
        </div>
        <div>
          <div>${escapeHtml(strategyName)}</div>
          <div>${player.strategy_mode === "builtin" ? "内置策略" : "自定义策略"}</div>
        </div>
      </div>
    `;
  }).join("");
}

function renderApp() {
  renderStrategyLibrary();

  if (!state.room) {
    el.authPanel.classList.remove("hidden");
    el.roomPanel.classList.add("hidden");
    el.connectionBadge.textContent = skipReconnect ? "策略库模式" : "未连接";
    return;
  }

  el.authPanel.classList.add("hidden");
  el.roomPanel.classList.remove("hidden");
  el.connectionBadge.textContent = state.socket && state.socket.readyState === WebSocket.OPEN ? "已连接" : "连接中";
  el.roomCodeLabel.textContent = state.room.room_code;
  el.roomStatusLabel.textContent = `状态：${roomStatusLabel(state.room.status)}`;
  el.animationRange.value = state.room.animation_step_ms;
  el.animationLabel.textContent = `${state.room.animation_step_ms} ms / 格`;

  renderPlayers();
  syncRoomStrategyControls();

  const me = currentPlayer();
  const lobby = state.room.status === "lobby";
  const host = isHost();

  el.readyButton.disabled = !lobby || !me || me.ready;
  el.unreadyButton.disabled = !lobby || !me || !me.ready;
  el.saveStrategyButton.disabled = !lobby || !me;
  el.applyAnimationButton.disabled = !host;
  el.startButton.disabled = !host || !lobby;
  el.pauseButton.disabled = !host || state.room.status !== "running";
  el.resumeButton.disabled = !host || state.room.status !== "paused";
  el.dissolveButton.disabled = !host;
  el.openGamePageButton.disabled = !state.room;

  if (lobby) {
    el.gameLaunchText.textContent = "开局后会自动进入独立对局页。大厅页不再实时重绘棋盘。";
    el.openGamePageButton.textContent = "预开对局页面";
  } else {
    el.gameLaunchText.textContent = "对局已经在独立页面运行。这里仅保留房间控制，不再渲染棋盘。";
    el.openGamePageButton.textContent = "重新打开对局页面";
    maybeLaunchGamePage();
  }
}

async function createRoom() {
  const payload = await request("/api/rooms/create", { player_name: el.createName.value.trim() || "玩家" });
  state.suppressReconnect = false;
  state.launchedGameRoomCode = null;
  state.roomStrategyDirty = false;
  state.room = payload.room;
  state.roomCode = payload.room_code;
  state.playerId = payload.player_id;
  saveSession();
  setMessage("", "info");
  renderApp();
  connectSocket();
}

async function joinRoom() {
  const roomCode = el.joinRoomCode.value.trim().toUpperCase();
  const payload = await request(`/api/rooms/${roomCode}/join`, { player_name: el.joinName.value.trim() || "玩家" });
  state.suppressReconnect = false;
  state.launchedGameRoomCode = null;
  state.roomStrategyDirty = false;
  state.room = payload.room;
  state.roomCode = payload.room_code;
  state.playerId = payload.player_id;
  saveSession();
  setMessage("", "info");
  renderApp();
  connectSocket();
}

async function reconnectSavedSession() {
  const saved = loadSession();
  if (!saved) return;
  const payload = await request(`/api/rooms/${saved.roomCode}/reconnect`, { player_id: saved.playerId });
  state.suppressReconnect = false;
  state.roomStrategyDirty = false;
  state.room = payload.room;
  state.roomCode = payload.room_code;
  state.playerId = payload.player_id;
  renderApp();
  connectSocket();
}

async function validateStrategySource(source) {
  await request("/api/strategies/validate", { source });
}

async function saveLibraryStrategy() {
  const name = el.libraryStrategyName.value.trim();
  const description = el.libraryStrategyDescription.value.trim();
  const source = el.libraryStrategySource.value.replace(/\r\n/g, "\n");
  if (!name) {
    throw new Error("请先填写策略名称。");
  }
  if (!source.trim()) {
    throw new Error("策略代码不能为空。");
  }
  await validateStrategySource(source);

  const strategy = createStrategyDraft({
    id: state.editingLibraryStrategyId || nowId(),
    name,
    description: description || "大厅里编写的自定义托管策略。",
    source,
    updated_at: new Date().toISOString(),
  });

  const next = state.strategyLibrary.filter((item) => item.id !== strategy.id);
  next.unshift(strategy);
  writeStrategyLibrary(next);
  state.editingLibraryStrategyId = strategy.id;
  renderStrategyLibrary();
  setMessage("策略已保存到当前浏览器的大厅策略库。", "success");
}

function newLibraryStrategy() {
  loadLibraryDraft(createStrategyDraft({
    name: "新的自定义策略",
    description: "大厅里编写的自定义托管策略。",
  }));
}

function duplicateLibraryStrategy() {
  const strategy = selectedLibraryStrategy() || createStrategyDraft({
    name: el.libraryStrategyName.value.trim() || "新的自定义策略",
    description: el.libraryStrategyDescription.value.trim() || "大厅里编写的自定义托管策略。",
    source: el.libraryStrategySource.value || DEFAULT_CUSTOM_SOURCE,
  });
  loadLibraryDraft(createStrategyDraft({
    name: `${strategy.name} 副本`,
    description: strategy.description,
    source: strategy.source,
  }));
  setMessage("已复制当前策略，请修改后保存。", "info");
}

function deleteLibraryStrategy() {
  const selected = selectedLibraryStrategy();
  if (!selected) return;
  const confirmed = window.confirm(`确定删除策略「${selected.name}」吗？`);
  if (!confirmed) return;
  const next = state.strategyLibrary.filter((item) => item.id !== selected.id);
  writeStrategyLibrary(next);
  if (next.length > 0) {
    loadLibraryDraft(next[0]);
  } else {
    loadLibraryDraft(createStrategyDraft());
  }
  setMessage("策略已从当前浏览器删除。", "success");
}

async function saveRoomStrategy() {
  if (!state.roomCode || !state.playerId) return;
  const mode = state.roomStrategyMode || "builtin";
  if (mode === "custom") {
    const strategy = state.strategyLibrary.find((item) => item.id === state.roomCustomStrategyId);
    if (!strategy) {
      throw new Error("请先在大厅策略库中保存一个自定义策略。");
    }
    const response = await request(`/api/rooms/${state.roomCode}/strategy`, {
      player_id: state.playerId,
      strategy_mode: "custom",
      custom_strategy_name: strategy.name,
      custom_strategy_description: strategy.description,
      custom_strategy_source: strategy.source,
    });
    state.room = response.room;
    state.roomStrategyDirty = false;
    syncRoomStrategyDraft(true);
    renderApp();
    setMessage(`已选择自定义策略：${strategy.name}`, "success");
    return;
  }

  const response = await request(`/api/rooms/${state.roomCode}/strategy`, {
    player_id: state.playerId,
    strategy_mode: "builtin",
    builtin_strategy_key: state.roomBuiltinStrategyKey,
  });
  state.room = response.room;
  state.roomStrategyDirty = false;
  syncRoomStrategyDraft(true);
  renderApp();
  setMessage("已保存内置策略选择。", "success");
}

async function setReady(ready) {
  const response = await request(`/api/rooms/${state.roomCode}/ready`, { player_id: state.playerId, ready });
  state.room = response.room;
  renderApp();
}

async function setAnimation() {
  const response = await request(`/api/rooms/${state.roomCode}/animation`, {
    player_id: state.playerId,
    animation_step_ms: Number(el.animationRange.value),
  });
  state.room = response.room;
  renderApp();
  setMessage("动画配速已更新。", "success");
}

async function roomControl(action) {
  const response = await request(`/api/rooms/${state.roomCode}/${action}`, { player_id: state.playerId });
  if (response.room) {
    state.room = response.room;
    renderApp();
  }
  return response;
}

async function startGame() {
  try {
    state.preopenedGameWindow = window.open("about:blank", "_blank");
    if (state.preopenedGameWindow) {
      state.preopenedGameWindow.document.write("<title>正在进入对局</title><p style='font-family:sans-serif;padding:24px;'>正在进入对局页面...</p>");
    }
  } catch {
    state.preopenedGameWindow = null;
  }
  try {
    await roomControl("start");
  } catch (error) {
    if (state.preopenedGameWindow && !state.preopenedGameWindow.closed) {
      state.preopenedGameWindow.close();
    }
    state.preopenedGameWindow = null;
    throw error;
  }
}

async function dissolveRoom() {
  if (!isHost()) {
    throw new Error("只有房主可以解散房间。");
  }
  const confirmed = window.confirm("确定解散房间吗？所有玩家都会被踢回大厅。");
  if (!confirmed) return;
  await request(`/api/rooms/${state.roomCode}/dissolve`, { player_id: state.playerId });
  resetClientState("房间已解散。", "success");
}

function closeSocket() {
  clearReconnectTimer();
  if (state.pingTimer) {
    clearInterval(state.pingTimer);
    state.pingTimer = null;
  }
  if (state.socket) {
    const socket = state.socket;
    state.socket = null;
    socket.onopen = null;
    socket.onmessage = null;
    socket.onclose = null;
    socket.close();
  }
}

function connectSocket() {
  closeSocket();
  state.suppressReconnect = false;
  const protocol = location.protocol === "https:" ? "wss" : "ws";
  const socket = new WebSocket(`${protocol}://${location.host}/ws/rooms/${state.roomCode}/${state.playerId}`);
  state.socket = socket;

  socket.onopen = () => {
    el.connectionBadge.textContent = "已连接";
    clearReconnectTimer();
    state.pingTimer = setInterval(() => {
      if (socket.readyState === WebSocket.OPEN) {
        socket.send("ping");
      }
    }, 15000);
  };

  socket.onmessage = (event) => {
    const payload = JSON.parse(event.data);
    if (payload.type === "room_state") {
      state.room = payload.room;
      renderApp();
      return;
    }
    if (payload.type === "room_closed") {
      resetClientState(payload.reason || "房间已关闭。");
    }
  };

  socket.onclose = () => {
    if (state.socket === socket) {
      state.socket = null;
    }
    el.connectionBadge.textContent = "已断开";
    if (state.suppressReconnect || !state.roomCode || !state.playerId) return;
    state.reconnectTimer = setTimeout(() => {
      reconnectSavedSession().catch((error) => {
        if (error.message.includes("房间不存在") || error.message.includes("玩家不存在")) {
          resetClientState(error.message);
        } else {
          el.connectionBadge.textContent = "重连失败";
        }
      });
    }, 1800);
  };
}

function setupEvents() {
  el.createRoomButton.addEventListener("click", () => createRoom().catch((error) => setMessage(error.message)));
  el.joinRoomButton.addEventListener("click", () => joinRoom().catch((error) => setMessage(error.message)));

  el.newLibraryStrategyButton.addEventListener("click", () => newLibraryStrategy());
  el.duplicateLibraryStrategyButton.addEventListener("click", () => duplicateLibraryStrategy());
  el.deleteLibraryStrategyButton.addEventListener("click", () => deleteLibraryStrategy());
  el.resetLibraryTemplateButton.addEventListener("click", () => {
    el.libraryStrategySource.value = DEFAULT_CUSTOM_SOURCE;
  });
  el.saveLibraryStrategyButton.addEventListener("click", () => saveLibraryStrategy().catch((error) => setMessage(error.message)));
  el.libraryStrategyList.addEventListener("click", (event) => {
    const target = event.target.closest("[data-strategy-id]");
    if (!target) return;
    const strategy = state.strategyLibrary.find((item) => item.id === target.dataset.strategyId);
    if (strategy) {
      loadLibraryDraft(strategy);
      setMessage("", "info");
    }
  });

  el.copyRoomButton.addEventListener("click", async () => {
    if (state.roomCode) {
      await navigator.clipboard.writeText(state.roomCode);
      setMessage("房间号已复制。", "success");
    }
  });
  el.readyButton.addEventListener("click", () => setReady(true).catch((error) => setMessage(error.message)));
  el.unreadyButton.addEventListener("click", () => setReady(false).catch((error) => setMessage(error.message)));
  el.applyAnimationButton.addEventListener("click", () => setAnimation().catch((error) => setMessage(error.message)));
  el.startButton.addEventListener("click", () => startGame().catch((error) => setMessage(error.message)));
  el.pauseButton.addEventListener("click", () => roomControl("pause").catch((error) => setMessage(error.message)));
  el.resumeButton.addEventListener("click", () => roomControl("resume").catch((error) => setMessage(error.message)));
  el.dissolveButton.addEventListener("click", () => dissolveRoom().catch((error) => setMessage(error.message)));
  el.saveStrategyButton.addEventListener("click", () => saveRoomStrategy().catch((error) => setMessage(error.message)));
  el.openGamePageButton.addEventListener("click", () => openGamePage());
  el.openStrategyLibraryButton.addEventListener("click", () => {
    window.open("/?view=library", "_blank");
  });

  el.animationRange.addEventListener("input", () => {
    el.animationLabel.textContent = `${el.animationRange.value} ms / 格`;
  });
  el.roomCustomStrategySelect.addEventListener("change", () => {
    const strategy = state.strategyLibrary.find((item) => item.id === el.roomCustomStrategySelect.value);
    state.roomStrategyDirty = true;
    state.roomCustomStrategyId = el.roomCustomStrategySelect.value;
    if (strategy) {
      el.roomCustomStrategyHint.textContent = `待保存：${strategy.name}`;
    }
  });
  el.strategyModeRadios.forEach((radio) => {
    radio.addEventListener("change", () => {
      const custom = radio.value === "custom" && radio.checked;
      if (!radio.checked) return;
      state.roomStrategyDirty = true;
      state.roomStrategyMode = radio.value;
      el.builtinStrategyForm.classList.toggle("hidden", custom);
      el.customStrategyForm.classList.toggle("hidden", !custom);
      syncRoomStrategyControls();
    });
  });
  el.builtinStrategySelect.addEventListener("change", () => {
    state.roomStrategyDirty = true;
    state.roomBuiltinStrategyKey = el.builtinStrategySelect.value;
  });

  window.addEventListener("storage", (event) => {
    if (event.key === strategyLibraryKey) {
      state.strategyLibrary = readStrategyLibrary();
      renderStrategyLibrary();
      syncRoomStrategyControls();
    }
  });
}

ensureStrategyLibrarySeeded();
loadLibraryDraft(state.strategyLibrary[0] || createStrategyDraft());
setupEvents();
renderApp();

if (skipReconnect) {
  setMessage("当前页处于大厅策略库模式，不会自动加入已存在的房间。", "info");
} else {
  reconnectSavedSession().catch((error) => {
    resetClientState(error.message || "未找到可恢复的房间。");
  });
}
