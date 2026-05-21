const uploadForm = document.querySelector("#uploadForm");
const imageInput = document.querySelector("#imageInput");
const preview = document.querySelector("#preview");
const messages = document.querySelector("#messages");
const resultArea = document.querySelector("#resultArea");
const ingredientList = document.querySelector("#ingredientList");
const recipeGrid = document.querySelector("#recipeGrid");
const messageTemplate = document.querySelector("#messageTemplate");
const historyList = document.querySelector("#historyList");
const clearHistory = document.querySelector("#clearHistory");
const currentConversation = document.querySelector("#currentConversation");
const regenerateRecipes = document.querySelector("#regenerateRecipes");

let activeSessionId = null;
let activeConversation = null;
let latestConversation = null;
let historyItems = [];

const STREAM_DELAY_MS = 10;
const analysisSteps = ["识别食材和分量", "生成菜谱推荐", "整理营养信息"];

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function streamText(element, text, delay = STREAM_DELAY_MS) {
  element.classList.add("streaming");
  element.textContent = "";
  for (const char of String(text)) {
    element.textContent += char;
    element.scrollIntoView({ behavior: "smooth", block: "end" });
    await sleep(delay);
  }
  element.classList.remove("streaming");
}

function formatStreamingMarkdown(text) {
  const blocks = [];
  let listBuffer = [];
  const flushList = () => {
    if (!listBuffer.length) return;
    const ordered = listBuffer.every((line) => /^\d+\.\s+/.test(line));
    const tag = ordered ? "ol" : "ul";
    const items = listBuffer
      .map((line) => line.replace(/^(\d+\.\s+|-+\s*)/, ""))
      .map((line) => `<li>${escapeHtml(line)}</li>`)
      .join("");
    blocks.push(`<${tag}>${items}</${tag}>`);
    listBuffer = [];
  };

  for (const rawLine of String(text).split(/\n/)) {
    const line = rawLine.trim();
    if (!line) {
      flushList();
      continue;
    }

    if (/^(#{1,3}\s+|营养估算[:：]|食材用量[:：]|详细步骤[:：]|火候提示[:：]|调味建议[:：]|替代方案[:：])/.test(line)) {
      flushList();
      blocks.push(`<h3>${escapeHtml(line.replace(/^#{1,3}\s+/, ""))}</h3>`);
      continue;
    }

    if (/^(\d+\.\s+|-\s+)/.test(line)) {
      listBuffer.push(line);
      continue;
    }

    flushList();
    blocks.push(`<p>${escapeHtml(line)}</p>`);
  }

  flushList();
  return blocks.join("");
}

function showThinking(text = "思考中") {
  const { node, bubble } = createMessageNode("assistant", "thinking-message");
  bubble.innerHTML = `<span class="thinking-dots">${escapeHtml(text)}</span>`;
  return { node, bubble };
}

function showProgressThinking(steps = analysisSteps) {
  const { node, bubble } = createMessageNode("assistant", "thinking-message");
  bubble.innerHTML = `
    <div class="progress-thinking">
      ${steps.map((step, index) => `<span class="${index === 0 ? "active" : ""}">${escapeHtml(step)}</span>`).join("")}
    </div>
  `;
  let index = 0;
  const timer = window.setInterval(() => {
    index = Math.min(index + 1, steps.length - 1);
    bubble.querySelectorAll("span").forEach((item, itemIndex) => {
      item.classList.toggle("done", itemIndex < index);
      item.classList.toggle("active", itemIndex === index);
    });
  }, 1200);
  return { node, bubble, timer };
}

function removeThinking(thinking) {
  if (thinking?.timer) window.clearInterval(thinking.timer);
  if (thinking?.node?.isConnected) {
    thinking.node.remove();
  }
}

async function appendStreamChunk(element, chunk) {
  for (const char of String(chunk)) {
    element.textContent += char;
    element.scrollIntoView({ behavior: "smooth", block: "end" });
    await sleep(STREAM_DELAY_MS);
  }
}

function createMessageNode(role, variant = "") {
  const node = messageTemplate.content.firstElementChild.cloneNode(true);
  node.classList.add(role);
  if (variant) node.classList.add(variant);
  node.querySelector(".avatar").textContent = role === "user" ? "你" : "AI";
  messages.appendChild(node);
  node.scrollIntoView({ behavior: "smooth", block: "end" });
  return { node, bubble: node.querySelector(".bubble") };
}

async function addMessage(role, content, variant = "", options = {}) {
  const { stream = role === "assistant", html = false } = options;
  const { node, bubble } = createMessageNode(role, variant);

  if (html) {
    bubble.innerHTML = content;
  } else if (stream) {
    await streamText(bubble, content);
  } else {
    bubble.textContent = content;
  }

  node.scrollIntoView({ behavior: "smooth", block: "end" });
  return node;
}

async function addDetailMessage(detail) {
  const { node, bubble } = createMessageNode("assistant");
  const wrapper = document.createElement("div");
  wrapper.className = "detail";
  bubble.appendChild(wrapper);

  const title = document.createElement("h3");
  wrapper.appendChild(title);
  await streamText(title, detail.name);

  const meta = document.createElement("p");
  wrapper.appendChild(meta);
  await streamText(meta, `${detail.servings} · ${detail.difficulty} · ${detail.estimated_time}`);

  const nutrition = document.createElement("p");
  wrapper.appendChild(nutrition);
  await streamText(nutrition, detail.nutrition);

  const ingredientTitle = document.createElement("strong");
  ingredientTitle.textContent = "食材";
  wrapper.appendChild(ingredientTitle);
  const ingredientListNode = document.createElement("ul");
  wrapper.appendChild(ingredientListNode);
  for (const item of detail.ingredients) {
    const li = document.createElement("li");
    ingredientListNode.appendChild(li);
    await streamText(li, item);
  }

  const stepTitle = document.createElement("strong");
  stepTitle.textContent = "步骤";
  wrapper.appendChild(stepTitle);
  const stepListNode = document.createElement("ol");
  wrapper.appendChild(stepListNode);
  for (const item of detail.steps) {
    const li = document.createElement("li");
    stepListNode.appendChild(li);
    await streamText(li, item);
  }

  const heat = document.createElement("p");
  const heatLabel = document.createElement("strong");
  const heatText = document.createElement("span");
  heatLabel.textContent = "火候：";
  heat.append(heatLabel, heatText);
  wrapper.appendChild(heat);
  await streamText(heatText, detail.heat_tips);

  const seasoning = document.createElement("p");
  const seasoningLabel = document.createElement("strong");
  const seasoningText = document.createElement("span");
  seasoningLabel.textContent = "调味：";
  seasoning.append(seasoningLabel, seasoningText);
  wrapper.appendChild(seasoning);
  await streamText(seasoningText, detail.seasoning_tips);

  const alternativeTitle = document.createElement("strong");
  alternativeTitle.textContent = "替代方案";
  wrapper.appendChild(alternativeTitle);
  const alternativeListNode = document.createElement("ul");
  wrapper.appendChild(alternativeListNode);
  for (const item of detail.alternatives) {
    const li = document.createElement("li");
    alternativeListNode.appendChild(li);
    await streamText(li, item);
  }

  node.scrollIntoView({ behavior: "smooth", block: "end" });
}

async function readNdjsonStream(response, handlers) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      if (!line.trim()) continue;
      try {
        const message = JSON.parse(line);
        await handlers[message.event]?.(message.data);
      } catch {
        await handlers.error?.(line.slice(0, 240));
      }
    }
  }

  if (buffer.trim()) {
    try {
      const message = JSON.parse(buffer);
      await handlers[message.event]?.(message.data);
    } catch {
      await handlers.error?.(buffer.slice(0, 240));
    }
  }
}

