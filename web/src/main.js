import "@fontsource-variable/fraunces/wght.css";
import "@fontsource-variable/fraunces/wght-italic.css";
import "@fontsource-variable/inter/wght.css";
import "@fontsource-variable/jetbrains-mono/wght.css";

const MAX_NOTES_CHARS = 20_000;
const MAX_IMPORT_BYTES = 512 * 1024;
const REQUEST_TIMEOUT_MS = 90_000;

const EXAMPLES = {
  biologi: [
    "Fotosintesis adalah proses tumbuhan, alga, dan beberapa bakteri mengubah energi cahaya menjadi energi kimia. Proses ini terutama terjadi di kloroplas, pada membran tilakoid yang mengandung klorofil.",
    "",
    "Reaksi terang berlangsung di membran tilakoid: energi cahaya memecah air (fotolisis) sehingga menghasilkan oksigen, ATP, dan NADPH. Reaksi gelap atau siklus Calvin berlangsung di stroma dan memakai ATP serta NADPH untuk mengubah karbon dioksida menjadi glukosa.",
    "",
    "Faktor yang memengaruhi laju fotosintesis antara lain intensitas cahaya, konsentrasi karbon dioksida, suhu, dan ketersediaan air. Respirasi sel juga berlangsung di mitokondria untuk menghasilkan ATP dari glukosa dan oksigen.",
  ].join("\n"),
  informatika: [
    "HTTP adalah protokol aplikasi untuk bertukar pesan antara klien dan server web. HTTPS adalah HTTP yang dijalankan di atas TLS, sehingga isi permintaan dan respons dienkripsi serta server dapat diautentikasi dengan sertifikat digital.",
    "",
    "Metode HTTP yang umum dipakai: GET untuk mengambil data, POST untuk membuat data baru, PUT atau PATCH untuk memperbarui data, dan DELETE untuk menghapus data. Status code dikelompokkan menjadi 2xx berhasil, 3xx pengalihan, 4xx kesalahan klien, dan 5xx kesalahan server.",
    "",
    "REST adalah gaya arsitektur yang memanfaatkan resource yang diidentifikasi lewat URL, memakai metode HTTP secara konsisten, dan umumnya bersifat stateless: setiap permintaan membawa informasi yang cukup untuk diproses tanpa bergantung pada sesi di server.",
  ].join("\n"),
  astronomi: [
    "Tata Surya terbentuk sekitar 4,6 miliar tahun lalu dari awan gas dan debu yang runtuh karena gravitasi. Matahari berada di pusat dan memuat sebagian besar massa Tata Surya.",
    "",
    "Delapan planet terbagi menjadi planet kebumian (Merkurius, Venus, Bumi, Mars) yang berbatu dan bermassa jenis tinggi, serta raksasa gas dan es (Jupiter, Saturnus, Uranus, Neptunus) yang berukuran jauh lebih besar. Sabuk asteroid terletak di antara Mars dan Jupiter, sedangkan Sabuk Kuiper berada di luar orbit Neptunus.",
    "",
    "Bumi mengelilingi Matahari dalam orbit elips dengan periode sekitar 365,25 hari, sehingga kalender Masehi menambahkan satu hari kabisat setiap empat tahun. Kemiringan sumbu Bumi sekitar 23,5 derajat menyebabkan terjadinya musim.",
  ].join("\n"),
};

const MODE_HINTS = {
  flashcard: "Kartu tanya–jawab untuk hafalan aktif.",
  quiz: "Soal pilihan ganda 4 opsi, lengkap dengan kunci dan penjelasan.",
  both: "Flashcard dan kuis sekaligus — masing-masing sebanyak jumlah yang dipilih.",
};

const MODEL_LABELS = {
  "gemini-3.5-flash-lite": "Gemini Flash Lite",
  "gemini-3.8-flash": "Gemini Flash",
};

const LANG_LABELS = {
  id: "Bahasa Indonesia",
  en: "English",
};

const FORMAT_META = {
  md: { label: "Markdown", mime: "text/markdown" },
  json: { label: "JSON", mime: "application/json" },
  csv: { label: "CSV", mime: "text/csv" },
  tsv: { label: "TSV", mime: "text/tab-separated-values" },
};

const numberFormat = new Intl.NumberFormat("id-ID");
const $ = (id) => document.getElementById(id);

