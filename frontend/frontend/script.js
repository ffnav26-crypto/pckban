// DOM Elements
const characterGrid = document.getElementById("characterGrid")
const phaseIndicator = document.getElementById("phaseIndicator")
const turnIndicator = document.getElementById("turnIndicator")
const teamAPicks = document.getElementById("teamAPicks")
const teamBPicks = document.getElementById("teamBPicks")
const bannedList = document.getElementById("bannedList")
const resetBtn = document.getElementById("resetBtn")
const startBtn = document.getElementById("startBtn")
const coinBtn = document.getElementById("coinBtn")
const coinModal = document.getElementById("coinModal")
const coin = document.getElementById("coin")
const coinResult = document.getElementById("coinResult")
const timerDisplay = document.getElementById("timerDisplay")
const readyBtnA = document.getElementById("readyBtnA")
const readyBtnB = document.getElementById("readyBtnB")
const completeModal = document.getElementById("completeModal")
const newDraftBtn = document.getElementById("newDraftBtn")

let currentState = {}
let CHARACTER_DATA = {}
let CHARACTERS = []
const socket = io()

// Initialize
function init() {
  const role = localStorage.getItem('draftRole');
  const password = localStorage.getItem('draftPassword');
  const userEnteredId = localStorage.getItem('enteredId');
  const roomIdFromUrl = window.location.pathname.split('/').pop();

  if (!role || !password) {
      window.location.href = '/';
      return;
  }

  // Show/hide buttons based on role
  if (role === 'admin') {
      if (resetBtn) resetBtn.classList.remove('hidden');
      if (coinBtn) coinBtn.classList.remove('hidden');
      if (startBtn) startBtn.classList.remove('hidden');
      if (newDraftBtn) newDraftBtn.classList.remove('hidden');
  } else if (role === 'team_a') {
      if (readyBtnA) readyBtnA.classList.remove('hidden');
  } else if (role === 'team_b') {
      if (readyBtnB) readyBtnB.classList.remove('hidden');
  }

  fetch('/api/characters')
    .then(res => res.json())
    .then(data => {
      CHARACTER_DATA = {}
      CHARACTERS = []
      data.forEach(char => {
        CHARACTERS.push(char.id)
        CHARACTER_DATA[char.id] = char
      })
      renderCharacterGrid()
      setupEventListeners()
      
      socket.emit("join_room", { 
          room_id: userEnteredId, 
          password: password,
          actual_room_id: roomIdFromUrl
      })
    })
    .catch(err => console.error(err))
}

