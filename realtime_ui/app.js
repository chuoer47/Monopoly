const state = {
  room: null,
  roomCode: null,
  playerId: null,
  socket: null,
  pingTimer: null,
  reconnectTimer: null,
  suppressReconnect: false,
  editorDirty: false,
  lastAnimatedTurn: null,
};

const sessionKey = "monopoly_realtime_session";
const colorStyles = {
  brown: "#8d5a3b",
  lightblue: "#6ab9d8",
  pink: "#d56c95",
  orange: "#e48b3d",
  red: "#d75652",
  yellow: "#d9b43a",
  green: "#3f9562",
  darkblue: "#2d5596",
};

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
  messageBox: document.getElementById("messageBox"),
  playersList: document.getElementById("playersList"),
  builtinStrategyForm: document.getElementById("builtinStrategyForm"),
  customStrategyForm: document.getElementById("customStrategyForm"),
  builtinStrategySelect: document.getElementById("builtinStrategySelect"),
  customStrategyName: document.getElementById("customStrategyName"),
  customStrategyDescription: document.getElementById("customStrategyDescription"),
  customStrategySource: document.getElementById("customStrategySource"),
  saveStrategyButton: document.getElementById("saveStrategyButton"),
  turnEvents: document.getElementById("turnEvents"),
  systemLogs: document.getElementById("systemLogs"),
  boardMount: document.getElementById("boardMount"),
  rankingTable: document.getElementById("rankingTable"),
  turnInfoLabel: document.getElementById("turnInfoLabel"),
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
  return state.room && state.room.host_player_id === state.playerId;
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
  state.editorDirty = false;
  state.lastAnimatedTurn = null;
  renderRoom();
  setMessage(message, type);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function boardGridPosition(index) {
  if (index === 0) return [10, 10];
  if (index >= 1 && index <= 9) return [10, 10 - index];
  if (index === 10) return [10, 0];
  if (index >= 11 && index <= 19) return [10 - (index - 10), 0];
  if (index === 20) return [0, 0];
  if (index >= 21 && index <= 29) return [0, index - 20];
  if (index === 30) return [0, 10];
  return [index - 30, 10];
}

function tokenPosition(index, slot, boardSize) {
  const cell = boardSize / 11;
  const [row, col] = boardGridPosition(index);
  const baseX = col * cell + cell / 2;
  const baseY = row * cell + cell / 2;
  const offsets = [
    [-16, -16],
    [12, -16],
    [-16, 12],
    [12, 12],
    [-2, -2],
    [26, 26],
  ];
  const [dx, dy] = offsets[slot % offsets.length];
  return [baseX + dx, baseY + dy];
}

