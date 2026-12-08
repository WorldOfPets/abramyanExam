(() => {
  "use strict";

  const cards = Array.from(document.querySelectorAll("[data-exam-card]"));
  const startButton = document.getElementById("start-button");
  const startNote = document.getElementById("start-note");

  function selectedCard() {
    return cards.find((card) => card.querySelector("input")?.checked) || cards[0];
  }

  function syncSelection() {
    for (const card of cards) {
      card.classList.toggle("selected", Boolean(card.querySelector("input")?.checked));
    }
    const card = selectedCard();
    if (card && startButton) {
      const title = card.querySelector(".exam-title")?.textContent?.trim();
      const minutes = card.querySelector(".exam-meta b")?.textContent?.trim();
      const pick = card.dataset.pick || "5";
      startButton.textContent = title ? `Начать: ${title}` : "Начать экзамен";
      if (startNote && minutes) {
        startNote.textContent = `Билет из ${pick} задач · ${minutes} · таймер запустится сразу.`;
      }
    }
  }

  for (const card of cards) {
    const input = card.querySelector("input");
    if (!input) continue;
    input.addEventListener("change", syncSelection);
  }
  syncSelection();

  const examForm = document.getElementById("exam-form");
  examForm?.addEventListener("submit", () => {
    if (!startButton) return;
    startButton.disabled = true;
    startButton.textContent = "Начинаем…";
  });

  const teacherToggle = document.getElementById("teacher-toggle");
  const teacherLogin = document.getElementById("teacher-login");
  const teacherToken = document.getElementById("teacher-token");

  if (teacherToggle && teacherLogin) {
    teacherToggle.addEventListener("click", () => {
      teacherLogin.hidden = !teacherLogin.hidden;
      if (!teacherLogin.hidden) teacherToken?.focus();
    });
    teacherLogin.addEventListener("submit", (event) => {
      event.preventDefault();
      const token = teacherToken?.value.trim() || "";
      if (!token) return;
      window.location.href = `/teacher?token=${encodeURIComponent(token)}`;
    });
  }

  for (const button of document.querySelectorAll("[data-desktop-exit]")) {
    button.addEventListener("click", async () => {
      button.disabled = true;
      const original = button.textContent;
      button.textContent = "Закрываем…";
      try {
        const response = await fetch("/api/desktop/request-exit", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: "{}",
        });
        if (!response.ok) {
          const data = await response.json().catch(() => ({}));
          throw new Error(data.detail || "Экзамен ещё идёт");
        }
        button.textContent = "Приложение закрывается";
      } catch (error) {
        button.disabled = false;
        button.textContent = original;
        window.alert(error.message || "Не удалось закрыть приложение.");
      }
    });
  }
})();