async function readErrorMessage(response, fallback) {
  const text = await response.text();
  if (!text) return fallback;
  try {
    const data = JSON.parse(text);
    return data.detail || data.message || fallback;
  } catch {
    return text.replace(/<[^>]*>/g, "").trim().slice(0, 240) || fallback;
  }
}

async function streamRecipeDetail(payload) {
  const response = await fetch("/api/recipe-detail-stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!response.ok || !response.body) {
    throw new Error(await readErrorMessage(response, "生成做法失败"));
  }

  let thinking = null;
  let streamBubble = null;
  let streamTextBuffer = "";
  await readNdjsonStream(response, {
    thinking: async (text) => {
      if (!streamBubble) thinking = showThinking(text || "思考中");
    },
    token: async (token) => {
      if (!streamBubble) {
        removeThinking(thinking);
        const created = createMessageNode("assistant");
        streamBubble = created.bubble;
        streamBubble.classList.add("streaming", "stream-detail");
      }
      for (const char of String(token)) {
        streamTextBuffer += char;
        streamBubble.innerHTML = formatStreamingMarkdown(streamTextBuffer);
        streamBubble.scrollIntoView({ behavior: "smooth", block: "end" });
        await sleep(STREAM_DELAY_MS);
      }
    },
    error: async (message) => {
      removeThinking(thinking);
      await addMessage("assistant", message, "error");
    },
    done: async () => {
      removeThinking(thinking);
      streamBubble?.classList.remove("streaming");
    },
  });
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function renderIngredients(ingredients) {
  if (activeConversation) activeConversation.ingredients = ingredients;
  ingredientList.innerHTML = ingredients
    .map(
      (item, index) => `
        <article class="ingredient editable-ingredient" data-ingredient-index="${index}">
          <label>
            <span>食材</span>
            <input class="ingredient-name" value="${escapeHtml(item.name)}" />
          </label>
          <label>
            <span>分量</span>
            <input class="ingredient-amount" value="${escapeHtml(item.amount)}" />
          </label>
          <label>
            <span>备注</span>
            <input class="ingredient-note" value="${escapeHtml(item.note || "")}" />
          </label>
          <small>置信度 ${(Number(item.confidence) * 100).toFixed(0)}%</small>
        </article>
      `,
    )
    .join("");
}

function getEditedIngredients() {
  return [...ingredientList.querySelectorAll(".editable-ingredient")]
    .map((node, index) => {
      const original = activeConversation?.ingredients?.[index] || {};
      return {
        name: node.querySelector(".ingredient-name").value.trim(),
        amount: node.querySelector(".ingredient-amount").value.trim(),
        note: node.querySelector(".ingredient-note").value.trim(),
        confidence: Number(original.confidence ?? 1),
      };
    })
    .filter((item) => item.name && item.amount);
}

function nutritionLabel(nutrition) {
  if (!nutrition) return "";
  if (typeof nutrition === "string") return escapeHtml(nutrition);
  return [
    nutrition.calories && `热量 ${nutrition.calories}`,
    nutrition.protein && `蛋白质 ${nutrition.protein}`,
    nutrition.fat && `脂肪 ${nutrition.fat}`,
    nutrition.carbs && `碳水 ${nutrition.carbs}`,
    nutrition.fiber && `纤维 ${nutrition.fiber}`,
  ]
    .filter(Boolean)
    .map(escapeHtml)
    .join(" · ");
}

function nutritionHighlight(nutrition) {
  if (!nutrition) return "";
  return typeof nutrition === "string" ? nutrition : nutrition.highlight || "";
}

function renderRecipes(recipes) {
  recipeGrid.innerHTML = recipes
    .map(
      (recipe) => `
        <article class="recipe-card">
          <img src="${escapeHtml(recipe.image_url)}" alt="${escapeHtml(recipe.name)}" />
          <div class="recipe-body">
            <h3>${escapeHtml(recipe.name)}</h3>
            <p>${escapeHtml(recipe.description)}</p>
            <div class="meta-row">
              <span class="pill">${escapeHtml(recipe.difficulty)}</span>
              <span class="pill">${escapeHtml(recipe.estimated_time)}</span>
            </div>
            <div class="nutrition-grid">${nutritionLabel(recipe.nutrition)}</div>
            <p>${escapeHtml(nutritionHighlight(recipe.nutrition))}</p>
            <button class="recipe-button" type="button" data-recipe="${escapeHtml(recipe.name)}">查看做法</button>
          </div>
        </article>
      `,
    )
    .join("");
}

function makeConversationTitle(data) {
  const names = data.ingredients.slice(0, 3).map((item) => item.name).join("、");
  return names || "食材分析";
}

function snapshotCurrentConversation() {
  if (!activeConversation) return null;
  return {
    ...activeConversation,
    scrollLabel: makeConversationTitle(activeConversation),
  };
}

function pushCurrentToHistory() {
  const snapshot = latestConversation
    ? { ...latestConversation, scrollLabel: makeConversationTitle(latestConversation) }
    : snapshotCurrentConversation();
  if (!snapshot) return;
  const exists = historyItems.some((item) => item.session_id === snapshot.session_id);
  if (!exists) {
    historyItems.unshift(snapshot);
    historyItems = historyItems.slice(0, 12);
    renderHistory();
  }
}

function renderCurrentConversation() {
  if (!latestConversation) {
    currentConversation.innerHTML = "";
    return;
  }

  const active = latestConversation.session_id === activeSessionId ? " active" : "";
  const title = escapeHtml(makeConversationTitle(latestConversation));
  const recipeCount = latestConversation.recipes?.length || 0;
  const time = escapeHtml(latestConversation.created_at || "");
  currentConversation.innerHTML = `
    <span class="history-label">当前对话</span>
    <button class="history-item current${active}" type="button" data-current-session="${escapeHtml(latestConversation.session_id)}">
      <strong>${title}</strong>
      <span>${recipeCount} 道推荐菜 · ${time}</span>
    </button>
  `;
}

function renderHistory() {
  renderCurrentConversation();
  if (!historyItems.length) {
    historyList.innerHTML = '<p class="empty-history">暂无历史记录</p>';
    return;
  }

  historyList.innerHTML = historyItems
    .map((item) => {
      const active = item.session_id === activeSessionId ? " active" : "";
      const title = escapeHtml(item.scrollLabel || makeConversationTitle(item));
      const recipeCount = item.recipes?.length || 0;
      const time = escapeHtml(item.created_at || "");
      return `
        <button class="history-item${active}" type="button" data-session="${escapeHtml(item.session_id)}">
          <strong>${title}</strong>
          <span>${recipeCount} 道推荐菜 · ${time}</span>
        </button>
      `;
    })
    .join("");
}

async function restoreConversation(item) {
  activeSessionId = item.session_id;
  activeConversation = item;
  messages.innerHTML = "";
  await addMessage("user", `查看历史：${item.scrollLabel || makeConversationTitle(item)}`, "", { stream: false });
  await addMessage("assistant", item.assistant_message);
  renderIngredients(item.ingredients);
  renderRecipes(item.recipes);
  resultArea.hidden = false;
  renderHistory();
}

imageInput.addEventListener("change", () => {
  const file = imageInput.files?.[0];
  if (!file) return;
  preview.src = URL.createObjectURL(file);
  preview.hidden = false;
});

uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = imageInput.files?.[0];
  if (!file) {
    await addMessage("assistant", "请先选择一张食材图片。", "error");
    return;
  }

  const preference = document.querySelector("#preference").value.trim();
  const submitButton = uploadForm.querySelector("button[type='submit']");
  submitButton.disabled = true;
  submitButton.textContent = "分析中...";

  await addMessage("user", `已上传食材图片${preference ? `，偏好：${preference}` : ""}`, "", { stream: false });
  let thinking = showProgressThinking();

  const formData = new FormData(uploadForm);
  try {
    pushCurrentToHistory();
    const response = await fetch("/api/analyze-image", {
      method: "POST",
      body: formData,
    });
    if (!response.ok) throw new Error(await readErrorMessage(response, "分析失败"));
    const data = await response.json();

    activeSessionId = data.session_id;
    activeConversation = {
      ...data,
      created_at: new Date().toLocaleString("zh-CN", {
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      }),
    };
    latestConversation = activeConversation;
    removeThinking(thinking);
    thinking = null;
    await addMessage("assistant", data.assistant_message);
    renderIngredients(data.ingredients);
    renderRecipes(data.recipes);
    resultArea.hidden = false;
    renderHistory();
  } catch (error) {
    removeThinking(thinking);
    await addMessage("assistant", error.message, "error");
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = "开始分析";
  }
});

