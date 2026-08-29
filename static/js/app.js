const $ = (sel) => document.querySelector(sel);

const screens = {
  start: $("#start-screen"),
  game: $("#game-screen"),
  results: $("#results-screen"),
};

const els = {
  btnRandom: $("#btn-random"),
  btnCustom: $("#btn-custom"),
  customWord: $("#custom-word"),
  guessForm: $("#guess-form"),
  guessInput: $("#guess-input"),
  guessNumber: $("#guess-number"),
  btnMenu: $("#btn-menu"),
  menuDropdown: $("#menu-dropdown"),
  btnHint: $("#btn-hint"),
  btnGiveUp: $("#btn-giveup"),
  feedback: $("#feedback"),
  guessList: $("#guess-list"),
  emptyState: $("#empty-state"),
  resultsHeading: $("#results-heading"),
  resultsWord: $("#results-word"),
  resultsStats: $("#results-stats"),
  resultsGuesses: $("#results-guesses"),
  btnPlayAgain: $("#btn-play-again"),
  btnCustomAgain: $("#btn-custom-again"),
  confirmDialog: $("#confirm-dialog"),
  confirmTitle: $("#confirm-title"),
  confirmBody: $("#confirm-body"),
  confirmCancel: $("#confirm-cancel"),
  confirmOk: $("#confirm-ok"),
  vocabInfo: $("#vocab-info"),
  difficultyOptions: $("#difficulty-options"),
};

const DIFFICULTY_STORAGE_KEY = "clueless-difficulty";
let gameId = null;
let gameState = "ongoing";
let bestDistance = null;
let confirmAction = null;
let selectedDifficulty = localStorage.getItem(DIFFICULTY_STORAGE_KEY) || "easy";
let difficultyCatalog = [];

function showScreen(name) {
  Object.entries(screens).forEach(([key, el]) => {
    el.classList.toggle("hidden", key !== name);
  });
}

function capitalize(word) {
  return word.charAt(0).toUpperCase() + word.slice(1);
}

function barColor(distance) {
  if (distance <= 300) return "green";
  if (distance <= 1500) return "orange";
  return "red";
}

function barWidth(distance) {
  if (distance > 3000) return 1;
  const t = Math.max(0, Math.min(1, (3000 - distance) / 3000));
  return 1 + 99 * Math.pow(t, 3.5);
}

function renderGuessRow(guess, showMarker = false) {
  const row = document.createElement("div");
  row.className = "guess-row";

  const bar = document.createElement("div");
  bar.className = `guess-bar ${barColor(guess.distance)}`;
  bar.style.width = `${barWidth(guess.distance)}%`;

  const content = document.createElement("div");
  content.className = "guess-content";

  const wordSpan = document.createElement("span");
  wordSpan.className = "guess-word";
  if (guess.isHint) {
    const badge = document.createElement("span");
    badge.className = "hint-badge";
    badge.textContent = "💡";
    wordSpan.appendChild(badge);
  }
  wordSpan.appendChild(document.createTextNode(capitalize(guess.word)));

  const distSpan = document.createElement("span");
  distSpan.className = "guess-distance";
  distSpan.textContent = guess.distance;

  content.append(wordSpan, distSpan);
  row.append(bar, content);

  if (showMarker && guess.distance === bestDistance) {
    const marker = document.createElement("span");
    marker.className = "marker";
    marker.textContent = "▼";
    row.appendChild(marker);
  }

  return row;
}

function renderGuessList(container, guesses, showMarker = false) {
  container.innerHTML = "";
  guesses.forEach((guess) => {
    container.appendChild(renderGuessRow(guess, showMarker));
  });
}

function showFeedback(message, type = "error") {
  els.feedback.textContent = message;
  els.feedback.className = `feedback ${type}`;
  els.feedback.classList.remove("hidden");
}

function hideFeedback() {
  els.feedback.classList.add("hidden");
}