const form = $("deck-form");
const notesInput = $("notes");
const charCount = $("char-count");
const countInput = $("count");
const countOutput = $("count-output");
const modeHint = $("mode-hint");
const langSelect = $("lang");
const modelSelect = $("model");
const tagInput = $("tag");
const notesFile = $("notes-file");
const importMessage = $("import-message");
const notesError = $("notes-error");
const formError = $("form-error");
const formErrorText = $("form-error-text");
const submitButton = $("submit-button");
const submitSpinner = $("submit-spinner");
const clearButton = $("clear-button");
const heroExampleButton = $("hero-example-button");
const exampleButtons = Array.from(document.querySelectorAll("[data-example]"));
const modeRadios = Array.from(document.querySelectorAll('input[name="mode"]'));

const workspace = $("workspace");
const resultPanel = $("result-panel");
const resultEmpty = $("result-empty");
const resultLoading = $("result-loading");
const resultContent = $("result-content");
const resultError = $("result-error");
const resultHeading = $("result-heading");
const resultMeta = $("result-meta");
const resultMetaText = $("result-meta-text");
const shortfallNote = $("shortfall-note");
const resultStatus = $("result-status");
const resultErrorTitle = $("result-error-title");
const resultErrorMessage = $("result-error-message");
const retryButton = $("retry-button");

const tabButtons = [$("tab-cards"), $("tab-quiz"), $("tab-export")];
const tabCards = $("tab-cards");
const tabQuiz = $("tab-quiz");
const tabExport = $("tab-export");
const panelCards = $("panel-cards");
const panelQuiz = $("panel-quiz");
const panelExport = $("panel-export");
const cardsCount = $("cards-count");
const quizCount = $("quiz-count");

const cardFlip = $("card-flip");
const cardTag = $("card-tag");
const cardFront = $("card-front");
const cardAnswer = $("card-answer");
const cardBack = $("card-back");
const cardHint = $("card-hint");
const cardPosition = $("card-position");
const cardTotal = $("card-total");
const cardProgress = $("card-progress");
const cardPrev = $("card-prev");
const cardNext = $("card-next");
const shuffleCardsButton = $("shuffle-cards");
const cardAnnounce = $("card-announce");

const quizPosition = $("quiz-position");
const quizTotal = $("quiz-total");
const quizScoreEl = $("quiz-score");
const quizProgress = $("quiz-progress");
const quizBody = $("quiz-body");
const quizQuestion = $("quiz-question");
const quizOptions = $("quiz-options");
const quizFeedback = $("quiz-feedback");
const quizFeedbackTitle = $("quiz-feedback-title");
const quizFeedbackAnswer = $("quiz-feedback-answer");
const quizExplanation = $("quiz-explanation");
const quizNext = $("quiz-next");
const quizNextLabel = $("quiz-next-label");
const quizSummary = $("quiz-summary");
const quizSummaryTitle = $("quiz-summary-title");
const quizSummaryText = $("quiz-summary-text");
const quizRestart = $("quiz-restart");
const quizLive = $("quiz-live");

const formatButtons = Array.from(document.querySelectorAll("[data-format]"));
const copyExportButton = $("copy-export");
const downloadExportButton = $("download-export");
const downloadLabel = $("download-label");
const exportNote = $("export-note");
const exportCode = $("export-code");

const labelTimers = new WeakMap();
let isSubmitting = false;
let currentDeck = null;
let currentMeta = null;
let currentMode = "flashcard";
let currentExports = {};
let activeTab = "cards";
let activeFormat = "md";

let cardOrder = [];
let cardIndex = 0;
let cardRevealed = false;

let quizIndex = 0;
let quizSelected = null;
let quizScore = 0;
let quizFinished = false;

function checkedMode() {
  const checked = modeRadios.find((radio) => radio.checked);
  return checked ? checked.value : "flashcard";
}

function updateCharCount() {
  const length = notesInput.value.length;
  charCount.textContent = `${numberFormat.format(length)} / ${numberFormat.format(MAX_NOTES_CHARS)}`;
  const over = length > MAX_NOTES_CHARS;
  charCount.classList.toggle("text-berry", over);
  charCount.classList.toggle("text-ink-mute", !over);
}

function updateModeUI() {
  const mode = checkedMode();
  const count = Number(countInput.value) || 1;
  if (mode === "flashcard") {
    countOutput.textContent = `${count} kartu`;
  } else if (mode === "quiz") {
    countOutput.textContent = `${count} soal`;
  } else {
    countOutput.textContent = `${count} kartu + ${count} soal`;
  }
  modeHint.textContent = MODE_HINTS[mode];
}

