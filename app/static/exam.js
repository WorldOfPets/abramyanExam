(() => {
  "use strict";

  const configNode = document.getElementById("exam-config");
  if (!configNode) return;
  const cfg = JSON.parse(configNode.textContent);
  const pageHeaders = { "X-Exam-Page": cfg.pageKey };
  configNode.remove();

  const state = {
    finished: false,
    navigating: false,
    violation: null,
    fullscreenArmed: Boolean(cfg.desktopMode),
    fullscreenPending: false,
    everFocused: document.hasFocus(),
    focusReadyAt: document.hasFocus() ? performance.now() + 1500 : 0,
    deadline: performance.now() + cfg.remainingSeconds * 1000,
    pageReady: false,
    screenFilled: false,
    resizeSince: null,
    running: new Map(),
    current: null,
    solved: {},
    attempts: {},
    totals: {},
    languages: {},
    codeCache: {},
    saveTimers: new Map(),
    announced: new Set(),
  };

  const editors = new Map();
  const PY_HINTS = [
    "input", "print", "int", "float", "str", "len", "range", "list", "map",
    "sum", "min", "max", "abs", "round", "pow", "divmod", "sorted", "enumerate",
    "zip", "math", "sqrt", "pi", "if", "elif", "else", "for", "while", "def",
    "return", "True", "False", "None", "and", "or", "not", "in", "is", "break",
    "continue", "try", "except", "pass", "import", "from",
  ];
  const JS_HINTS = [
    "break", "case", "catch", "class", "const", "continue", "debugger",
    "default", "delete", "do", "else", "export", "extends", "finally", "for",
    "function", "if", "import", "in", "instanceof", "let", "new", "return",
    "super", "switch", "this", "throw", "try", "typeof", "var", "void",
    "while", "with", "yield", "async", "await", "true", "false", "null",
    "undefined", "console", "log", "print", "input", "Math", "Number",
    "String", "Boolean", "Array", "Object", "JSON", "parseInt", "parseFloat",
    "isNaN", "map", "filter", "reduce", "forEach", "join", "split", "slice",
    "length", "push", "pop", "sort", "includes", "indexOf", "trim",
    "toString",
  ];

  for (const task of cfg.tasks) {
    state.solved[task.id] = Boolean(task.solved);
    state.attempts[task.id] = Number(task.attemptsLeft);
    state.totals[task.id] = Number(task.totalTests);
  }

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const timerEl = $("#timer");
  const timerStat = $("#timer-stat");
  const timeStatus = $("#time-status");
  const solvedCounter = $("#solved-counter");
  const finishModal = $("#finish-modal");
  const fullscreenGate = $("#fullscreen-gate");
  const fullscreenButton = $("#enter-fullscreen");
  const fullscreenError = $("#fullscreen-error");

  const ERROR_TEXT = {
    timeout: "Превышено время выполнения.",
    memory_limit: "Превышен лимит памяти.",
    output_limit: "Слишком большой вывод программы.",
    not_allowed_or_syntax: "Синтаксическая ошибка или запрещённая конструкция.",
    runtime: "Ошибка выполнения программы.",
    wrong_answer: "Ответ не совпал с ожидаемым.",
  };

  function formatTime(seconds) {
    const safe = Math.max(0, Math.floor(seconds));
    const minutes = Math.floor(safe / 60);
    const rest = safe % 60;
    return `${String(minutes).padStart(2, "0")}:${String(rest).padStart(2, "0")}`;
  }

  function announceTime(text) {
    if (timeStatus) timeStatus.textContent = text;
  }

  function tick() {
    if (state.finished || state.navigating) return;
    const remaining = (state.deadline - performance.now()) / 1000;
    const seconds = Math.ceil(remaining);
    timerEl.textContent = formatTime(remaining);
    timerStat.classList.toggle("warning", remaining <= 300);
    for (const mark of [60, 300, 600]) {
      if (seconds <= mark && !state.announced.has(mark)) {
        state.announced.add(mark);
        const minutes = mark / 60;
        announceTime(minutes === 1 ? "Осталась одна минута" : `Осталось ${minutes} минут`);
        break;
      }
    }
    if (remaining <= 0) {
      if (!state.announced.has(0)) {
        state.announced.add(0);
        announceTime("Время вышло");
      }
      expire();
    }
  }

  function updateAttempts(taskId) {
    const left = state.attempts[taskId];
    const badge = document.querySelector(`[data-attempts="${taskId}"] b`);
    if (badge) badge.textContent = String(left);
    updateRunButton(taskId);
  }

  function updateRunButton(taskId) {
    const button = document.querySelector(`[data-run="${taskId}"]`);
    if (!button) return;
    if (state.running.has(taskId)) return;
    if (state.solved[taskId]) {
      button.disabled = true;
      button.textContent = "Задача решена";
      return;
    }
    if (state.attempts[taskId] <= 0) {
      button.disabled = true;
      button.textContent = "Попытки закончились";
      return;
    }
    button.disabled = false;
    button.textContent = "Запустить код";
  }

  function setSolved(taskId, solved) {
    state.solved[taskId] = solved;
    const panel = document.querySelector(`[data-task-panel="${taskId}"]`);
    if (panel) panel.dataset.solved = solved ? "1" : "0";
    const dot = document.querySelector(`[data-task-state="${taskId}"]`);
    if (dot) dot.classList.toggle("solved", solved);
    const stateText = document.querySelector(`[data-task-state-text="${taskId}"]`);
    if (stateText) stateText.textContent = solved ? "решена" : "не решена";
    const count = Object.values(state.solved).filter(Boolean).length;
    solvedCounter.textContent = `${count} / ${cfg.totalTasks}`;
    updateRunButton(taskId);
  }

  function showAllSolved() {
    if (document.querySelector(".all-solved")) return;
    const currentPanel = document.querySelector(`[data-task-panel="${state.current}"] [data-result="${state.current}"]`);
    if (!currentPanel) return;
    const line = document.createElement("div");
    line.className = "result-line ok all-solved";
    line.textContent = "Все задачи решены. Можно завершать экзамен.";
    currentPanel.appendChild(line);
  }

  function writeResult(taskId, text, kind) {
    const box = document.querySelector(`[data-result="${taskId}"]`);
    if (!box) return;
    box.textContent = "";
    const line = document.createElement("div");
    line.className = `result-line ${kind || ""}`.trim();
    line.textContent = text;
    box.appendChild(line);
  }

  function addFailureField(parent, label, value, className = "") {
    const field = document.createElement("div");
    field.className = `failure-field ${className}`.trim();
    const title = document.createElement("span");
    title.textContent = label;
    const pre = document.createElement("pre");
    pre.textContent = value === "" || value === null || value === undefined ? "(пусто)" : String(value);
    field.append(title, pre);
    parent.appendChild(field);
  }

  function addDebugOutput(parent, text, open = true) {
    if (!text) return;
    const details = document.createElement("details");
    details.className = "failure-details debug-output";
    details.open = open;
    const caption = document.createElement("summary");
    caption.textContent = "Вывод print()";
    const pre = document.createElement("pre");
    pre.className = "debug-pre";
    pre.textContent = text;
    details.append(caption, pre);
    parent.appendChild(details);
  }

  function renderRunResult(taskId, data) {
    const box = document.querySelector(`[data-result="${taskId}"]`);
    if (!box) return;
    box.textContent = "";

    const summary = document.createElement("div");
    summary.className = `result-line ${data.error_kind ? "bad" : "warn"}`;
    summary.textContent =
      data.mode === "notebook"
        ? "Проверка не пройдена."
        : `Пройдено ${data.passed} из ${data.total} тестов.`;
    box.appendChild(summary);

    if (data.mode === "notebook") {
      const message =
        data.error_message
        || (data.first_failure && data.first_failure.actual)
        || "Проверьте код и попробуйте ещё раз.";
      const line = document.createElement("div");
      line.className = "result-line bad";
      line.textContent = message;
      box.appendChild(line);
      addDebugOutput(box, data.stdout);
      box.scrollIntoView({ block: "nearest" });
      return;
    }

    const errorText = data.error_message
      || (data.error_kind && data.error_kind !== "wrong_answer"
        ? ERROR_TEXT[data.error_kind]
        : null);
    if (errorText) {
      const message = document.createElement("div");
      message.className = "result-line bad";
      message.textContent = `Ошибка: ${errorText}`;
      box.appendChild(message);
    }

    if (Array.isArray(data.failed_tests) && data.failed_tests.length) {
      const failed = document.createElement("div");
      failed.className = "result-line warn";
      failed.textContent = `Провалены тесты: ${data.failed_tests.join(", ")}.`;
      box.appendChild(failed);
    }

    const failure = data.first_failure;
    if (failure) {
      const reasons = {
        wrong_answer: "неверный ответ",
        timeout: "превышено время",
        error: "ошибка выполнения",
      };
      const details = document.createElement("details");
      details.className = "failure-details";
      details.open = true;
      const caption = document.createElement("summary");
      caption.textContent = `Тест ${failure.number}: ${reasons[failure.reason] || "провал"}`;
      const body = document.createElement("div");
      body.className = "failure-body";
      addFailureField(
        body,
        data.mode === "function" ? "Аргументы" : "Ввод",
        failure.input
      );
      addFailureField(body, "Ожидалось", failure.expected, "expected");
      addFailureField(body, "Получено", failure.actual, "actual");
      const note = document.createElement("p");
      note.className = "failure-note";
      note.textContent = "Показан только первый проваленный тест. Остальные тесты остаются скрытыми.";
      body.appendChild(note);
      details.append(caption, body);
      box.appendChild(details);
    }

    addDebugOutput(box, data.stdout);

    if (Number(data.attempts_left) <= 0 && !data.solved) {
      const empty = document.createElement("div");
      empty.className = "result-line bad";
      empty.textContent = "Попытки запуска закончились.";
      box.appendChild(empty);
    }
    box.scrollIntoView({ block: "nearest" });
  }

  function activateTask(taskId) {
    if (state.current && state.current !== taskId) {
      queueSave(state.current, true);
    }
    state.current = taskId;
    document.querySelector(".workspace")?.scrollTo({ top: 0 });
    $$("[data-task-tab]").forEach((tab) => {
      const active = tab.dataset.taskTab === taskId;
      tab.classList.toggle("active", active);
      if (active) tab.setAttribute("aria-current", "true");
      else tab.removeAttribute("aria-current");
    });
    $$("[data-task-panel]").forEach((panel) => {
      panel.classList.toggle("active", panel.dataset.taskPanel === taskId);
    });
    focusEditor(taskId);
  }

  function codeFor(taskId) {
    const editor = editors.get(taskId);
    if (editor) return editor.getValue();
    const textarea = document.querySelector(`[data-code="${taskId}"]`);
    return textarea ? textarea.value : "";
  }

  function focusEditor(taskId) {
    if (!state.fullscreenArmed) return;
    const editor = editors.get(taskId);
    if (editor) {
      requestAnimationFrame(() => {
        editor.refresh();
        editor.focus();
      });
      return;
    }
    const textarea = document.querySelector(`[data-code="${taskId}"]`);
    if (textarea) textarea.focus({ preventScroll: true });
  }

  function updateCursor(taskId, editor) {
    const label = document.querySelector(`[data-cursor="${taskId}"]`);
    if (!label) return;
    const cursor = editor.getCursor();
    label.textContent = `${cursor.line + 1}:${cursor.ch + 1}`;
  }

  function wordHint(editor, hints) {
    const cursor = editor.getCursor();
    const before = editor.getLine(cursor.line).slice(0, cursor.ch);
    const match = before.match(/[A-Za-z_$][\w$]*$/);
    if (!match) return null;
    const word = match[0];
    const list = hints.filter((hint) =>
      hint.toLowerCase().startsWith(word.toLowerCase())
    );
    if (!list.length) return null;
    return {
      list,
      from: { line: cursor.line, ch: cursor.ch - word.length },
      to: cursor,
    };
  }

  function pythonHint(editor) {
    return wordHint(editor, PY_HINTS);
  }

  function javascriptHint(editor) {
    return wordHint(editor, JS_HINTS);
  }

  function hintFor(taskId) {
    return (state.languages[taskId] || "python") === "python"
      ? pythonHint
      : javascriptHint;
  }

  function showHints(taskId) {
    const editor = editors.get(taskId);
    if (!editor) return;
    editor.focus();
    editor.showHint({ hint: hintFor(taskId), completeSingle: false });
  }

  function setLanguage(taskId, language) {
    const editor = editors.get(taskId);
    const textarea = document.querySelector(`[data-code="${taskId}"]`);
    if (!editor || !textarea || language === state.languages[taskId]) return;
    const previous = state.languages[taskId] || "python";
    if (!state.codeCache[taskId]) state.codeCache[taskId] = {};
    state.codeCache[taskId][previous] = editor.getValue();
    const fallback =
      language === "javascript"
        ? textarea.dataset.starterJs
        : textarea.dataset.starterPython;
    const next = state.codeCache[taskId][language] ?? fallback ?? "";
    state.languages[taskId] = language;
    editor.setOption("mode", language === "javascript" ? "javascript" : "python");
    editor.setValue(next);
    $$(`[data-language-task="${taskId}"]`).forEach((button) => {
      const active = button.dataset.language === language;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
    });
    queueSave(taskId, true);
  }

  function setupEditors() {
    if (!window.CodeMirror) return;
    $$("[data-code]").forEach((textarea) => {
      const taskId = textarea.dataset.code;
      state.languages[taskId] = textarea.dataset.language || "python";
      const editor = window.CodeMirror.fromTextArea(textarea, {
        mode: state.languages[taskId] === "javascript" ? "javascript" : "python",
        theme: "exam-dark",
        lineNumbers: true,
        indentUnit: 4,
        tabSize: 4,
        indentWithTabs: false,
        smartIndent: true,
        autoCloseBrackets: true,
        matchBrackets: true,
        styleActiveLine: true,
        dragDrop: false,
        lineWrapping: false,
        scrollbarStyle: "native",
        viewportMargin: 20,
        extraKeys: {
          Tab: (cm) => {
            if (cm.somethingSelected()) cm.indentSelection("add");
            else cm.replaceSelection("    ", "end");
          },
          "Shift-Tab": (cm) => cm.indentSelection("subtract"),
          "Ctrl-Enter": () => runTask(taskId),
          "Cmd-Enter": () => runTask(taskId),
          "Ctrl-Space": (cm) =>
            cm.showHint({ hint: hintFor(taskId), completeSingle: false }),
          "Ctrl-/": "toggleComment",
          "Cmd-/": "toggleComment",
          "Ctrl-F": "find",
          "Cmd-F": "find",
          "Ctrl-G": "findNext",
          "Shift-Ctrl-G": "findPrev",
        },
      });
      editor.on("beforeChange", (cm, change) => {
        if (change.origin === "paste" || change.origin === "drop") change.cancel();
      });
      editor.on("change", () => queueSave(taskId));
      editor.on("cursorActivity", () => updateCursor(taskId, editor));
      const input = editor.getInputField();
      if (input) input.setAttribute("aria-label", `Код решения ${taskId}`);
      editors.set(taskId, editor);
      updateCursor(taskId, editor);
    });
    $$("[data-language-task]").forEach((button) => {
      button.addEventListener("click", () => {
        setLanguage(button.dataset.languageTask, button.dataset.language);
      });
    });
    requestAnimationFrame(() => editors.forEach((editor) => editor.refresh()));
  }

  function setSaveStatus(taskId, text, saving = false) {
    const el = document.querySelector(`[data-save-status="${taskId}"]`);
    if (!el) return;
    el.textContent = text;
    el.classList.toggle("saving", saving);
  }

  async function postJson(url, body) {
    if (!state.pageReady) await syncState();
    if (state.violation || state.finished || state.navigating) throw new Error("Exam closed");
    const response = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { ...pageHeaders, "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    let data = {};
    try {
      data = await response.json();
    } catch (_) {}
    return { response, data };
  }

  async function saveCode(taskId) {
    if (state.finished || state.navigating || state.violation) return;
    const code = codeFor(taskId);
    if (code.length > cfg.maxCodeChars) {
      setSaveStatus(taskId, "слишком длинный код");
      return;
    }
    setSaveStatus(taskId, "сохранение…", true);
    try {
      const { response, data } = await postJson(cfg.saveUrl, {
        task_id: taskId,
        code,
        language: state.languages[taskId] || "python",
      });
      if (response.status === 403) return redirectToBanned();
      if (!response.ok) {
        if (data.status === "banned") return redirectToBanned();
        if (data.status === "finished") return redirectToResult();
        setSaveStatus(taskId, "не сохранено");
        return;
      }
      setSaveStatus(taskId, "сохранено");
    } catch (_) {
      setSaveStatus(taskId, "нет связи");
    }
  }

  function queueSave(taskId, immediate = false) {
    const existing = state.saveTimers.get(taskId);
    if (existing) clearTimeout(existing);
    if (immediate) {
      state.saveTimers.delete(taskId);
      saveCode(taskId);
      return;
    }
    const timer = setTimeout(() => {
      state.saveTimers.delete(taskId);
      saveCode(taskId);
    }, 700);
    state.saveTimers.set(taskId, timer);
  }

  function runTask(taskId) {
    if (!state.fullscreenArmed || state.finished || state.violation || state.running.has(taskId)
        || state.solved[taskId] || state.attempts[taskId] <= 0) return;
    const check = checkTask(taskId).finally(() => {
      state.running.delete(taskId);
      updateRunButton(taskId);
    });
    state.running.set(taskId, check);
  }

  async function checkTask(taskId) {
    const code = codeFor(taskId);
    if (!code.trim()) {
      writeResult(taskId, "Сначала напишите решение.", "warn");
      return;
    }
    if (code.length > cfg.maxCodeChars) {
      writeResult(taskId, `Код длиннее ${cfg.maxCodeChars} символов.`, "warn");
      return;
    }
    const button = document.querySelector(`[data-run="${taskId}"]`);
    if (button) {
      button.disabled = true;
      button.textContent = "Проверяем…";
    }
    writeResult(taskId, "Выполняем скрытые тесты…", "warn");

    try {
      const { response, data } = await postJson(cfg.runUrl, {
        task_id: taskId,
        code,
        language: state.languages[taskId] || "python",
      });
      if (response.status === 403) return redirectToBanned();

      if (data.status === "banned") return redirectToBanned();
      if (data.status === "finished" || data.error === "timeout") {
        state.navigating = true;
        return window.location.replace(cfg.resultUrl);
      }
      if (response.status === 429 && data.error === "attempts_exhausted") {
        state.attempts[taskId] = 0;
        updateAttempts(taskId);
        writeResult(taskId, "Попытки запуска закончились.", "bad");
        return;
      }
      if (!response.ok) {
        writeResult(taskId, "Не удалось выполнить проверку. Попробуйте ещё раз.", "bad");
        return;
      }

      state.attempts[taskId] = Number(data.attempts_left);
      state.totals[taskId] = Number(data.total);
      updateAttempts(taskId);
      if (data.solved) {
        setSolved(taskId, true);
        writeResult(
          taskId,
          data.mode === "notebook"
            ? "Проверка пройдена: ответ верный."
            : `Задача решена: ${data.passed} из ${data.total} тестов.`,
          "ok"
        );
        if (data.stdout) {
          const box = document.querySelector(`[data-result="${taskId}"]`);
          if (box) addDebugOutput(box, data.stdout);
        }
        if (Object.values(state.solved).filter(Boolean).length === cfg.totalTasks) {
          showAllSolved();
        }
        queueSave(taskId, true);
        return;
      }

      renderRunResult(taskId, data);
      queueSave(taskId, true);
    } catch (_) {
      writeResult(taskId, "Нет связи с сервером проверки. Попробуйте ещё раз.", "bad");
    }
  }

  function redirectToResult() {
    if (state.navigating) return;
    state.navigating = true;
    window.location.replace(cfg.resultUrl);
  }

  let maskGeneration = 0;
  function concealExam(permanent = false) {
    const generation = ++maskGeneration;
    document.documentElement.classList.add("exam-masked");
    if (permanent) return;
    setTimeout(() => {
      if (generation !== maskGeneration || state.violation || state.navigating) return;
      document.documentElement.classList.remove("exam-masked");
    }, 2000);
  }

  async function watchCaptureKeys() {
    if (!cfg.maskUrl || state.violation || state.navigating || state.finished) return;
    let delay = 0;
    try {
      const response = await fetch(`${cfg.maskUrl}?seq=${cfg.maskSeq}`, {
        method: "POST", headers: pageHeaders, credentials: "same-origin", cache: "no-store",
      });
      if (response.status === 403) return redirectToBanned();
      if (!response.ok) throw Error();
      if (response.status !== 204) {
        const signal = await response.json();
        if (state.violation || state.navigating || state.finished) return;
        if (signal.status === "banned") return redirectToBanned();
        if (signal.status === "finished") return;
        if (!Number.isSafeInteger(signal.seq)) throw Error();
        cfg.maskSeq = signal.seq;
        concealExam();
      }
    } catch (_) {
      delay = 1000;
    }
    setTimeout(watchCaptureKeys, delay);
  }

  function redirectToBanned() {
    if (state.navigating) return;
    concealExam(true);
    state.navigating = true;
    window.location.replace(cfg.bannedUrl);
  }

  // Only one frame may consume the current server challenge. Focus and
  // fullscreen events can arrive together on the same animation frame.
  let syncChain = Promise.resolve();
  function syncState() {
    syncChain = syncChain.then(() => sendHeartbeat(true));
    return syncChain;
  }

  async function sendHeartbeat(allowRetry) {
    if (state.finished || state.navigating || state.violation) return;
    if (document.visibilityState !== "visible" || !document.hasFocus()) return;
    if (state.fullscreenArmed && !cfg.desktopMode && !currentFullscreenElement()) return;
    const mode = state.fullscreenArmed ? (cfg.desktopMode ? "kiosk" : "fullscreen") : "gate";
    try {
      const response = await fetch(cfg.stateUrl, {
        method: "POST",
        headers: { ...pageHeaders, "X-Exam-Mode": mode, "X-Exam-Heartbeat": cfg.heartbeatKey },
        credentials: "same-origin",
        cache: "no-store",
      });
      if (response.status === 403) return redirectToBanned();
      const data = await response.json();
      if (state.violation || state.finished || state.navigating) return;
      if (data.heartbeatKey) cfg.heartbeatKey = data.heartbeatKey;
      if (response.status === 409 && data.heartbeatKey && allowRetry) {
        return sendHeartbeat(false);
      }
      if (!response.ok) return;
      if (data.status === "banned") return redirectToBanned();
      if (data.status === "finished") return redirectToResult();
      if (mode !== "gate") state.pageReady = true;
      state.deadline = performance.now() + Number(data.remaining_seconds) * 1000;
      for (const task of data.tasks) {
        if (task.solved && !state.solved[task.id]) setSolved(task.id, true);
        state.attempts[task.id] = Number(task.attempts_left);
        updateAttempts(task.id);
      }
      if (Number(data.remaining_seconds) <= 0) expire();
    } catch (_) {
      // The server-side heartbeat monitor handles a lost connection.
    }
  }

  async function finishExam() {
    if (!state.fullscreenArmed || state.finished || state.violation || confirmFinish.disabled) return;
    confirmFinish.disabled = true;
    cancelFinish.disabled = true;
    for (const timer of state.saveTimers.values()) clearTimeout(timer);
    state.saveTimers.clear();
    await Promise.all(state.running.values());
    if (state.finished || state.navigating || state.violation) return;
    await Promise.all(
      cfg.tasks.map(async (task) => {
        try {
          await postJson(cfg.saveUrl, {
            task_id: task.id,
            code: codeFor(task.id),
            language: state.languages[task.id] || "python",
          });
        } catch (_) {
          // The last autosave is still a valid fallback.
        }
      })
    );
    if (state.violation || state.navigating) return;
    try {
      // Keep observing the window until the server confirms the final status.
      const { response, data } = await postJson(cfg.finishUrl, {});
      if (state.violation || state.navigating) return;
      if (data.status === "banned" || response.status === 403) return redirectToBanned();
      if (!response.ok || data.status !== "finished") throw new Error("finish failed");
      state.finished = true;
      redirectToResult();
    } catch (_) {
      confirmFinish.disabled = false;
      cancelFinish.disabled = false;
      closeFinishModal();
      writeResult(state.current, "Не удалось подтвердить сдачу. Повторите попытку.", "warn");
      syncState();
    }
  }

  function expire() {
    if (state.finished || state.navigating || state.violation) return;
    state.finished = true;
    state.navigating = true;
    fetch(cfg.finishUrl, {
      method: "POST",
      credentials: "same-origin",
      headers: { ...pageHeaders, "Content-Type": "application/json" },
      body: "{}",
      keepalive: true,
    }).finally(() => window.location.replace(cfg.resultUrl));
  }

  function reportPendingViolation() {
    if (!state.violation || state.finished || state.navigating) return;
    fetch(cfg.violationUrl, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: state.violation,
      keepalive: true,
    }).then((response) => {
      if (response.ok) redirectToBanned();
    }).catch(() => {});
  }

  function sendViolation(reason) {
    if (state.finished || state.navigating || state.violation) return;
    concealExam(true);
    // Keep the first observation across a page freeze. A queued beacon alone
    // cannot confirm delivery, and the page may resume before the lease ends.
    state.violation = JSON.stringify({ reason, page_key: cfg.pageKey });
    try {
      const blob = new Blob([state.violation], { type: "application/json" });
      navigator.sendBeacon(cfg.violationUrl, blob);
    } catch (_) {}
    reportPendingViolation();
    setTimeout(reportPendingViolation, 250);
    setTimeout(redirectToBanned, 1200);
  }

  function handleVisibility() {
    if (document.hidden || document.visibilityState !== "visible") {
      sendViolation("tab_switch");
    }
  }

  function handlePageHide() {
    if (state.finished || state.navigating || state.violation) return;
    sendViolation("page_closed");
    // Keep the latest code if the browser still allows a keepalive request.
    if (state.current) {
      try {
        fetch(cfg.saveUrl, {
          method: "POST",
          credentials: "same-origin",
          headers: { ...pageHeaders, "Content-Type": "application/json" },
          body: JSON.stringify({
            task_id: state.current,
            code: codeFor(state.current),
            language: state.languages[state.current] || "python",
          }),
          keepalive: true,
        }).catch(() => {});
      } catch (_) {}
    }
  }

  // ---------------------------------------------------------------- fullscreen
  function currentFullscreenElement() {
    return document.fullscreenElement || document.webkitFullscreenElement || null;
  }

  function fullscreenRequest() {
    const root = document.documentElement;
    return root.requestFullscreen || root.webkitRequestFullscreen || null;
  }

  function markFocus() {
    const now = performance.now();
    if (!state.everFocused) {
      state.everFocused = true;
      state.focusReadyAt = now + 1500;
    }
  }

  function armFullscreen() {
    state.fullscreenArmed = true;
    state.fullscreenPending = false;
    markFocus();
    state.focusReadyAt = Math.max(state.focusReadyAt, performance.now() + 800);
    state.screenFilled = fillsScreen();
    if (fullscreenGate) fullscreenGate.hidden = true;
    if (fullscreenError) fullscreenError.textContent = "";
    document.querySelector(".exam-topbar")?.removeAttribute("inert");
    document.querySelector(".exam-layout")?.removeAttribute("inert");
    focusEditor(state.current);
    lockKeyboard();
    syncState();
  }

  function lockKeyboard() {
    try {
      if (navigator.keyboard && typeof navigator.keyboard.lock === "function") {
        navigator.keyboard.lock().catch(() => {});
      }
    } catch (_) {
      // Keyboard Lock is unavailable on insecure origins; focus-loss ban remains.
    }
  }

  function handleWindowBlur() {
    if (!state.everFocused || state.finished || state.navigating || state.violation) return;
    if (state.fullscreenPending || (!state.pageReady && performance.now() < state.focusReadyAt)) return;
    sendViolation("focus_lost");
  }

  function fillsScreen() {
    return window.outerWidth >= screen.width - 12 && window.outerHeight >= screen.height - 12;
  }

  function checkWindowFocus() {
    if (!state.everFocused || state.finished || state.navigating || state.violation) return;
    if (state.fullscreenPending || (!state.pageReady && performance.now() < state.focusReadyAt)) return;
    if (document.hidden || document.visibilityState !== "visible") return sendViolation("tab_switch");
    if (state.fullscreenArmed && !cfg.desktopMode && !currentFullscreenElement()) {
      return sendViolation("fullscreen_exit");
    }
    if (!document.hasFocus()) return sendViolation("focus_lost");
    if (!state.fullscreenArmed) return;
    if (!window.innerWidth || !window.innerHeight) return sendViolation("window_minimized");
    if (fillsScreen()) {
      state.screenFilled = true;
      state.resizeSince = null;
    } else if (state.screenFilled) {
      state.resizeSince ??= performance.now();
      if (performance.now() - state.resizeSince >= 500) sendViolation("kiosk_exit");
    }
  }

  function handleWindowFocus() {
    markFocus();
    syncState();
  }

  const ALLOWED_CTRL_KEYS = new Set([
    "a", "c", "v", "x", "z", "y", "f", "g", "space", "enter",
    "backspace", "delete", "arrowleft", "arrowright", "home", "end", "/", ".",
  ]);

  // Keep editing shortcuts local to the current exam. Never inspect, clear or
  // write the system clipboard, including the X11 primary selection.
  let localClip = "";

  function blockTransfer(event) {
    event.preventDefault();
    event.stopImmediatePropagation();
  }

  function transferInsideExam(event, action) {
    blockTransfer(event);
    if (event.isTrusted === false) return;
    if (!state.fullscreenArmed || state.finished || state.violation) return;
    const editor = editors.get(state.current);
    const field = document.activeElement;
    const inEditor = editor?.hasFocus();
    const inTextField = field instanceof HTMLTextAreaElement
      || (field instanceof HTMLInputElement && field.type === "text");

    if (action !== "paste") {
      if (inEditor) {
        localClip = editor.getSelection();
      } else if (inTextField) {
        localClip = field.value.slice(field.selectionStart, field.selectionEnd);
      } else {
        localClip = window.getSelection()?.toString() || "";
      }
      if (!localClip || action === "copy") return;
    }

    if (!localClip) {
      setSaveStatus(state.current, "вставка извне запрещена");
      return;
    }
    const text = action === "cut" ? "" : localClip;
    if (inEditor) {
      if (editor.getValue().length - editor.getSelection().length + text.length <= cfg.maxCodeChars) {
        editor.replaceSelection(text, "end", "exam-clipboard");
      }
    } else if (inTextField && !field.readOnly) {
      field.setRangeText(text, field.selectionStart, field.selectionEnd, "end");
      if (field.dataset.code) queueSave(field.dataset.code);
    }
  }

  function clipboardShortcut(event) {
    if (event.altKey) return null;
    if (event.shiftKey && event.key === "Insert") return "paste";
    if (!event.ctrlKey && !event.metaKey) return null;
    if (event.key === "Insert") return "copy";
    const actions = { KeyC: "copy", KeyX: "cut", KeyV: "paste" };
    return actions[event.code] || null;
  }

  function isBlockedShortcut(event) {
    const key = event.key;
    const lower = key === " " ? "space" : key.toLowerCase();
    if (/^f\d{1,2}$/i.test(key)) return true;
    if (key === "Meta" || key === "ContextMenu" || lower === "printscreen") return true;

    if (event.altKey && !event.ctrlKey && !event.metaKey) {
      return ["tab", "escape", "f4", "space", "enter", "arrowleft", "arrowright"].includes(lower);
    }

    if (event.ctrlKey || event.metaKey) {
      if (event.altKey) return false; // AltGr must keep working for keyboard layouts.
      if (event.shiftKey) {
        return !["z", "g", "arrowleft", "arrowright", "home", "end"].includes(lower);
      }
      return !ALLOWED_CTRL_KEYS.has(lower);
    }
    return false;
  }

  function captureShortcut(event) {
    return event.key === "PrintScreen" || event.code === "PrintScreen"
      || (event.metaKey && event.shiftKey && event.code === "KeyS");
  }

  function handleKeyDown(event) {
    if (event.isTrusted === false) return blockTransfer(event);
    if (captureShortcut(event)) {
      concealExam();
      return blockTransfer(event);
    }
    markFocus();
    const action = clipboardShortcut(event);
    if (action) return transferInsideExam(event, action);
    if (!isBlockedShortcut(event)) return;
    event.preventDefault();
    event.stopImmediatePropagation();
  }

  // Run after the editor and calculator have handled Escape. The browser
  // can reserve this key, so visibility checks remain independent of it.
  let escapeCheckPending = false;
  function handleEscape(event) {
    if (event.key !== "Escape" || !state.fullscreenArmed || state.finished
        || state.navigating || state.violation) return;
    event.preventDefault();
    if (event.repeat || escapeCheckPending) return;
    checkWindowFocus();
    escapeCheckPending = true;
    syncState().finally(() => { escapeCheckPending = false; });
  }

  async function enterFullscreen() {
    if (cfg.desktopMode) {
      armFullscreen();
      return;
    }
    const request = fullscreenRequest();
    if (!request || document.fullscreenEnabled === false) {
      if (fullscreenError) {
        fullscreenError.textContent = "Этот браузер не поддерживает полноэкранный режим. Откройте экзамен в актуальном Chromium.";
      }
      return;
    }
    if (fullscreenError) fullscreenError.textContent = "";
    state.fullscreenPending = true;
    fullscreenButton.disabled = true;
    try {
      const attempt = request.call(document.documentElement);
      await Promise.race([
        attempt && typeof attempt.then === "function" ? attempt : Promise.resolve(),
        new Promise((resolve) => setTimeout(resolve, 1500)),
      ]);
      if (currentFullscreenElement()) {
        armFullscreen();
      } else if (fullscreenError) {
        fullscreenError.textContent = "Не удалось войти в полноэкранный режим. Разрешите его в браузере и нажмите кнопку ещё раз.";
      }
    } catch (_) {
      if (fullscreenError) {
        fullscreenError.textContent = "Браузер не разрешил полноэкранный режим. Разрешите его и нажмите кнопку ещё раз.";
      }
    } finally {
      fullscreenButton.disabled = false;
      if (!state.fullscreenArmed) state.fullscreenPending = false;
    }
  }

  function handleFullscreenChange() {
    // In the desktop shell the browser is already a borderless kiosk owned by
    // the native guard, so document.fullscreenElement is not the source of truth.
    if (cfg.desktopMode) return;
    if (currentFullscreenElement()) {
      armFullscreen();
      return;
    }
    if (!state.fullscreenArmed || state.finished || state.navigating || state.violation) return;
    sendViolation("fullscreen_exit");
  }

  // ---------------------------------------------------------------- calculator
  const calculatorModal = $("#calculator-modal");
  const calculatorDisplay = $("#calculator-display");
  const calculatorError = $("#calculator-error");
  const calculatorButton = $("#calculator-button");
  let calculatorTrigger = null;

  function calcTokens(expression) {
    const tokens = [];
    let index = 0;
    while (index < expression.length) {
      const char = expression[index];
      if (/\s/.test(char)) {
        index += 1;
        continue;
      }
      if (/[0-9.]/.test(char)) {
        let number = "";
        let dots = 0;
        while (index < expression.length && /[0-9.]/.test(expression[index])) {
          if (expression[index] === ".") dots += 1;
          if (dots > 1) throw new Error("Лишняя точка");
          number += expression[index];
          index += 1;
        }
        if (number === ".") throw new Error("Не число");
        tokens.push(number);
        continue;
      }
      if ("+-*/%()".includes(char)) {
        tokens.push(char);
        index += 1;
        continue;
      }
      throw new Error("Недопустимый символ");
    }
    return tokens;
  }

  function calcEvaluate(expression) {
    const tokens = calcTokens(expression);
    if (!tokens.length) throw new Error("Пустое выражение");
    const output = [];
    const operators = [];
    const precedence = { "+": 1, "-": 1, "*": 2, "/": 2, "%": 2, "u-": 3 };
    let previous = null;
    for (const token of tokens) {
      if (/^[0-9.]+$/.test(token)) {
        output.push(Number(token));
      } else if (token === "(") {
        operators.push(token);
      } else if (token === ")") {
        while (operators.length && operators[operators.length - 1] !== "(") {
          output.push(operators.pop());
        }
        if (!operators.length) throw new Error("Лишняя )");
        operators.pop();
      } else if (precedence[token]) {
        const unary = token === "-" && (previous === null || previous === "(" || precedence[previous]);
        if (unary) {
          operators.push("u-");
        } else {
          while (
            operators.length
            && operators[operators.length - 1] !== "("
            && precedence[operators[operators.length - 1]] >= precedence[token]
          ) {
            output.push(operators.pop());
          }
          operators.push(token);
        }
      }
      previous = token;
    }
    while (operators.length) {
      const operator = operators.pop();
      if (operator === "(") throw new Error("Лишняя (");
      output.push(operator);
    }
    const stack = [];
    for (const token of output) {
      if (typeof token === "number") {
        stack.push(token);
        continue;
      }
      if (token === "u-") {
        if (!stack.length) throw new Error("Недостаточно чисел");
        stack.push(-stack.pop());
        continue;
      }
      if (stack.length < 2) throw new Error("Недостаточно чисел");
      const right = stack.pop();
      const left = stack.pop();
      if (token === "+") stack.push(left + right);
      else if (token === "-") stack.push(left - right);
      else if (token === "*") stack.push(left * right);
      else if (token === "/") {
        if (right === 0) throw new Error("Деление на ноль");
        stack.push(left / right);
      } else if (token === "%") {
        if (right === 0) throw new Error("Деление на ноль");
        stack.push(left % right);
      }
    }
    if (stack.length !== 1 || !Number.isFinite(stack[0])) {
      throw new Error("Ошибка выражения");
    }
    return String(Math.round(stack[0] * 1e12) / 1e12);
  }

  function updateCalculatorDisplay(value) {
    if (!calculatorDisplay) return;
    calculatorDisplay.textContent = value || "0";
  }

  function calculatorInput(key) {
    if (!calculatorDisplay) return;
    if (calculatorError) calculatorError.textContent = "";
    let value = calculatorDisplay.textContent === "0" ? "" : calculatorDisplay.textContent;
    if (key === "C") {
      updateCalculatorDisplay("0");
      return;
    }
    if (key === "back") {
      updateCalculatorDisplay(value.slice(0, -1) || "0");
      return;
    }
    if (key === "neg") {
      updateCalculatorDisplay(value.startsWith("-") ? value.slice(1) : `-${value}`);
      return;
    }
    if (key === "=") {
      try {
        updateCalculatorDisplay(calcEvaluate(value || "0"));
      } catch (error) {
        if (calculatorError) calculatorError.textContent = error.message;
      }
      return;
    }
    if (key === "." && /(^|[+\-*/%(])\.?$/.test(value)) {
      // Allow decimals after an operator or at the start.
    }
    updateCalculatorDisplay(value + key);
  }

  function openCalculator() {
    if (!calculatorModal) return;
    calculatorTrigger = document.activeElement;
    calculatorModal.hidden = false;
    updateCalculatorDisplay("0");
    if (calculatorError) calculatorError.textContent = "";
    setTimeout(() => calculatorDisplay?.focus(), 0);
  }

  function closeCalculator() {
    if (!calculatorModal) return;
    calculatorModal.hidden = true;
    calculatorTrigger?.focus?.();
  }

  calculatorButton?.addEventListener("click", openCalculator);
  $("#calculator-close")?.addEventListener("click", closeCalculator);
  calculatorModal?.addEventListener("click", (event) => {
    if (event.target === calculatorModal) closeCalculator();
  });
  $$("[data-calc]").forEach((button) => {
    button.addEventListener("click", () => calculatorInput(button.dataset.calc));
  });
  document.addEventListener("keydown", (event) => {
    if (!calculatorModal || calculatorModal.hidden) return;
    if (event.key === "Tab") {
      const focusable = Array.from(
        calculatorModal.querySelectorAll(
          'button:not([disabled]), [href], [tabindex]:not([tabindex="-1"])'
        )
      ).filter((element) => !element.hidden);
      if (focusable.length) {
        event.preventDefault();
        const current = focusable.indexOf(document.activeElement);
        const step = event.shiftKey ? -1 : 1;
        const next = (current + step + focusable.length) % focusable.length;
        focusable[next].focus();
      }
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      closeCalculator();
      return;
    }
    if (event.key === "Enter" || event.key === "=") {
      event.preventDefault();
      calculatorInput("=");
      return;
    }
    if (event.key === "Backspace") {
      event.preventDefault();
      calculatorInput("back");
      return;
    }
    if (/^[0-9.+\-*/%()]$/.test(event.key)) {
      event.preventDefault();
      calculatorInput(event.key);
    }
  });

  // ---------------------------------------------------------------- wiring
  $$("[data-task-tab]").forEach((tab) => {
    tab.addEventListener("click", () => activateTask(tab.dataset.taskTab));
  });

  $$("[data-code]").forEach((editor) => {
    const taskId = editor.dataset.code;
    editor.addEventListener("input", () => queueSave(taskId));
    editor.addEventListener("keydown", (event) => {
      if (event.key === "Tab") {
        event.preventDefault();
        const start = editor.selectionStart;
        const end = editor.selectionEnd;
        editor.setRangeText("    ", start, end, "end");
        queueSave(taskId);
      }
      if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        runTask(taskId);
      }
    });
  });

  $$("[data-run]").forEach((button) => {
    button.addEventListener("click", () => runTask(button.dataset.run));
  });

  $$("[data-hint]").forEach((button) => {
    button.addEventListener("click", () => showHints(button.dataset.hint));
  });

  const finishButton = $("#finish-button");
  const cancelFinish = $("#cancel-finish");
  const confirmFinish = $("#confirm-finish");
  let finishTrigger = null;

  function setFinishBackgroundInert(inert) {
    for (const selector of [".exam-topbar", ".exam-layout"]) {
      const element = document.querySelector(selector);
      if (!element) continue;
      if (inert) element.setAttribute("inert", "");
      else element.removeAttribute("inert");
    }
  }

  function openFinishModal() {
    if (!finishModal) return;
    finishTrigger = document.activeElement;
    finishModal.hidden = false;
    setFinishBackgroundInert(true);
    confirmFinish?.focus();
  }

  function closeFinishModal() {
    if (!finishModal) return;
    finishModal.hidden = true;
    setFinishBackgroundInert(false);
    finishTrigger?.focus?.();
  }

  if (finishButton) finishButton.addEventListener("click", openFinishModal);
  cancelFinish?.addEventListener("click", closeFinishModal);
  confirmFinish?.addEventListener("click", finishExam);
  finishModal?.addEventListener("keydown", (event) => {
    if (event.key !== "Tab" || finishModal.hidden) return;
    const focusable = [cancelFinish, confirmFinish].filter(Boolean);
    if (!focusable.length) return;
    const index = focusable.indexOf(document.activeElement);
    if (index === -1) {
      event.preventDefault();
      (event.shiftKey ? focusable[focusable.length - 1] : focusable[0]).focus();
    } else if (event.shiftKey && index <= 0) {
      event.preventDefault();
      focusable[focusable.length - 1].focus();
    } else if (!event.shiftKey && index === focusable.length - 1) {
      event.preventDefault();
      focusable[0].focus();
    }
  });

  document.addEventListener("visibilitychange", handleVisibility);
  document.addEventListener("fullscreenchange", handleFullscreenChange);
  document.addEventListener("webkitfullscreenchange", handleFullscreenChange);
  document.addEventListener("keydown", handleKeyDown, true);
  document.addEventListener("keydown", handleEscape);
  document.addEventListener("keyup", (event) => {
    if (event.isTrusted === false) return blockTransfer(event);
    // Some platforms deliver PrintScreen only on release.
    if (captureShortcut(event)) {
      concealExam();
      blockTransfer(event);
    }
  }, true);
  for (const action of ["keypress", "input", "click"]) {
    document.addEventListener(action, (event) => {
      if (event.isTrusted === false) blockTransfer(event);
    }, true);
  }
  for (const action of ["copy", "cut", "paste"]) {
    document.addEventListener(action, (event) => transferInsideExam(event, action), true);
  }
  for (const action of ["dragstart", "dragover", "drop"]) {
    document.addEventListener(action, blockTransfer, true);
  }
  document.addEventListener("beforeinput", (event) => {
    if (event.isTrusted === false || /^insertFrom(Paste|Drop|Yank)/.test(event.inputType)) {
      blockTransfer(event);
    }
  }, true);
  document.addEventListener("mousedown", (event) => {
    if (event.isTrusted === false || event.button === 1) blockTransfer(event);
  }, true);
  document.addEventListener("pointerdown", (event) => {
    if (event.isTrusted === false) return blockTransfer(event);
    markFocus();
  }, true);
  document.addEventListener("contextmenu", (event) => event.preventDefault());
  window.addEventListener("blur", handleWindowBlur);
  window.addEventListener("resize", checkWindowFocus);
  window.addEventListener("pagehide", handlePageHide);
  document.addEventListener("freeze", handlePageHide);
  document.addEventListener("resume", reportPendingViolation);
  window.addEventListener("online", reportPendingViolation);
  window.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    if (state.violation) reportPendingViolation();
    else sendViolation("page_closed");
  });
  window.addEventListener("focus", handleWindowFocus);
  if (fullscreenButton) fullscreenButton.addEventListener("click", enterFullscreen);
  setInterval(checkWindowFocus, 500);

  setupEditors();
  state.current = cfg.tasks[0] ? cfg.tasks[0].id : null;
  if (state.current) activateTask(state.current);

  if (cfg.desktopMode) {
    watchCaptureKeys();
    if (fullscreenGate) fullscreenGate.hidden = true;
    armFullscreen();
  } else {
    document.querySelector(".exam-topbar")?.setAttribute("inert", "");
    document.querySelector(".exam-layout")?.setAttribute("inert", "");
    if (currentFullscreenElement()) {
      armFullscreen();
    } else if (!fullscreenRequest() || document.fullscreenEnabled === false) {
      if (fullscreenError) {
        fullscreenError.textContent = "Этот браузер не поддерживает полноэкранный режим. Откройте экзамен в актуальном Chromium.";
      }
    }
  }
  if (
    !cfg.desktopMode
    && fullscreenGate
    && !fullscreenGate.hidden
    && !currentFullscreenElement()
  ) {
    fullscreenButton?.focus();
  }
  tick();
  setInterval(tick, 250);
  if (!state.fullscreenArmed) syncState();
  // A background/minimized browser may keep timers running while frames
  // stop. A heartbeat requires a fresh render as well as a visible window.
  let pendingFrame = false;
  setInterval(() => {
    if (pendingFrame) return;
    pendingFrame = true;
    requestAnimationFrame(() => {
      pendingFrame = false;
      checkWindowFocus();
      syncState();
    });
  }, cfg.desktopMode ? 1500 : 5000);
})();
