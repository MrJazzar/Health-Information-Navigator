const questionForm = document.querySelector("#questionForm");
const questionInput = document.querySelector("#question");
const submitButton = document.querySelector("#submitQuestion");
const answerColumn = document.querySelector("#answerColumn");
const emptyState = document.querySelector("#emptyState");
const answerCard = document.querySelector("#answerCard");
const sourcesPanel = document.querySelector("#sourcesPanel");
const sourcesList = document.querySelector("#sourcesList");
const sourcesButton = document.querySelector("#sourcesButton");
const controlResult = document.querySelector("#controlResult");
const controlTitle = document.querySelector("#controlTitle");
const controlText = document.querySelector("#controlText");
const toast = document.querySelector("#toast");
const conversationLog = document.querySelector("#conversationLog");
const memorySummary = document.querySelector("#memorySummary");
const chatList = document.querySelector("#chatList");
const feedbackPrompt = document.querySelector("#feedbackPrompt");
const feedbackButtons = [...document.querySelectorAll("[data-feedback]")];
const feedbackReasonForm = document.querySelector("#feedbackReasonForm");
const feedbackReasonLabel = document.querySelector("#feedbackReasonLabel");
const feedbackReasonInput = document.querySelector("#feedbackReason");

let currentQuestion = "";
let currentAnswer = "";
let currentPassages = [];
let pendingFeedbackCategory = null;
let savedFeedbackCategory = null;
const feedbackSessionId = crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`;
const CHAT_STORAGE_KEY = "mental-health-navigator-chats-v2";

function newId() {
  return crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`;
}

function makeChat(title = "Chat 1") {
  return {
    id: newId(),
    title,
    messages: [],
    summary: "",
    clarificationsAsked: 0,
    rootQuestion: "",
    updatedAt: Date.now(),
  };
}

function escapeHtml(value) {
  const element = document.createElement("div");
  element.textContent = value;
  return element.innerHTML;
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.remove("hidden");
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => toast.classList.add("hidden"), 2600);
}

function setFeedbackSelection(category) {
  feedbackButtons.forEach((button) => {
    const selected = button.dataset.feedback === category;
    button.classList.toggle("selected", selected);
    button.classList.toggle(button.dataset.feedback, selected);
    button.setAttribute("aria-pressed", String(selected));
  });
}

function resetFeedback() {
  pendingFeedbackCategory = null;
  savedFeedbackCategory = null;
  feedbackPrompt.textContent = "Was this useful?";
  feedbackReasonForm.reset();
  feedbackReasonForm.classList.add("hidden");
  setFeedbackSelection(null);
}

function requestFeedbackReason(category) {
  pendingFeedbackCategory = category;
  const isIssue = category === "report_issue";
  feedbackPrompt.textContent = isIssue
    ? "What issue did you notice?"
    : "What made this answer unhelpful?";
  feedbackReasonLabel.textContent = isIssue
    ? "Describe the issue."
    : "What could be clearer or more relevant?";
  feedbackReasonInput.placeholder = isIssue
    ? "For example: a broken control or incorrect source page."
    : "Tell us what was missing or unclear.";
  feedbackReasonForm.reset();
  feedbackReasonForm.classList.remove("hidden");
  setFeedbackSelection(category);
  feedbackReasonInput.focus();
}

async function submitFeedback(category, reason = "") {
  feedbackButtons.forEach((button) => {
    button.disabled = true;
  });
  try {
    await postJson("/api/feedback", {
      category,
      session_id: feedbackSessionId,
      reason,
    });
    savedFeedbackCategory = category;
    pendingFeedbackCategory = null;
    feedbackReasonForm.classList.add("hidden");
    feedbackReasonForm.reset();
    setFeedbackSelection(category);
    feedbackPrompt.textContent = category === "helpful"
      ? "Thanks. Marked as helpful."
      : "Thanks. Your reason was saved locally.";
    showToast(category === "report_issue" ? "Issue report saved locally." : "Feedback saved locally.");
  } catch (error) {
    showToast(error.message);
    if (category === "helpful") {
      setFeedbackSelection(savedFeedbackCategory);
      feedbackPrompt.textContent = savedFeedbackCategory
        ? "Thanks. Feedback saved."
        : "Was this useful?";
    }
  } finally {
    feedbackButtons.forEach((button) => {
      button.disabled = false;
    });
  }
}