function setPanelState(state) {
  resultEmpty.hidden = state !== "empty";
  resultLoading.hidden = state !== "loading";
  resultContent.hidden = state !== "result";
  resultError.hidden = state !== "error";
  resultPanel.setAttribute("aria-busy", state === "loading" ? "true" : "false");
}

function clearValidation() {
  notesError.hidden = true;
  notesError.textContent = "";
  formError.hidden = true;
  formErrorText.textContent = "";
  notesInput.removeAttribute("aria-invalid");
  notesInput.classList.remove("border-berry");
  notesInput.classList.add("border-line");
}

function showValidationError(message) {
  notesError.textContent = message;
  notesError.hidden = false;
  notesInput.setAttribute("aria-invalid", "true");
  notesInput.classList.remove("border-line");
  notesInput.classList.add("border-berry");
  formErrorText.textContent = message;
  formError.hidden = false;
  formError.focus();
  resultStatus.textContent = "";
}

function validateInput(rawText) {
  if (!rawText.trim()) {
    return "Tempel dulu catatan yang ingin diubah jadi kartu atau kuis.";
  }
  if (rawText.length > MAX_NOTES_CHARS) {
    const length = rawText.length;
    return `Catatan ${numberFormat.format(length)} karakter. Maksimal ${numberFormat.format(
      MAX_NOTES_CHARS,
    )} karakter — ringkas atau potong bagian yang tidak perlu.`;
  }
  return null;
}

function setLoading(loading) {
  isSubmitting = loading;
  submitButton.disabled = loading;
  submitButton.setAttribute("aria-busy", loading ? "true" : "false");
  submitSpinner.hidden = !loading;
  form.setAttribute("aria-busy", loading ? "true" : "false");
  clearButton.disabled = loading;
  heroExampleButton.disabled = loading;
  notesFile.disabled = loading;
  exampleButtons.forEach((button) => {
    button.disabled = loading;
  });
}

function focusIfMobile(element) {
  const isMobile = window.matchMedia("(max-width: 1023px)").matches;
  element.focus({ preventScroll: isMobile });
  if (isMobile) {
    resultPanel.scrollIntoView({ block: "start" });
  }
}

function resetResultToEmpty() {
  currentDeck = null;
  currentMeta = null;
  currentExports = {};
  resultStatus.textContent = "";
  setPanelState("empty");
}

function loadExample(key, { scroll = false } = {}) {
  const example = EXAMPLES[key];
  if (!example) return;
  notesInput.value = example;
  updateCharCount();
  clearValidation();
  importMessage.textContent = "";
  resetResultToEmpty();
  if (scroll) {
    workspace.scrollIntoView({ block: "start" });
    notesInput.focus({ preventScroll: true });
  } else {
    notesInput.focus();
  }
}

function activeTabPanelName(tab) {
  if (tab === tabCards) return "cards";
  if (tab === tabQuiz) return "quiz";
  return "export";
}

function selectTab(name, { focus = false } = {}) {
  activeTab = name;
  const panels = { cards: panelCards, quiz: panelQuiz, export: panelExport };
  tabButtons.forEach((button) => {
    const selected = activeTabPanelName(button) === name;
    button.setAttribute("aria-selected", selected ? "true" : "false");
    button.tabIndex = selected ? 0 : -1;
    if (selected && focus) button.focus();
  });
  Object.entries(panels).forEach(([key, panel]) => {
    panel.hidden = key !== name;
  });
}

/* ---------- Flashcard study mode ---------- */

function currentCard() {
  if (!currentDeck || !Array.isArray(currentDeck.flashcards) || !currentDeck.flashcards.length) {
    return null;
  }
  return currentDeck.flashcards[cardOrder[cardIndex]] || null;
}