function updateUI(state) {
  currentState = state
  const role = localStorage.getItem('draftRole');

  // Show admin settings button if admin
  const settingsBtn = document.getElementById('adminSettingsBtn');
  if (role === 'admin' && settingsBtn) {
      settingsBtn.style.display = 'block';
      // Pre-fill modal if it's the first time
      if (!document.getElementById('editTaId').value) {
          document.getElementById('editTaId').value = state.auth.team_a.id;
          document.getElementById('editTaPass').value = state.auth.team_a.pass;
          document.getElementById('editTbId').value = state.auth.team_b.id;
          document.getElementById('editTbPass').value = state.auth.team_b.pass;
          document.getElementById('editSpecId').value = state.auth.spectator.id;
      }
  }

  // Update names
  if (document.getElementById('teamAName')) document.getElementById('teamAName').textContent = state.auth.team_a.name || "TEAM A";
  if (document.getElementById('teamBName')) document.getElementById('teamBName').textContent = state.auth.team_b.name || "TEAM B";

  // Update ready status
  if (document.getElementById('teamAReady')) document.getElementById('teamAReady').textContent = state.ready.A ? "✅ Ready" : "❌ Not Ready";
  if (document.getElementById('teamBReady')) document.getElementById('teamBReady').textContent = state.ready.B ? "✅ Ready" : "❌ Not Ready";
  
  if (state.ready.A && readyBtnA) readyBtnA.classList.add('hidden');
  if (state.ready.B && readyBtnB) readyBtnB.classList.add('hidden');

  // Update timer
  if (timerDisplay) timerDisplay.textContent = state.active ? `${state.timer}s` : "--";

  // Update phase indicator
  if (phaseIndicator) {
      if (!state.active && state.phase !== 'complete') {
        phaseIndicator.textContent = "WAITING TO START"
        phaseIndicator.style.color = "#ff8c00"
      } else if (state.phase === "ban") {
        phaseIndicator.textContent = "🚫 BAN PHASE"
        phaseIndicator.style.color = "#ff3864"
      } else if (state.phase === "pick") {
        phaseIndicator.textContent = "✓ PICK PHASE"
        phaseIndicator.style.color = "#00d4ff"
      } else if (state.phase === "complete") {
        phaseIndicator.textContent = "🎉 DRAFT COMPLETE"
        phaseIndicator.style.color = "#4ecca3"
        showCompleteModal()
      }
  }

  // Update turn indicator
  if (turnIndicator) {
      const teamName = state.current_team === "A" ? (state.auth.team_a.name || "Team A") : (state.auth.team_b.name || "Team B")
      turnIndicator.textContent = state.active ? `${teamName} - Turn ${state.turn_number}` : "Waiting for Admin to Start";
      turnIndicator.style.color = state.current_team === "A" ? "#00d4ff" : "#ff3864"
  }

  // Update banned characters display on teams
  updateTeamBans(state.banned_chars)

  // Update character cards
  document.querySelectorAll(".character-card").forEach((card) => {
    const charName = card.dataset.character
    const isDisabled = !state.active ||
      state.banned_chars.includes(charName) ||
      state.team_a_picks.includes(charName) ||
      state.team_b_picks.includes(charName)

    if (isDisabled) card.classList.add("disabled");
    else card.classList.remove("disabled");
  })

  if (teamAPicks) updateTeamPicks("A", state.team_a_picks, teamAPicks)
  if (teamBPicks) updateTeamPicks("B", state.team_b_picks, teamBPicks)
  if (bannedList) updateBannedList(state.banned_chars)
}

function handleCharacterClick(character) {
  const roomId = window.location.pathname.split('/').pop();
  if (!currentState.active) return;
  const role = localStorage.getItem('draftRole');
  const currentTeam = currentState.current_team === 'A' ? 'team_a' : 'team_b';
  if (role !== currentTeam) return;
  if (currentState.banned_chars.includes(character) || currentState.team_a_picks.includes(character) || currentState.team_b_picks.includes(character)) return;
  if (currentState.phase === "ban") socket.emit("ban_character", { room_id: roomId, character });
  else if (currentState.phase === "pick") socket.emit("pick_character", { room_id: roomId, character });
}

function getCharacterImageURL(characterName) {
  return CHARACTER_DATA[characterName]?.image || `/characters/${characterName}.png`
}

function createCharacterCard(characterName) {
  const card = document.createElement("div")
  card.className = "character-card"
  card.dataset.character = characterName
  const img = document.createElement("img")
  img.className = "character-img"
  img.src = getCharacterImageURL(characterName)
  img.alt = characterName
  const name = document.createElement("div")
  name.className = "character-name"
  name.textContent = characterName.charAt(0).toUpperCase() + characterName.slice(1)
  card.appendChild(img)
  card.appendChild(name)
  card.addEventListener("click", () => handleCharacterClick(characterName))
  return card
}

function renderCharacterGrid() {
  if (!characterGrid) return;
  characterGrid.innerHTML = ""
  CHARACTERS.forEach((char) => characterGrid.appendChild(createCharacterCard(char)));
}