function updateGameUI(data) {
  gameState = data.state;
  bestDistance = data.bestDistance;
  const guesses = data.guesses || [];

  els.guessNumber.textContent = `#${guesses.filter((g) => !g.isHint).length + 1}`;
  els.emptyState.classList.toggle("hidden", guesses.length > 0);
  renderGuessList(els.guessList, guesses, true);

  const hintLabel =
    data.hintCost > 0 ? `Hint (+${data.hintCost} guesses)` : "Hint";
  els.btnHint.textContent = hintLabel;

  if (gameState !== "ongoing") {
    setTimeout(() => showResults(data), 800);
  }
}

function showResults(data) {
  const won = data.state === "won";
  els.resultsHeading.textContent = won
    ? "You got it! The word was"
    : "No luck this time. The word was";
  els.resultsWord.textContent = capitalize(data.secretWord);
  els.resultsWord.classList.toggle("lost", !won);

  const guessText = `${data.guessCount} guess${data.guessCount === 1 ? "" : "es"}`;
  const hintText =
    data.hintCount > 0
      ? ` · ${data.hintCount} hint${data.hintCount === 1 ? "" : "s"}`
      : "";
  els.resultsStats.textContent = `${guessText}${hintText}`;

  renderGuessList(els.resultsGuesses, data.guesses || []);
  showScreen("results");
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Request failed");
  }
  return data;
}

async function startGame(word = null, difficulty = selectedDifficulty) {
  hideFeedback();
  els.btnRandom.disabled = true;
  els.btnCustom.disabled = true;

  try {
    showFeedback("Loading…", "loading");
    const data = await api("/api/game/new", {
      method: "POST",
      body: JSON.stringify({ word, difficulty }),
    });
    selectedDifficulty = data.difficulty || difficulty;
    localStorage.setItem(DIFFICULTY_STORAGE_KEY, selectedDifficulty);
    gameId = data.gameId;
    hideFeedback();
    showScreen("game");
    els.guessInput.value = "";
    els.guessInput.focus();
    updateGameUI(data);
  } catch (err) {
    showFeedback(errorMessage(err.message));
  } finally {
    els.btnRandom.disabled = false;
    els.btnCustom.disabled = false;
  }
}

function errorMessage(code) {
  const map = {
    WORD_NOT_FOUND: "Sorry, we don't know this word.",
    DUPLICATE: "You've already guessed that word.",
    GAME_NOT_FOUND: "Game not found. Start a new one.",
    GAME_FINISHED: "This game is already over.",
    NO_HINTS_LEFT: "No more hints available.",
    "Word not in vocabulary": "That word isn't in our dictionary. Try another.",
    WORD_NOT_ALLOWED_FOR_DIFFICULTY:
      "That word isn't available on this difficulty. Try Easy or Medium, or pick another word.",
    INVALID_DIFFICULTY: "Invalid difficulty selected.",
  };
  return map[code] || code;
}

async function submitGuess(word) {
  if (!gameId || gameState !== "ongoing") return;

  hideFeedback();
  showFeedback("Calculating…", "loading");
  els.guessInput.disabled = true;

  try {
    const data = await api(`/api/game/${gameId}/guess`, {
      method: "POST",
      body: JSON.stringify({ word }),
    });
    hideFeedback();
    els.guessInput.value = "";
    updateGameUI(data);
  } catch (err) {
    showFeedback(errorMessage(err.message));
  } finally {
    els.guessInput.disabled = gameState !== "ongoing";
    if (gameState === "ongoing") els.guessInput.focus();
  }
}

async function requestHint() {
  if (!gameId || gameState !== "ongoing") return;
  closeMenu();

  const confirmed = await confirmDialog(
    "Use a hint?",
    els.btnHint.textContent.includes("+")
      ? "This hint will add extra guesses to your score. Are you sure?"
      : "Are you sure you want a hint?"
  );
  if (!confirmed) return;

  hideFeedback();
  els.guessInput.disabled = true;

  try {
    const data = await api(`/api/game/${gameId}/hint`, { method: "POST" });
    updateGameUI(data);
  } catch (err) {
    showFeedback(errorMessage(err.message));
  } finally {
    els.guessInput.disabled = gameState !== "ongoing";
  }
}