function renderCard({ announceAnswer = false } = {}) {
  const cards = currentDeck && Array.isArray(currentDeck.flashcards) ? currentDeck.flashcards : [];
  const card = currentCard();
  if (!card) return;
  const total = cards.length;
  cardPosition.textContent = String(cardIndex + 1);
  cardTotal.textContent = String(total);
  cardProgress.max = total;
  cardProgress.value = cardIndex + 1;
  cardTag.textContent = card.tag || "Tanpa tag";
  cardFront.textContent = card.front || "";
  cardBack.textContent = card.back || "";
  cardAnswer.hidden = !cardRevealed;
  cardFlip.classList.toggle("flashcard--revealed", cardRevealed);
  cardHint.textContent = cardRevealed
    ? "Klik kartu untuk menyembunyikan jawaban"
    : "Klik kartu untuk melihat jawaban";
  cardFlip.setAttribute(
    "aria-label",
    `Kartu ${cardIndex + 1} dari ${total}, tag ${card.tag || "tanpa tag"}. Pertanyaan: ${card.front}. ${
      cardRevealed ? `Jawaban: ${card.back}` : "Tekan untuk melihat jawaban."
    }`,
  );

  const atStart = cardIndex === 0;
  const atEnd = cardIndex === total - 1;
  cardPrev.setAttribute("aria-disabled", atStart ? "true" : "false");
  cardNext.setAttribute("aria-disabled", atEnd ? "true" : "false");
  cardPrev.classList.toggle("opacity-40", atStart);
  cardNext.classList.toggle("opacity-40", atEnd);
  shuffleCardsButton.setAttribute("aria-disabled", total < 2 ? "true" : "false");
  shuffleCardsButton.classList.toggle("opacity-40", total < 2);

  if (announceAnswer) {
    cardAnnounce.textContent = cardRevealed
      ? `Jawaban ditampilkan: ${card.back}`
      : "Jawaban disembunyikan.";
  } else {
    cardAnnounce.textContent = "";
  }
}

function configureCards(cards) {
  cardOrder = cards.map((_, index) => index);
  cardIndex = 0;
  cardRevealed = false;
  if (cards.length) renderCard();
}

function toggleCard() {
  const card = currentCard();
  if (!card) return;
  cardRevealed = !cardRevealed;
  renderCard({ announceAnswer: true });
}

function moveCard(delta) {
  const cards = currentDeck && Array.isArray(currentDeck.flashcards) ? currentDeck.flashcards : [];
  if (!cards.length) return;
  const next = cardIndex + delta;
  if (next < 0 || next >= cards.length) return;
  cardIndex = next;
  cardRevealed = false;
  renderCard();
}

function shuffleCards() {
  const cards = currentDeck && Array.isArray(currentDeck.flashcards) ? currentDeck.flashcards : [];
  if (cards.length < 2) return;
  const order = cards.map((_, index) => index);
  for (let i = order.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [order[i], order[j]] = [order[j], order[i]];
  }
  if (order.every((value, index) => value === index)) {
    order.push(order.shift());
  }
  cardOrder = order;
  cardIndex = 0;
  cardRevealed = false;
  renderCard();
  resultStatus.textContent = "Urutan kartu diacak.";
}

/* ---------- Quiz mode ---------- */

function currentQuestion() {
  if (!currentDeck || !Array.isArray(currentDeck.quiz) || !currentDeck.quiz.length) return null;
  return currentDeck.quiz[quizIndex] || null;
}

function resetQuizState() {
  quizIndex = 0;
  quizSelected = null;
  quizScore = 0;
  quizFinished = false;
  quizLive.textContent = "";
  if (currentDeck && Array.isArray(currentDeck.quiz) && currentDeck.quiz.length) {
    renderQuiz();
  }
}

function renderQuiz() {
  const questions = currentDeck && Array.isArray(currentDeck.quiz) ? currentDeck.quiz : [];
  if (!questions.length) return;

  quizBody.hidden = false;
  quizSummary.hidden = true;
  quizPosition.textContent = String(quizIndex + 1);
  quizTotal.textContent = String(questions.length);
  quizScoreEl.textContent = String(quizScore);
  quizProgress.max = questions.length;
  quizProgress.value = quizIndex;
  quizSelected = null;
  quizNext.hidden = true;
  quizFeedback.hidden = true;
  quizFeedback.className = "mt-4 rounded-xl border p-4";
  quizFeedbackTitle.textContent = "";
  quizFeedbackAnswer.textContent = "";
  quizFeedbackAnswer.hidden = true;
  quizExplanation.textContent = "";
  quizLive.textContent = "";

  const question = questions[quizIndex];
  if (!question) return;
  quizQuestion.textContent = question.question || "";
  quizOptions.replaceChildren();

  (question.options || []).forEach((option, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "quiz-option";

    const badge = document.createElement("span");
    badge.className =
      "mt-0.5 grid size-6 shrink-0 place-items-center rounded-md border border-line bg-card-2 font-mono text-[11px] font-semibold text-ink-soft";
    badge.setAttribute("aria-hidden", "true");
    badge.textContent = String.fromCharCode(65 + index);

    const label = document.createElement("span");
    label.className = "min-w-0 break-words";
    label.textContent = option;

    button.append(badge, label);
    button.addEventListener("click", () => selectQuizOption(index));
    quizOptions.append(button);
  });
}