function updateTeamPicks(team, picks, container) {
  container.innerHTML = ""
  picks.forEach((char) => {
    const pickCard = document.createElement("div")
    pickCard.className = "pick-card"
    pickCard.innerHTML = `<img src="${getCharacterImageURL(char)}" alt="${char}"><div class="pick-name">${char.charAt(0).toUpperCase() + char.slice(1)}</div>`
    container.appendChild(pickCard)
  })
}

function updateBannedList(banned) {
  if (!bannedList) return;
  if (banned.length === 0) {
    bannedList.innerHTML = '<p class="empty-state">No characters banned yet</p>'
    return
  }
  bannedList.innerHTML = ""
  banned.forEach((char) => {
    const bannedCard = document.createElement("div")
    bannedCard.className = "banned-card"
    bannedCard.innerHTML = `<img src="${getCharacterImageURL(char)}" alt="${char}"><div class="banned-name">${char.charAt(0).toUpperCase() + char.slice(1)}</div>`
    bannedList.appendChild(bannedCard)
  })
}

function updateTeamBans(banned) {
  const teamABans = document.getElementById("teamABans");
  const teamABansList = document.getElementById("teamABansList");
  const teamBBans = document.getElementById("teamBBans");
  const teamBBansList = document.getElementById("teamBBansList");
  
  if (banned.length === 0) {
    if (teamABans) teamABans.style.display = "none";
    if (teamBBans) teamBBans.style.display = "none";
    return;
  }
  
  if (teamABans && teamABansList) {
    teamABans.style.display = "block";
    teamABansList.innerHTML = banned.map(char => `<div style="display: flex; flex-direction: column; align-items: center;"><img src="${getCharacterImageURL(char)}" style="width: 40px; height: 40px; border-radius: 5px;"><span style="font-size: 0.7rem; margin-top: 2px;">${char.slice(0, 3)}</span></div>`).join("");
  }
  
  if (teamBBans && teamBBansList) {
    teamBBans.style.display = "block";
    teamBBansList.innerHTML = banned.map(char => `<div style="display: flex; flex-direction: column; align-items: center;"><img src="${getCharacterImageURL(char)}" style="width: 40px; height: 40px; border-radius: 5px;"><span style="font-size: 0.7rem; margin-top: 2px;">${char.slice(0, 3)}</span></div>`).join("");
  }
}

function showCompleteModal() {
  if (!completeModal) return;
  const finalTeamA = document.getElementById("finalTeamA")
  const finalTeamB = document.getElementById("finalTeamB")
  if (finalTeamA) finalTeamA.innerHTML = createFinalTeamHTML(currentState.team_a_picks)
  if (finalTeamB) finalTeamB.innerHTML = createFinalTeamHTML(currentState.team_b_picks)
  completeModal.classList.remove("hidden")
}

function createFinalTeamHTML(picks) {
  return `<div class="final-team-list">${picks.map(char => `<div class="final-char"><img src="${getCharacterImageURL(char)}" alt="${char}"><span>${char.charAt(0).toUpperCase() + char.slice(1)}</span></div>`).join('')}</div>`
}

function setupEventListeners() {
  const roomId = window.location.pathname.split('/').pop();
  socket.on("state_update", (state) => updateUI(state))
  socket.on("error", (d) => alert(d.message));
  socket.on("coin_flip_result", (result) => showCoinFlipResult(result));
  socket.on('spectator_count', (data) => {
      const countEl = document.getElementById('liveSpectatorCount');
      if (countEl) countEl.innerText = data.count;
  });

  if (readyBtnA) readyBtnA.onclick = () => socket.emit("team_ready", { room_id: roomId, role: 'team_a' });
  if (readyBtnB) readyBtnB.onclick = () => socket.emit("team_ready", { room_id: roomId, role: 'team_b' });
  if (coinBtn) coinBtn.onclick = () => socket.emit("flip_coin", { room_id: roomId });
  if (startBtn) startBtn.onclick = () => socket.emit("start_draft", { room_id: roomId });
  if (resetBtn) resetBtn.onclick = () => { if (confirm("Are you sure?")) socket.emit("reset_draft", { room_id: roomId }); };
  if (newDraftBtn) newDraftBtn.onclick = () => socket.emit("start_draft", { room_id: roomId });
}