function renderPlayers() {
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

function syncStrategyEditor(force = false) {
  const me = currentPlayer();
  if (!me) return;
  const isCustom = me.strategy_mode === "custom";
  el.strategyModeRadios.forEach((radio) => {
    radio.checked = radio.value === me.strategy_mode;
  });
  el.builtinStrategyForm.classList.toggle("hidden", isCustom);
  el.customStrategyForm.classList.toggle("hidden", !isCustom);
  el.builtinStrategySelect.innerHTML = state.room.builtin_strategies.map((item) => {
    return `<option value="${item.key}">${escapeHtml(item.name)} | ${escapeHtml(item.description)}</option>`;
  }).join("");
  el.builtinStrategySelect.value = me.builtin_strategy_key;
  if (force || !state.editorDirty) {
    el.customStrategyName.value = me.custom_strategy_name;
    el.customStrategyDescription.value = me.custom_strategy_description;
    el.customStrategySource.value = me.custom_strategy_source;
  }
}

function renderGame() {
  const game = state.room.game;
  if (!game) {
    el.boardMount.innerHTML = "<div class='log-item'>等待房主开始游戏。</div>";
    el.turnEvents.innerHTML = "<div class='log-item'>等待回合事件。</div>";
    el.systemLogs.innerHTML = "";
    el.rankingTable.innerHTML = "<div class='log-item'>等待开局。</div>";
    el.turnInfoLabel.textContent = "等待开局";
    return;
  }

  el.turnInfoLabel.textContent = game.winner_id ? "游戏结束" : `回合 ${game.turn_number}`;
  el.turnEvents.innerHTML = (game.last_turn?.events || []).map((line) => `<div class="log-item">${escapeHtml(line)}</div>`).join("") || "<div class='log-item'>暂无事件。</div>";
  el.systemLogs.innerHTML = (game.logs || []).map((line) => `<div class="log-item">${escapeHtml(line)}</div>`).join("");
  el.rankingTable.innerHTML = `
    <div class="ranking-box">
      <table>
        <thead>
          <tr><th>玩家</th><th>策略</th><th>现金</th><th>净资产</th><th>状态</th></tr>
        </thead>
        <tbody>
          ${game.ranking.map((item) => `
            <tr>
              <td>${escapeHtml(item["玩家"])}</td>
              <td>${escapeHtml(item["策略"])}</td>
              <td>¥${item["现金"]}</td>
              <td>¥${item["净资产"]}</td>
              <td>${escapeHtml(item["状态"])}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;

  const board = game.board;
  const players = game.players;
  const lastTurn = game.last_turn || {};
  const movedPlayerId = lastTurn.player_id;
  const movedPath = lastTurn.path || [];
  const boardSize = Math.min(760, window.innerWidth < 900 ? window.innerWidth - 88 : 760);
  const finalPositions = Object.fromEntries(players.map((player) => [player.player_id, player.position]));

  const occupancy = {};
  players.forEach((player) => {
    if (!occupancy[player.position]) occupancy[player.position] = [];
    occupancy[player.position].push(player.player_id);
  });

  const tokenPositions = {};
  Object.entries(occupancy).forEach(([index, playerIds]) => {
    playerIds.forEach((playerId, slot) => {
      tokenPositions[playerId] = tokenPosition(Number(index), slot, boardSize);
    });
  });

  let movingPath = [];
  if (movedPlayerId && movedPath.length > 0) {
    const finalSlot = (occupancy[finalPositions[movedPlayerId]] || [movedPlayerId]).indexOf(movedPlayerId);
    movingPath = movedPath.map((index, stepIndex) => tokenPosition(index, stepIndex === movedPath.length - 1 ? finalSlot : 0, boardSize));
  }

  const animateTurn = movingPath.length > 1 && state.lastAnimatedTurn !== game.turn_number;
  const animationDuration = state.room.animation_step_ms * Math.max(1, movingPath.length - 1);
  const keyframes = animateTurn ? `
    @keyframes roomMove {
      ${movingPath.map((point, index) => {
        const percent = Math.round((index / (movingPath.length - 1)) * 100);
        return `${percent}% { left:${point[0]}px; top:${point[1]}px; }`;
      }).join("\n")}
    }
  ` : "";

  const cells = board.map((space) => {
    const [row, col] = boardGridPosition(space.index);
    const owner = players.find((player) => player.player_id === space.owner_id);
    const accent = colorStyles[space.color_group] || "#6b7a90";
    const detail = space.price ? `¥${space.price}` : (space.tax_amount ? `¥${space.tax_amount}` : "");
    const buildingText = space.houses === 5 ? "酒店" : (space.houses ? `${space.houses} 房` : "");
    return `
      <div class="cell" style="grid-row:${row + 1};grid-column:${col + 1};--accent-color:${accent};--owner:${owner ? owner.color : "transparent"};">
        <div class="cell-accent"></div>
        <div class="cell-name">${escapeHtml(space.name)}</div>
        <div class="cell-detail">${escapeHtml(detail)}</div>
        <div class="cell-owner">${escapeHtml(owner ? owner.name : "银行")}</div>
        <div class="cell-build">${escapeHtml(buildingText)}${space.mortgaged ? " / 抵押" : ""}</div>
      </div>
    `;
  }).join("");

  const tokens = players.map((player) => {
    const finalPoint = tokenPositions[player.player_id];
    const startPoint = animateTurn && player.player_id === movedPlayerId ? movingPath[0] : finalPoint;
    const style = [
      `left:${startPoint[0]}px`,
      `top:${startPoint[1]}px`,
      `background:${player.color}`,
      `opacity:${player.bankrupt ? 0.45 : 1}`,
    ];
    if (animateTurn && player.player_id === movedPlayerId) {
      style.push(`animation: roomMove ${animationDuration}ms linear forwards`);
    }
    return `<div class="token" style="${style.join(";")}">${player.bankrupt ? "X" : player.token}</div>`;
  }).join("");

  const currentPlayer = players.find((player) => player.player_id === game.current_player_id);
  const boardLabel = game.winner_id ? "游戏结束" : `当前行动：${currentPlayer ? currentPlayer.name : "-"}`;
  el.boardMount.innerHTML = `
    <style>${keyframes}</style>
    <div class="board-wrap">
      <div class="board" style="width:${boardSize}px;height:${boardSize}px;">
        ${cells}
        <div class="center-panel">
          <h3>MONOPOLY LIVE</h3>
          <p>${escapeHtml(boardLabel)}</p>
          <p>总回合：${game.turn_number}</p>
          <p>服务端自动推进，所有客户端实时同步。</p>
        </div>
        ${tokens}
      </div>
    </div>
  `;

  state.lastAnimatedTurn = game.turn_number;
}

function renderRoom() {
  if (!state.room) {
    el.authPanel.classList.remove("hidden");
    el.roomPanel.classList.add("hidden");
    el.connectionBadge.textContent = "未连接";
    return;
  }

  el.authPanel.classList.add("hidden");
  el.roomPanel.classList.remove("hidden");
  el.connectionBadge.textContent = state.socket && state.socket.readyState === WebSocket.OPEN ? "已连接" : "连接中";
  el.roomCodeLabel.textContent = state.room.room_code;
  const statusMap = {
    lobby: "大厅中",
    running: "进行中",
    paused: "已暂停",
    finished: "已结束",
  };
  el.roomStatusLabel.textContent = `状态：${statusMap[state.room.status] || state.room.status}`;
  el.animationRange.value = state.room.animation_step_ms;
  el.animationLabel.textContent = `${state.room.animation_step_ms} ms / 格`;

  renderPlayers();
  syncStrategyEditor();
  renderGame();

  const me = currentPlayer();
  const lobby = state.room.status === "lobby";
  const host = isHost();

  el.readyButton.disabled = !lobby || !me || me.ready;
  el.unreadyButton.disabled = !lobby || !me || !me.ready;
  el.saveStrategyButton.disabled = !lobby;
  el.applyAnimationButton.disabled = !host;
  el.startButton.disabled = !host || !lobby;
  el.pauseButton.disabled = !host || state.room.status !== "running";
  el.resumeButton.disabled = !host || state.room.status !== "paused";
  el.dissolveButton.disabled = !host;
}

async function createRoom() {
  const payload = await request("/api/rooms/create", { player_name: el.createName.value.trim() || "玩家" });
  state.suppressReconnect = false;
  state.room = payload.room;
  state.roomCode = payload.room_code;
  state.playerId = payload.player_id;
  state.editorDirty = false;
  saveSession();
  setMessage("", "info");
  renderRoom();
  connectSocket();
}

async function joinRoom() {
  const roomCode = el.joinRoomCode.value.trim().toUpperCase();
  const payload = await request(`/api/rooms/${roomCode}/join`, { player_name: el.joinName.value.trim() || "玩家" });
  state.suppressReconnect = false;
  state.room = payload.room;
  state.roomCode = payload.room_code;
  state.playerId = payload.player_id;
  state.editorDirty = false;
  saveSession();
  setMessage("", "info");
  renderRoom();
  connectSocket();
}

async function reconnectSavedSession() {
  const saved = loadSession();
  if (!saved) return;
  const payload = await request(`/api/rooms/${saved.roomCode}/reconnect`, { player_id: saved.playerId });
  state.suppressReconnect = false;
  state.room = payload.room;
  state.roomCode = payload.room_code;
  state.playerId = payload.player_id;
  state.editorDirty = false;
  setMessage("", "info");
  renderRoom();
  connectSocket();
}

async function saveStrategy() {
  const mode = el.strategyModeRadios.find((radio) => radio.checked)?.value || "builtin";
  await request(`/api/rooms/${state.roomCode}/strategy`, {
    player_id: state.playerId,
    strategy_mode: mode,
    builtin_strategy_key: el.builtinStrategySelect.value,
    custom_strategy_name: el.customStrategyName.value.trim() || "我的自定义策略",
    custom_strategy_description: el.customStrategyDescription.value.trim() || "网页编写的自定义托管策略。",
    custom_strategy_source: el.customStrategySource.value,
  });
  state.editorDirty = false;
  setMessage("策略已保存。", "success");
}

async function setReady(ready) {
  await request(`/api/rooms/${state.roomCode}/ready`, { player_id: state.playerId, ready });
}

async function setAnimation() {
  await request(`/api/rooms/${state.roomCode}/animation`, {
    player_id: state.playerId,
    animation_step_ms: Number(el.animationRange.value),
  });
  setMessage("配速已更新。", "success");
}

async function roomControl(action) {
  await request(`/api/rooms/${state.roomCode}/${action}`, { player_id: state.playerId });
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
    if (state.reconnectTimer) {
      clearTimeout(state.reconnectTimer);
      state.reconnectTimer = null;
    }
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
      renderRoom();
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
  el.copyRoomButton.addEventListener("click", async () => {
    if (state.roomCode) {
      await navigator.clipboard.writeText(state.roomCode);
      setMessage("房间号已复制。", "success");
    }
  });
  el.readyButton.addEventListener("click", () => setReady(true).catch((error) => setMessage(error.message)));
  el.unreadyButton.addEventListener("click", () => setReady(false).catch((error) => setMessage(error.message)));
  el.saveStrategyButton.addEventListener("click", () => saveStrategy().catch((error) => setMessage(error.message)));
  el.applyAnimationButton.addEventListener("click", () => setAnimation().catch((error) => setMessage(error.message)));
  el.startButton.addEventListener("click", () => roomControl("start").catch((error) => setMessage(error.message)));
  el.pauseButton.addEventListener("click", () => roomControl("pause").catch((error) => setMessage(error.message)));
  el.resumeButton.addEventListener("click", () => roomControl("resume").catch((error) => setMessage(error.message)));
  el.dissolveButton.addEventListener("click", () => dissolveRoom().catch((error) => setMessage(error.message)));

  el.animationRange.addEventListener("input", () => {
    el.animationLabel.textContent = `${el.animationRange.value} ms / 格`;
  });

  el.strategyModeRadios.forEach((radio) => {
    radio.addEventListener("change", () => {
      const custom = radio.value === "custom" && radio.checked;
      el.builtinStrategyForm.classList.toggle("hidden", custom);
      el.customStrategyForm.classList.toggle("hidden", !custom);
      state.editorDirty = true;
    });
  });

  [el.builtinStrategySelect, el.customStrategyName, el.customStrategyDescription, el.customStrategySource].forEach((node) => {
    node.addEventListener("input", () => {
      state.editorDirty = true;
    });
  });
}

setupEvents();
renderRoom();
reconnectSavedSession().catch((error) => {
  resetClientState(error.message || "未找到可恢复的房间。");
});