function selectQuizOption(index) {
  if (quizSelected !== null || quizFinished) return;
  const question = currentQuestion();
  if (!question) return;
  quizSelected = index;

  const options = Array.isArray(question.options) ? question.options : [];
  let correctIndex = options.indexOf(question.answer);
  if (correctIndex === -1) {
    const target = String(question.answer || "").trim().toLowerCase();
    correctIndex = options.findIndex((option) => String(option).trim().toLowerCase() === target);
  }
  const isCorrect = index === correctIndex;
  if (isCorrect) quizScore += 1;
  quizScoreEl.textContent = String(quizScore);
  quizProgress.value = quizIndex + 1;

  const optionButtons = Array.from(quizOptions.querySelectorAll("button.quiz-option"));
  optionButtons.forEach((button, buttonIndex) => {
    button.setAttribute("aria-disabled", "true");
    if (buttonIndex === correctIndex) {
      button.classList.add("quiz-option--correct");
    } else if (buttonIndex === index) {
      button.classList.add("quiz-option--wrong");
    } else {
      button.classList.add("quiz-option--dimmed");
    }
  });

  quizFeedback.hidden = false;
  quizFeedback.className = isCorrect
    ? "mt-4 rounded-xl border border-leaf/40 bg-leaf-tint p-4"
    : "mt-4 rounded-xl border border-berry/30 bg-berry-tint p-4";
  quizFeedbackTitle.className = isCorrect
    ? "text-sm font-semibold text-leaf"
    : "text-sm font-semibold text-berry";
  quizFeedbackTitle.textContent = isCorrect ? "Benar!" : "Belum tepat.";
  quizFeedbackAnswer.hidden = isCorrect;
  quizFeedbackAnswer.textContent = isCorrect ? "" : `Jawaban yang benar: ${question.answer}`;
  quizExplanation.textContent = question.explanation || "";

  const isLast = quizIndex === (currentDeck.quiz.length || 0) - 1;
  quizNextLabel.textContent = isLast ? "Lihat skor" : "Soal berikutnya";
  quizNext.hidden = false;

  quizLive.textContent = isCorrect
    ? `Benar. ${question.explanation || ""}`
    : `Belum tepat. Jawaban yang benar: ${question.answer}. ${question.explanation || ""}`;
}

function renderQuizSummary() {
  const questions = currentDeck && Array.isArray(currentDeck.quiz) ? currentDeck.quiz : [];
  const total = questions.length;
  quizBody.hidden = true;
  quizSummary.hidden = false;
  quizPosition.textContent = String(total);
  quizTotal.textContent = String(total);
  quizScoreEl.textContent = String(quizScore);
  quizProgress.value = total;

  const percentage = total ? Math.round((quizScore / total) * 100) : 0;
  quizSummaryTitle.textContent = `Skor ${quizScore} dari ${total}`;
  let message;
  if (percentage >= 80) {
    message = "Mantap, hampir semua benar. Ulangi sekali lagi kalau mau lebih yakin.";
  } else if (percentage >= 50) {
    message = "Sudah lumayan. Ulangi soal yang belum tepat, lalu coba lagi.";
  } else {
    message = "Belum apa-apa — baca ulang catatan atau kartunya, lalu ulangi kuis ini.";
  }
  quizSummaryText.textContent = `${percentage}% jawaban benar. ${message}`;
  quizLive.textContent = `Kuis selesai. Skor ${quizScore} dari ${total}.`;
}

function advanceQuiz() {
  if (quizSelected === null || quizFinished) return;
  const total = currentDeck && Array.isArray(currentDeck.quiz) ? currentDeck.quiz.length : 0;
  if (quizIndex < total - 1) {
    quizIndex += 1;
    renderQuiz();
    quizQuestion.focus();
    return;
  }
  quizFinished = true;
  renderQuizSummary();
  quizSummaryTitle.focus();
}

function restartQuiz() {
  resetQuizState();
  quizQuestion.focus();
}

/* ---------- Export mode ---------- */

function configureExport() {
  let chosen = null;
  if (Object.prototype.hasOwnProperty.call(currentExports, "md")) {
    chosen = "md";
  } else {
    chosen = Object.keys(currentExports)[0] || null;
  }
  activeFormat = chosen || "md";
  renderExport();
}