historyList.addEventListener("click", (event) => {
  const button = event.target.closest("[data-session]");
  if (!button) return;
  const item = historyItems.find((historyItem) => historyItem.session_id === button.dataset.session);
  if (item) void restoreConversation(item);
});

currentConversation.addEventListener("click", (event) => {
  const button = event.target.closest("[data-current-session]");
  if (!button || !latestConversation) return;
  void restoreConversation(latestConversation);
});

clearHistory.addEventListener("click", () => {
  historyItems = [];
  renderHistory();
});

regenerateRecipes.addEventListener("click", async () => {
  if (!activeSessionId || !activeConversation) return;
  const editedIngredients = getEditedIngredients();
  if (!editedIngredients.length) {
    await addMessage("assistant", "请至少保留一种食材和分量。", "error");
    return;
  }

  regenerateRecipes.disabled = true;
  regenerateRecipes.textContent = "推荐中...";
  await addMessage("user", "我修改了食材和分量，请重新推荐菜谱。", "", { stream: false });
  let thinking = showProgressThinking(["读取修改后的食材", "重新生成菜谱", "更新营养信息"]);

  try {
    const response = await fetch("/api/regenerate-recipes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: activeSessionId,
        ingredients: editedIngredients,
        preference: document.querySelector("#preference").value.trim(),
      }),
    });
    if (!response.ok) throw new Error(await readErrorMessage(response, "重新推荐失败"));
    const data = await response.json();

    activeConversation = {
      ...activeConversation,
      ingredients: data.ingredients,
      recipes: data.recipes,
      assistant_message: data.assistant_message,
    };
    if (latestConversation?.session_id === activeSessionId) latestConversation = activeConversation;
    removeThinking(thinking);
    thinking = null;
    await addMessage("assistant", data.assistant_message);
    renderIngredients(data.ingredients);
    renderRecipes(data.recipes);
    renderHistory();
  } catch (error) {
    removeThinking(thinking);
    await addMessage("assistant", error.message, "error");
  } finally {
    regenerateRecipes.disabled = false;
    regenerateRecipes.textContent = "按修改重新推荐";
  }
});

recipeGrid.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-recipe]");
  if (!button || !activeSessionId) return;

  const recipeName = button.dataset.recipe;
  button.disabled = true;
  button.textContent = "生成中...";
  await addMessage("user", `我想做：${recipeName}`, "", { stream: false });

  try {
    await streamRecipeDetail({
      session_id: activeSessionId,
      recipe_name: recipeName,
      preference: document.querySelector("#preference").value.trim(),
    });
  } catch (error) {
    await addMessage("assistant", error.message, "error");
  } finally {
    button.disabled = false;
    button.textContent = "查看做法";
  }
});
