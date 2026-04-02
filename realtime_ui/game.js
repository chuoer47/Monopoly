const state = {
  room: null,
  roomCode: null,
  playerId: null,
  socket: null,
  pingTimer: null,
  reconnectTimer: null,
  suppressReconnect: false,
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
  gameSummaryText: document.getElementById("gameSummaryText"),
  backToLobbyButton: document.getElementById("backToLobbyButton"),
  roomCodeLabel: document.getElementById("roomCodeLabel"),
  roomStatusLabel: document.getElementById("roomStatusLabel"),
  turnInfoLabel: document.getElementById("turnInfoLabel"),
  currentPlayerLabel: document.getElementById("currentPlayerLabel"),
  animationRange: document.getElementById("animationRange"),
  animationLabel: document.getElementById("animationLabel"),
  applyAnimationButton: document.getElementById("applyAnimationButton"),
  pauseButton: document.getElementById("pauseButton"),
  resumeButton: document.getElementById("resumeButton"),
  dissolveButton: document.getElementById("dissolveButton"),
  messageBox: document.getElementById("messageBox"),
  boardMount: document.getElementById("boardMount"),
  rankingTable: document.getElementById("rankingTable"),
  playersList: document.getElementById("playersList"),
  turnEvents: document.getElementById("turnEvents"),
  systemLogs: document.getElementById("systemLogs"),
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

function setMessage(text = "", type = "error") {
  const colorMap = {
    success: "var(--success)",
    info: "var(--muted)",
    error: "var(--danger)",
  };
  el.messageBox.textContent = text;
  el.messageBox.style.color = colorMap[type] || colorMap.error;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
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
  if (!state.room?.game) {
    el.playersList.innerHTML = "<div class='log-item'>等待玩家数据。</div>";
    return;
  }

  const currentId = state.room.game.current_player_id;
  el.playersList.innerHTML = state.room.game.players.map((player) => {
    const active = player.player_id === currentId ? " active-player-row" : "";
    return `
      <div class="player-row compact-player-row${active}">
        <div>
          <strong>${escapeHtml(player.name)}</strong>
          <div>${player.bankrupt ? "已破产" : "存活"}</div>
        </div>
        <div>
          <div class="status-chip ${player.in_jail ? "offline" : ""}">${player.in_jail ? "监狱中" : "行动中"}</div>
        </div>
        <div>
          <div>现金 ¥${player.cash}</div>
          <div>净资产 ¥${player.net_worth}</div>
        </div>
      </div>
    `;
  }).join("");
}

function renderRanking(game) {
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
}

function renderLogs(game) {
  el.turnEvents.innerHTML = (game.last_turn?.events || [])
    .map((line) => `<div class="log-item">${escapeHtml(line)}</div>`)
    .join("") || "<div class='log-item'>暂无回合事件。</div>";
  el.systemLogs.innerHTML = (game.logs || [])
    .map((line) => `<div class="log-item">${escapeHtml(line)}</div>`)
    .join("") || "<div class='log-item'>暂无系统日志。</div>";
}

function renderBoard(game) {
  const board = game.board;
  const players = game.players;
  const lastTurn = game.last_turn || {};
  const movedPlayerId = lastTurn.player_id;
  const movedPath = lastTurn.path || [];
  const boardSize = Math.min(760, window.innerWidth < 1080 ? window.innerWidth - 56 : 760);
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
          <p>独立对局页只渲染棋盘与日志，不再刷新大厅布局。</p>
        </div>
        ${tokens}
      </div>
    </div>
  `;

  el.currentPlayerLabel.textContent = boardLabel;
  state.lastAnimatedTurn = game.turn_number;
}

function renderGame() {
  if (!state.room) {
    el.gameSummaryText.textContent = "未找到房间信息。";
    el.boardMount.innerHTML = "<div class='log-item'>请返回大厅重新进入房间。</div>";
    el.turnEvents.innerHTML = "";
    el.systemLogs.innerHTML = "";
    el.rankingTable.innerHTML = "";
    el.playersList.innerHTML = "";
    return;
  }

  const me = currentPlayer();
  const host = isHost();
  const game = state.room.game;

  el.connectionBadge.textContent = state.socket && state.socket.readyState === WebSocket.OPEN ? "已连接" : "连接中";
  el.roomCodeLabel.textContent = state.room.room_code;
  el.roomStatusLabel.textContent = roomStatusLabel(state.room.status);
  el.turnInfoLabel.textContent = game ? `第 ${game.turn_number} 回合` : "等待开局";
  el.animationRange.value = state.room.animation_step_ms;
  el.animationLabel.textContent = `${state.room.animation_step_ms} ms / 格`;
  el.applyAnimationButton.disabled = !host;
  el.pauseButton.disabled = !host || state.room.status !== "running";
  el.resumeButton.disabled = !host || state.room.status !== "paused";
  el.dissolveButton.disabled = !host;

  if (!game) {
    el.gameSummaryText.textContent = `房间 ${state.room.room_code} 尚未开局。`;
    el.boardMount.innerHTML = "<div class='log-item'>等待房主开始游戏。</div>";
    el.turnEvents.innerHTML = "<div class='log-item'>等待回合事件。</div>";
    el.systemLogs.innerHTML = "";
    el.rankingTable.innerHTML = "<div class='log-item'>等待资产榜。</div>";
    el.playersList.innerHTML = state.room.players.map((player) => (
      `<div class="player-row compact-player-row"><div><strong>${escapeHtml(player.name)}</strong><div>${player.player_id === state.room.host_player_id ? "房主" : "玩家"}</div></div><div><div class="status-chip ${player.ready ? "ready" : ""}">${player.ready ? "已准备" : "未准备"}</div></div><div><div>${player.connected ? "在线" : "离线"}</div></div></div>`
    )).join("");
    return;
  }

  const current = game.players.find((player) => player.player_id === game.current_player_id);
  el.gameSummaryText.textContent = game.winner_id
    ? `胜者：${game.players.find((player) => player.player_id === game.winner_id)?.name || "-"}`
    : `当前行动：${current ? current.name : "-"}`;

  renderBoard(game);
  renderRanking(game);
  renderLogs(game);
  renderPlayers();

  if (me && me.bankrupt) {
    setMessage("你已破产，当前页面切换为观战模式。", "info");
  }
}

async function reconnectSavedSession() {
  const query = new URLSearchParams(window.location.search);
  const roomCode = query.get("roomCode");
  const playerId = query.get("playerId");
  if (roomCode && playerId) {
    state.roomCode = roomCode.toUpperCase();
    state.playerId = playerId;
    saveSession();
  } else {
    const saved = loadSession();
    if (!saved) {
      throw new Error("未找到房间信息。");
    }
    state.roomCode = saved.roomCode;
    state.playerId = saved.playerId;
  }

  const payload = await request(`/api/rooms/${state.roomCode}/reconnect`, { player_id: state.playerId });
  state.room = payload.room;
  renderGame();
  connectSocket();
}

async function setAnimation() {
  const response = await request(`/api/rooms/${state.roomCode}/animation`, {
    player_id: state.playerId,
    animation_step_ms: Number(el.animationRange.value),
  });
  state.room = response.room;
  renderGame();
  setMessage("动画配速已更新。", "success");
}

async function roomControl(action) {
  const response = await request(`/api/rooms/${state.roomCode}/${action}`, { player_id: state.playerId });
  if (response.room) {
    state.room = response.room;
    renderGame();
  }
}

async function dissolveRoom() {
  if (!isHost()) {
    throw new Error("只有房主可以解散房间。");
  }
  const confirmed = window.confirm("确定解散房间吗？所有玩家都会被踢回大厅。");
  if (!confirmed) return;
  await request(`/api/rooms/${state.roomCode}/dissolve`, { player_id: state.playerId });
  state.suppressReconnect = true;
  closeSocket();
  clearSession();
  state.room = null;
  renderGame();
  setMessage("房间已解散。", "success");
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
      renderGame();
      return;
    }
    if (payload.type === "room_closed") {
      state.suppressReconnect = true;
      clearSession();
      state.room = null;
      closeSocket();
      renderGame();
      setMessage(payload.reason || "房间已关闭。");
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
        clearSession();
        state.room = null;
        renderGame();
        setMessage(error.message || "重连失败。");
      });
    }, 1800);
  };
}

function setupEvents() {
  el.backToLobbyButton.addEventListener("click", () => {
    window.location.assign("/");
  });
  el.applyAnimationButton.addEventListener("click", () => setAnimation().catch((error) => setMessage(error.message)));
  el.pauseButton.addEventListener("click", () => roomControl("pause").catch((error) => setMessage(error.message)));
  el.resumeButton.addEventListener("click", () => roomControl("resume").catch((error) => setMessage(error.message)));
  el.dissolveButton.addEventListener("click", () => dissolveRoom().catch((error) => setMessage(error.message)));
  el.animationRange.addEventListener("input", () => {
    el.animationLabel.textContent = `${el.animationRange.value} ms / 格`;
  });
}

setupEvents();
renderGame();
reconnectSavedSession().catch((error) => {
  clearSession();
  state.room = null;
  renderGame();
  setMessage(error.message || "未找到可恢复的房间。");
});