function exportNoteText() {
  if (currentMode === "both") {
    return "Mode Keduanya hanya mendukung Markdown dan JSON. Pilih mode Flashcard atau Kuis untuk ekspor CSV/TSV (termasuk TSV siap Anki).";
  }
  if (activeFormat === "md") {
    return "Markdown enak dibaca atau dicetak. Salin ke catatanmu atau unduh sebagai file .md.";
  }
  if (activeFormat === "json") {
    return "JSON berisi array item sesuai mode yang dipilih, siap diolah aplikasi lain.";
  }
  if (activeFormat === "csv") {
    return currentMode === "quiz"
      ? "CSV kuis memakai header question, option_a sampai option_d, answer, dan explanation."
      : "CSV flashcard memakai header front, back, dan tag — cocok dibuka di spreadsheet.";
  }
  return currentMode === "quiz"
    ? "TSV kuis memakai header dan satu baris per soal, cocok untuk spreadsheet."
    : "TSV tanpa header: front → back → tag. Baris baru di teks diubah menjadi <br> agar siap diimpor ke Anki.";
}

function renderExport() {
  const text = currentExports[activeFormat] || "";
  exportCode.textContent = text;
  formatButtons.forEach((button) => {
    const format = button.dataset.format;
    const available = Object.prototype.hasOwnProperty.call(currentExports, format);
    button.hidden = !available;
    button.setAttribute("aria-pressed", format === activeFormat ? "true" : "false");
  });
  downloadLabel.textContent = `Unduh .${activeFormat}`;
  exportNote.textContent = exportNoteText();
}

/* ---------- Result rendering ---------- */

function renderMeta(meta) {
  const parts = [];
  const cards = currentDeck && Array.isArray(currentDeck.flashcards) ? currentDeck.flashcards.length : 0;
  const quiz = currentDeck && Array.isArray(currentDeck.quiz) ? currentDeck.quiz.length : 0;
  if (cards > 0) parts.push(`${numberFormat.format(cards)} kartu`);
  if (quiz > 0) parts.push(`${numberFormat.format(quiz)} soal`);
  if (meta.lang) parts.push(LANG_LABELS[meta.lang] || String(meta.lang));
  if (meta.model) parts.push(MODEL_LABELS[meta.model] || String(meta.model));
  const redactions = Number(meta.redactions) || 0;
  if (redactions > 0) parts.push(`${numberFormat.format(redactions)} rahasia disensor`);
  if (meta.truncated) {
    const sent = Number(meta.sent_chars) || 0;
    parts.push(`catatan dipotong ke ${numberFormat.format(sent)} karakter`);
  }
  resultMetaText.textContent = parts.join(" · ");
  resultMeta.hidden = parts.length === 0;

  if (meta.shortfall) {
    const requested = Number(meta.requested_count) || 0;
    shortfallNote.textContent = `Gemini mengembalikan lebih sedikit item dari ${numberFormat.format(
      requested,
    )} yang diminta. Coba lagi, atau pilih model Lebih teliti untuk hasil yang lebih lengkap.`;
    shortfallNote.hidden = false;
  } else {
    shortfallNote.textContent = "";
    shortfallNote.hidden = true;
  }
}

function renderResult(data, payload) {
  currentDeck = data.result || {};
  currentMeta = data.meta || {};
  currentMode = currentMeta.mode || payload.mode || "flashcard";
  currentExports = data.exports || {};

  const cards = Array.isArray(currentDeck.flashcards) ? currentDeck.flashcards : [];
  const quiz = Array.isArray(currentDeck.quiz) ? currentDeck.quiz : [];

  const headingByMode = {
    flashcard: "Dek flashcard siap",
    quiz: "Dek kuis siap",
    both: "Dek flashcard & kuis siap",
  };
  resultHeading.textContent = headingByMode[currentMode] || "Dek belajar siap";
  renderMeta(currentMeta);

  tabCards.hidden = cards.length === 0;
  tabQuiz.hidden = quiz.length === 0;
  cardsCount.hidden = cards.length === 0;
  cardsCount.textContent = String(cards.length);
  quizCount.hidden = quiz.length === 0;
  quizCount.textContent = String(quiz.length);

  configureCards(cards);
  resetQuizState();
  configureExport();

  const defaultTab = cards.length ? "cards" : quiz.length ? "quiz" : "export";
  setPanelState("result");
  selectTab(defaultTab);
  resultStatus.textContent = "";
  focusIfMobile(resultHeading);
}

async function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // jatuh ke cara lama di bawah
    }
  }
  const helper = document.createElement("textarea");
  helper.value = text;
  helper.setAttribute("readonly", "");
  helper.className = "sr-only";
  document.body.append(helper);
  helper.select();
  let copied = false;
  try {
    copied = document.execCommand("copy");
  } catch {
    copied = false;
  }
  helper.remove();
  return copied;
}