function loadChatState() {
  try {
    const saved = sessionStorage.getItem(CHAT_STORAGE_KEY);
    if (saved) {
      const state = JSON.parse(saved);
      if (Array.isArray(state.chats) && state.chats.length) return state;
      showToast("Saved chats could not be read; starting a new chat.");
    }
  } catch {
    showToast("Temporary chat memory is unavailable in this browser tab.");
  }
  const firstChat = makeChat();
  return { activeChatId: firstChat.id, chats: [firstChat] };
}

const chatState = loadChatState();

function activeChat() {
  return chatState.chats.find((chat) => chat.id === chatState.activeChatId) || chatState.chats[0];
}

function persistChats() {
  try {
    sessionStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(chatState));
  } catch {
    showToast("Could not save this conversation in the browser tab.");
  }
}

function renderChatList() {
  chatList.replaceChildren();
  chatState.chats
    .slice()
    .sort((a, b) => b.updatedAt - a.updatedAt)
    .forEach((chat) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "chat-list-item";
      button.classList.toggle("active", chat.id === chatState.activeChatId);
      button.textContent = chat.title;
      button.setAttribute("aria-current", chat.id === chatState.activeChatId ? "page" : "false");
      button.addEventListener("click", () => {
        chatState.activeChatId = chat.id;
        const finalMessage = [...chat.messages].reverse().find(
          (message) => message.role === "assistant" && !message.isClarification && !message.isError,
        );
        currentAnswer = finalMessage?.content || "";
        const lastUserMessage = [...chat.messages].reverse().find((message) => message.role === "user");
        currentQuestion = lastUserMessage?.content || chat.rootQuestion || "";
        currentPassages = finalMessage?.passages || [];
        persistChats();
        renderChatList();
        renderConversation(chat, currentPassages);
      });
      chatList.append(button);
    });
}

function renderConversation(chat, passages) {
  resetFeedback();
  conversationLog.replaceChildren();
  chat.messages.forEach((message) => {
    const item = document.createElement("div");
    item.className = `chat-message ${message.role}`;
    const label = document.createElement("strong");
    label.textContent = message.role === "user" ? "You" : "Navigator";
    const text = document.createElement("p");
    text.dir = "auto";
    text.textContent = message.content;
    item.append(label, text);
    conversationLog.append(item);
  });
  memorySummary.dir = "auto";
  memorySummary.textContent = chat.summary || "A short summary will appear here as you chat.";
  emptyState.classList.toggle("hidden", chat.messages.length > 0);
  answerCard.classList.toggle("hidden", chat.messages.length === 0);
  const lastAssistant = [...chat.messages].reverse().find((message) => message.role === "assistant");
  currentPassages = passages.length ? passages : (lastAssistant?.passages || []);
  renderSources(currentPassages);
  const lastMessage = chat.messages[chat.messages.length - 1];
  const hasFinalAnswer = lastMessage?.role === "assistant" && currentPassages.length > 0 &&
    !lastMessage.isClarification && !lastMessage.isError;
  document.querySelector("#answerActions").classList.toggle("hidden", !hasFinalAnswer);
  document.querySelector(".feedback").classList.toggle("hidden", !hasFinalAnswer);
  if (chat.messages.length) {
    const chatPanel = document.querySelector("#chatPanel");
    requestAnimationFrame(() => {
      chatPanel.scrollTo({ top: chatPanel.scrollHeight, behavior: "smooth" });
    });
  }
}

function setLoading(isLoading) {
  answerColumn.setAttribute("aria-busy", String(isLoading));
  submitButton.disabled = isLoading;
  submitButton.textContent = isLoading ? "Thinking…" : "Send →";
}

async function postJson(path, payload) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = await response.json();
  if (!response.ok) {
    throw new Error(body.detail?.message || "The request could not be completed.");
  }
  return body;
}

function renderSources(passages) {
  sourcesList.replaceChildren();
  if (!passages.length) {
    sourcesList.innerHTML = "<p>No source passages were retrieved.</p>";
    return;
  }
  passages.forEach((passage, index) => {
    const article = document.createElement("article");
    article.className = "source-item";
    const pdfPage = passage.pdf_page_start ?? passage.page_start;
    article.innerHTML = `
      <strong>Source ${index + 1} · ${escapeHtml(passage.source_filename)}</strong>
      <span>Book page ${escapeHtml(String(passage.page_start))} · PDF page ${escapeHtml(String(pdfPage))} · similarity ${Number(passage.similarity).toFixed(3)}</span>
      <p>${escapeHtml(passage.text)}</p>`;
    sourcesList.append(article);
  });
}

