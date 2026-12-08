(() => {
  "use strict";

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