function flashLabel(button, temporary, statusMessage) {
  const span = button.querySelector("span");
  if (!span) return;
  const existing = labelTimers.get(button);
  if (existing) window.clearTimeout(existing);
  if (!span.dataset.original) span.dataset.original = span.textContent;
  span.textContent = temporary;
  resultStatus.textContent = statusMessage;
  const timer = window.setTimeout(() => {
    span.textContent = span.dataset.original;
    resultStatus.textContent = "";
    labelTimers.delete(button);
  }, 1800);
  labelTimers.set(button, timer);
}

class SubmitError extends Error {
  constructor(message, code) {
    super(message);
    this.name = "SubmitError";
    this.code = code;
  }
}

async function requestDeck(payload) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  let response;
  try {
    response = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });
  } catch (error) {
    if (error && error.name === "AbortError") {
      throw new SubmitError(
        "Permintaan memakan waktu terlalu lama. Coba lagi, atau kurangi jumlah kartu.",
        "timeout",
      );
    }
    throw new SubmitError(
      "Tidak bisa terhubung ke server. Periksa koneksi internetmu lalu coba lagi.",
      "network",
    );
  } finally {
    window.clearTimeout(timeout);
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok || !data || data.ok !== true) {
    const code = data && data.error && data.error.code ? String(data.error.code) : "unknown";
    const message =
      data && data.error && typeof data.error.message === "string" && data.error.message.trim()
        ? data.error.message
        : "Terjadi kendala saat memproses permintaan. Coba lagi sebentar lagi.";
    throw new SubmitError(message, code);
  }
  return data;
}

function showResultError(error) {
  const code = error && error.code ? error.code : "unknown";
  const message =
    error && error.message
      ? error.message
      : "Terjadi kendala saat memproses permintaan. Coba lagi sebentar lagi.";
  resultErrorMessage.textContent = message;
  retryButton.hidden =
    code === "not_configured" ||
    code === "invalid_input" ||
    code === "too_large" ||
    code === "invalid_json";
  currentDeck = null;
  setPanelState("error");
  focusIfMobile(resultErrorTitle);
}

async function handleSubmit() {
  if (isSubmitting) return;

  clearValidation();
  const validationMessage = validateInput(notesInput.value);
  if (validationMessage) {
    showValidationError(validationMessage);
    return;
  }

  const mode = checkedMode();
  const payload = {
    notes: notesInput.value,
    mode,
    count: Number(countInput.value),
    lang: langSelect.value,
    model: modelSelect.value,
  };
  const tag = tagInput.value.trim();
  if (tag) payload.tag = tag;

  setLoading(true);
  resultStatus.textContent = "";
  setPanelState("loading");

  try {
    const data = await requestDeck(payload);
    if (!data.result || !data.exports || typeof data.exports.md !== "string") {
      throw new SubmitError("Hasil dari server tidak lengkap. Coba lagi sebentar lagi.", "invalid_response");
    }
    renderResult(data, payload);
  } catch (error) {
    if (error instanceof SubmitError) {
      showResultError(error);
    } else {
      showResultError(
        new SubmitError("Terjadi kendala saat memproses permintaan. Coba lagi sebentar lagi.", "unknown"),
      );
    }
  } finally {
    setLoading(false);
  }
}

/* ---------- Event listeners ---------- */

form.addEventListener("submit", (event) => {
  event.preventDefault();
  handleSubmit();
});

notesInput.addEventListener("input", () => {
  updateCharCount();
  if (notesInput.getAttribute("aria-invalid") === "true") {
    clearValidation();
  }
});

notesInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    form.requestSubmit();
  }
});

countInput.addEventListener("input", updateModeUI);
modeRadios.forEach((radio) => radio.addEventListener("change", updateModeUI));

exampleButtons.forEach((button) => {
  button.addEventListener("click", () => loadExample(button.dataset.example));
});

heroExampleButton.addEventListener("click", () => loadExample("biologi", { scroll: true }));

clearButton.addEventListener("click", () => {
  notesInput.value = "";
  tagInput.value = "";
  importMessage.textContent = "";
  updateCharCount();
  clearValidation();
  resetResultToEmpty();
  notesInput.focus();
});