function renderAnswer(result) {
  const chat = activeChat();
  currentAnswer = result.answer;
  currentPassages = result.passages || [];
  chat.messages.push({
    role: "assistant",
    content: currentAnswer,
    passages: currentPassages,
    isClarification: result.response_kind === "clarification",
    isError: result.response_kind === "error",
  });
  if (result.memory_summary) chat.summary = result.memory_summary;
  if (result.response_kind === "clarification") chat.clarificationsAsked += 1;
  else if (result.response_kind === "answer") chat.clarificationsAsked = 0;
  chat.updatedAt = Date.now();
  persistChats();
  renderChatList();
  renderConversation(chat, currentPassages);
  controlResult.classList.add("hidden");
  sourcesPanel.classList.add("hidden");
  sourcesButton.setAttribute("aria-expanded", "false");
}

questionForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = questionInput.value.trim();
  if (!question) {
    showToast("Enter a question to get started.");
    questionInput.focus();
    return;
  }
  currentQuestion = question;
  const chat = activeChat();
  const history = chat.messages.map(({ role, content }) => ({ role, content }));
  chat.messages.push({ role: "user", content: question });
  if (!chat.rootQuestion) chat.rootQuestion = question;
  chat.updatedAt = Date.now();
  questionInput.value = "";
  persistChats();
  renderChatList();
  renderConversation(chat, []);
  setLoading(true);
  try {
    const result = await postJson("/api/ask", {
      question,
      history: history.slice(-10).map((message) => ({
        ...message,
        content: message.content.slice(0, 4000),
      })),
      memory_summary: chat.summary,
      clarifications_asked: chat.clarificationsAsked,
    });
    renderAnswer(result);
  } catch (error) {
    renderAnswer({
      answer: `I couldn't complete the request: ${error.message}`,
      passages: [],
      safety_route: "request_error",
      response_kind: "error",
      memory_summary: chat.summary,
    });
  } finally {
    setLoading(false);
  }
});

document.querySelectorAll("[data-question]").forEach((button) => {
  button.addEventListener("click", () => {
    questionInput.value = button.dataset.question;
    questionInput.focus();
  });
});

sourcesButton.addEventListener("click", () => {
  const isOpen = sourcesButton.getAttribute("aria-expanded") === "true";
  sourcesButton.setAttribute("aria-expanded", String(!isOpen));
  sourcesPanel.classList.toggle("hidden", isOpen);
});

async function runAction(action, title) {
  if (!currentQuestion) return;
  try {
    const chat = activeChat();
    let latestUserIndex = -1;
    for (let index = chat.messages.length - 1; index >= 0; index -= 1) {
      if (chat.messages[index].role === "user") {
        latestUserIndex = index;
        break;
      }
    }
    const historyMessages = latestUserIndex >= 0
      ? chat.messages.slice(0, latestUserIndex)
      : chat.messages;
    const result = await postJson("/api/action", {
      action,
      question: currentQuestion,
      history: historyMessages.slice(-10).map((message) => ({
        role: message.role,
        content: message.content.slice(0, 4000),
      })),
      answer: action === "simplify" ? currentAnswer : null,
    });
    controlText.dir = "auto";
    controlTitle.textContent = title;
    controlText.textContent = result.answer;
    controlResult.classList.remove("hidden");
  } catch (error) {
    controlTitle.textContent = "Action unavailable";
    controlText.textContent = error.message;
    controlResult.classList.remove("hidden");
  }
}

document.querySelector("#simplifyButton").addEventListener("click", () => runAction("simplify", "Simplified answer"));
document.querySelector("#alternativeButton").addEventListener("click", () => runAction("alternative", "Alternative approach"));
document.querySelector("#copyAnswer").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(currentAnswer);
    showToast("Answer copied.");
  } catch {
    showToast("Copying was not available.");
  }
});

feedbackButtons.forEach((button) => {
  button.addEventListener("click", () => {
    const category = button.dataset.feedback;
    if (category === "helpful") {
      pendingFeedbackCategory = null;
      feedbackReasonForm.classList.add("hidden");
      feedbackReasonForm.reset();
      submitFeedback(category);
      return;
    }
    requestFeedbackReason(category);
  });
});

feedbackReasonForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const reason = feedbackReasonInput.value.trim();
  if (!reason) {
    feedbackReasonInput.setCustomValidity("Please enter a short reason.");
    feedbackReasonInput.reportValidity();
    return;
  }
  feedbackReasonInput.setCustomValidity("");
  if (pendingFeedbackCategory) {
    submitFeedback(pendingFeedbackCategory, reason);
  }
});

feedbackReasonInput.addEventListener("input", () => {
  feedbackReasonInput.setCustomValidity("");
});

document.querySelector("#cancelFeedbackReason").addEventListener("click", () => {
  pendingFeedbackCategory = null;
  feedbackReasonForm.classList.add("hidden");
  feedbackReasonForm.reset();
  setFeedbackSelection(savedFeedbackCategory);
  feedbackPrompt.textContent = savedFeedbackCategory
    ? "Thanks. Feedback saved."
    : "Was this useful?";
});

document.querySelector("#newChat").addEventListener("click", () => {
  const chat = makeChat(`Chat ${chatState.chats.length + 1}`);
  chatState.chats.push(chat);
  chatState.activeChatId = chat.id;
  currentAnswer = "";
  currentQuestion = "";
  currentPassages = [];
  persistChats();
  renderChatList();
  renderConversation(chat, []);
  questionInput.focus();
});

document.querySelector("#deleteChat").addEventListener("click", () => {
  const chat = activeChat();
  if (!window.confirm("Delete this conversation and its temporary memory?")) return;
  chatState.chats = chatState.chats.filter((item) => item.id !== chat.id);
  if (!chatState.chats.length) chatState.chats.push(makeChat());
  chatState.activeChatId = chatState.chats[0].id;
  currentAnswer = "";
  currentQuestion = "";
  currentPassages = [];
  persistChats();
  renderChatList();
  renderConversation(activeChat(), []);
});

document.querySelector("#deleteFeedback").addEventListener("click", async () => {
  try {
    const result = await postJson("/api/feedback/delete", {});
    showToast(result.deleted ? "Local feedback deleted." : "No local feedback file was found.");
  } catch (error) {
    showToast(error.message);
  }
});

const settingsButton = document.querySelector("#settingsButton");
const settingsPanel = document.querySelector("#settingsPanel");
function closeSettings() {
  settingsPanel.classList.remove("open");
  settingsPanel.setAttribute("aria-hidden", "true");
  settingsButton.setAttribute("aria-expanded", "false");
}
settingsButton.addEventListener("click", () => {
  const open = settingsPanel.classList.toggle("open");
  settingsPanel.setAttribute("aria-hidden", String(!open));
  settingsButton.setAttribute("aria-expanded", String(open));
});
document.querySelector("#closeSettings").addEventListener("click", closeSettings);
document.querySelector("#readingModeToggle").addEventListener("change", (event) => {
  document.body.classList.toggle("reading-mode", event.target.checked);
});
document.querySelectorAll("[name=textSize]").forEach((radio) => {
  radio.addEventListener("change", () => {
    document.body.classList.remove("large", "xlarge");
    if (radio.value !== "normal") document.body.classList.add(radio.value);
  });
});
document.querySelector("#spacingToggle").addEventListener("change", (event) => {
  document.body.classList.toggle("spaced", event.target.checked);
});

const onboarding = [
  ["See how it works", "Ask a question and inspect the textbook passages used to support the answer."],
  ["Try it together", "Choose a suggested question or type your own general wellbeing question."],
  ["Use it yourself", "Review the answer, simplify it, compare an alternative, or report feedback."],
];
let onboardingStep = 0;
function renderOnboarding() {
  document.querySelector("#stepLabel").textContent = `Step ${onboardingStep + 1} of 3`;
  document.querySelector("#onboardingTitle").textContent = onboarding[onboardingStep][0];
  document.querySelector("#onboardingText").textContent = onboarding[onboardingStep][1];
  document.querySelectorAll(".step").forEach((step, index) => step.classList.toggle("active", index <= onboardingStep));
  document.querySelector("#nextOnboarding").textContent = onboardingStep === 2 ? "Finish" : "Next";
}
document.querySelector("#nextOnboarding").addEventListener("click", () => {
  if (onboardingStep < 2) {
    onboardingStep += 1;
    renderOnboarding();
  } else {
    document.querySelector("#onboarding").classList.add("hidden");
  }
});
document.querySelector("#skipOnboarding").addEventListener("click", () => {
  document.querySelector("#onboarding").classList.add("hidden");
});

renderChatList();
renderConversation(activeChat(), []);