async function giveUp() {
  if (!gameId || gameState !== "ongoing") return;
  closeMenu();

  const confirmed = await confirmDialog(
    "Give up?",
    "Are you sure? This will reveal the answer and end the game."
  );
  if (!confirmed) return;

  try {
    const data = await api(`/api/game/${gameId}/giveup`, { method: "POST" });
    updateGameUI(data);
  } catch (err) {
    showFeedback(errorMessage(err.message));
  }
}

function confirmDialog(title, body) {
  return new Promise((resolve) => {
    els.confirmTitle.textContent = title;
    els.confirmBody.textContent = body;
    confirmAction = resolve;
    els.confirmDialog.showModal();
  });
}

function closeMenu() {
  els.menuDropdown.classList.add("hidden");
}

function renderDifficultyOptions() {
  els.difficultyOptions.innerHTML = "";
  difficultyCatalog.forEach((option) => {
    const label = document.createElement("label");
    label.className = "difficulty-option";
    if (option.id === selectedDifficulty) {
      label.classList.add("selected");
    }

    const input = document.createElement("input");
    input.type = "radio";
    input.name = "difficulty";
    input.value = option.id;
    input.checked = option.id === selectedDifficulty;

    const copy = document.createElement("div");
    copy.className = "difficulty-copy";

    const name = document.createElement("span");
    name.className = "difficulty-name";
    name.textContent = option.label;

    const desc = document.createElement("span");
    desc.className = "difficulty-desc";
    desc.textContent = option.description;

    copy.append(name, desc);
    label.append(input, copy);

    input.addEventListener("change", () => {
      selectedDifficulty = option.id;
      localStorage.setItem(DIFFICULTY_STORAGE_KEY, selectedDifficulty);
      renderDifficultyOptions();
    });

    els.difficultyOptions.appendChild(label);
  });
}

// Events
els.btnRandom.addEventListener("click", () => startGame());
els.btnCustom.addEventListener("click", () => {
  const word = els.customWord.value.trim();
  if (!word) {
    els.customWord.focus();
    return;
  }
  startGame(word);
});

els.customWord.addEventListener("keydown", (e) => {
  if (e.key === "Enter") els.btnCustom.click();
});

els.guessForm.addEventListener("submit", (e) => {
  e.preventDefault();
  const word = els.guessInput.value.trim();
  if (word) submitGuess(word);
});

els.btnMenu.addEventListener("click", (e) => {
  e.stopPropagation();
  els.menuDropdown.classList.toggle("hidden");
});

document.addEventListener("click", closeMenu);

els.btnHint.addEventListener("click", requestHint);
els.btnGiveUp.addEventListener("click", giveUp);

els.btnPlayAgain.addEventListener("click", () => startGame(null, selectedDifficulty));
els.btnCustomAgain.addEventListener("click", () => {
  showScreen("start");
  els.customWord.focus();
});

els.confirmCancel.addEventListener("click", () => {
  els.confirmDialog.close();
  confirmAction?.(false);
});

els.confirmOk.addEventListener("click", () => {
  els.confirmDialog.close();
  confirmAction?.(true);
});

// Health check
api("/api/health")
  .then((data) => {
    difficultyCatalog = data.difficulties || [];
    if (!difficultyCatalog.some((item) => item.id === selectedDifficulty)) {
      selectedDifficulty = "easy";
    }
    renderDifficultyOptions();
    const easy = difficultyCatalog.find((item) => item.id === "easy");
    const poolText = easy ? ` · ${easy.secretPoolSize.toLocaleString()} easy words` : "";
    els.vocabInfo.textContent = `${data.vocabSize.toLocaleString()} words${poolText}`;
  })
  .catch(() => {
    els.vocabInfo.textContent = "Server offline";
  });