notesFile.addEventListener("change", async () => {
  const file = notesFile.files && notesFile.files[0];
  if (!file) return;
  clearValidation();
  try {
    if (file.size > MAX_IMPORT_BYTES) {
      notesError.textContent =
        "File terlalu besar untuk diimpor di web (maksimal 512 KB). Potong atau ringkas dulu, ya.";
      notesError.hidden = false;
      importMessage.textContent = "";
      return;
    }
    const text = await file.text();
    if (!text.trim()) {
      notesError.textContent = `File ${file.name} kosong.`;
      notesError.hidden = false;
      importMessage.textContent = "";
      return;
    }
    const normalized = text.replace(/\r\n/g, "\n").replace(/\r/g, "\n").trim();
    const truncated = normalized.length > MAX_NOTES_CHARS;
    notesInput.value = truncated ? normalized.slice(0, MAX_NOTES_CHARS) : normalized;
    updateCharCount();
    resetResultToEmpty();
    importMessage.textContent = truncated
      ? `File ${file.name} dimuat dan dipotong ke ${numberFormat.format(MAX_NOTES_CHARS)} karakter.`
      : `File ${file.name} dimuat ke kotak catatan.`;
    notesInput.focus();
  } catch {
    notesError.textContent = `File ${file.name} tidak bisa dibaca. Coba file .txt atau .md lain.`;
    notesError.hidden = false;
    importMessage.textContent = "";
  } finally {
    notesFile.value = "";
  }
});

retryButton.addEventListener("click", () => {
  if (!isSubmitting) form.requestSubmit();
});

/* Tabs */
tabButtons.forEach((button) => {
  button.addEventListener("click", () => selectTab(activeTabPanelName(button)));
  button.addEventListener("keydown", (event) => {
    const available = tabButtons.filter((item) => !item.hidden);
    const current = available.indexOf(button);
    if (current === -1) return;
    let next = null;
    if (event.key === "ArrowRight") next = (current + 1) % available.length;
    else if (event.key === "ArrowLeft") next = (current - 1 + available.length) % available.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = available.length - 1;
    if (next === null) return;
    event.preventDefault();
    const target = available[next];
    selectTab(activeTabPanelName(target), { focus: true });
  });
});

/* Flashcard events */
cardFlip.addEventListener("click", toggleCard);
cardPrev.addEventListener("click", () => {
  if (cardPrev.getAttribute("aria-disabled") !== "true") moveCard(-1);
});
cardNext.addEventListener("click", () => {
  if (cardNext.getAttribute("aria-disabled") !== "true") moveCard(1);
});
shuffleCardsButton.addEventListener("click", () => {
  if (shuffleCardsButton.getAttribute("aria-disabled") !== "true") shuffleCards();
});

document.addEventListener("keydown", (event) => {
  if (resultContent.hidden || resultError.hidden === false || activeTab !== "cards") return;
  if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
  if (event.altKey || event.ctrlKey || event.metaKey) return;
  const target = event.target;
  const tagName = target && target.tagName ? target.tagName : "";
  if (tagName === "INPUT" || tagName === "TEXTAREA" || tagName === "SELECT") return;
  event.preventDefault();
  moveCard(event.key === "ArrowLeft" ? -1 : 1);
});

/* Quiz events */
quizNext.addEventListener("click", advanceQuiz);
quizRestart.addEventListener("click", restartQuiz);

/* Export events */
formatButtons.forEach((button) => {
  button.addEventListener("click", () => {
    const format = button.dataset.format;
    if (!format || !Object.prototype.hasOwnProperty.call(currentExports, format)) return;
    activeFormat = format;
    renderExport();
  });
});

copyExportButton.addEventListener("click", async () => {
  if (!currentExports[activeFormat]) return;
  const copied = await copyText(currentExports[activeFormat]);
  if (copied) {
    flashLabel(copyExportButton, "Tersalin", `Format ${FORMAT_META[activeFormat]?.label || activeFormat} disalin ke clipboard.`);
  } else {
    resultStatus.textContent = "Gagal menyalin otomatis. Blok teks pratinjau lalu salin manual, ya.";
  }
});

downloadExportButton.addEventListener("click", () => {
  const text = currentExports[activeFormat];
  if (!text) return;
  const meta = FORMAT_META[activeFormat] || { label: activeFormat, mime: "text/plain" };
  const suffix = { flashcard: "flashcards", quiz: "kuis", both: "flashcards-kuis" }[currentMode] || "dek";
  const filename = `flashcard-generator-${suffix}.${activeFormat}`;
  const blob = new Blob([`${text}\n`], { type: `${meta.mime};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  resultStatus.textContent = `File ${filename} diunduh.`;
});

updateCharCount();
updateModeUI();
setPanelState("empty");