function toggleAdminSettingsModal() {
    const modal = document.getElementById('adminSettingsModal');
    if (modal) modal.classList.toggle('hidden');
}

function saveAdminSettings() {
    const roomId = window.location.pathname.split('/').pop();
    const data = {
        room_id: roomId,
        ta_id: document.getElementById('editTaId').value,
        ta_pass: document.getElementById('editTaPass').value,
        tb_id: document.getElementById('editTbId').value,
        tb_pass: document.getElementById('editTbPass').value,
        spec_id: document.getElementById('editSpecId').value
    };
    
    // Send separate updates for each type as per backend implementation
    socket.emit('update_room_auth', { room_id: roomId, type: 'team_a', id: data.ta_id, pass: data.ta_pass });
    socket.emit('update_room_auth', { room_id: roomId, type: 'team_b', id: data.tb_id, pass: data.tb_pass });
    socket.emit('update_room_auth', { room_id: roomId, type: 'spectator', id: data.spec_id });
    
    toggleAdminSettingsModal();
}

function showCoinFlipResult(result) {
  if (!coinModal || !coin || !coinResult) return;
  
  // Update coin with team names
  const coinHeads = document.getElementById("coinHeads");
  const coinTails = document.getElementById("coinTails");
  const coinTeamA = document.getElementById("coinTeamA");
  const coinTeamB = document.getElementById("coinTeamB");
  
  if (coinHeads) coinHeads.textContent = currentState.auth.team_a.name ? currentState.auth.team_a.name.slice(0, 3).toUpperCase() : "A";
  if (coinTails) coinTails.textContent = currentState.auth.team_b.name ? currentState.auth.team_b.name.slice(0, 3).toUpperCase() : "B";
  if (coinTeamA) coinTeamA.textContent = currentState.auth.team_a.name || "TEAM A";
  if (coinTeamB) coinTeamB.textContent = currentState.auth.team_b.name || "TEAM B";
  
  coinModal.classList.remove("hidden");
  coin.classList.add("flipping");
  
  setTimeout(() => {
    coin.classList.remove("flipping");
    const winner = result.winner;
    const winnerName = winner === 'A' ? currentState.auth.team_a.name : currentState.auth.team_b.name;
    const loserName = winner === 'A' ? currentState.auth.team_b.name : currentState.auth.team_a.name;
    
    coinResult.innerHTML = `<span>${winnerName} wins the toss!<br>Ban & Pick First</span>`;
    coinResult.classList.remove("hidden");
    
    // Show winner picture
    const winnerPic = document.getElementById("winnerPic");
    const winnerImage = document.getElementById("winnerImage");
    const winnerNameDiv = document.getElementById("winnerName");
    
    if (winnerPic && winnerImage) {
      winnerNameDiv.textContent = `${winnerName} WILL BAN & PICK FIRST`;
      winnerNameDiv.style.color = winner === 'A' ? '#00d4ff' : '#ff3864';
      winnerImage.src = `data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='200' height='150'%3E%3Crect fill='%23222' width='200' height='150'/%3E%3Ctext x='50%25' y='50%25' text-anchor='middle' dy='.3em' fill='%23${winner === 'A' ? '00d4ff' : 'ff3864'}' font-size='48' font-weight='bold'%3E${winnerName}%3C/text%3E%3C/svg%3E`;
      winnerPic.style.display = "block";
    }
    
    setTimeout(() => {
      coinModal.classList.add("hidden");
      coinResult.classList.add("hidden");
      coin.style.transform = winner === 'A' ? 'rotateY(0deg)' : 'rotateY(180deg)';
    }, 3000);
  }, 3000);
}

init()