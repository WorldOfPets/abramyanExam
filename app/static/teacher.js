(() => {
  "use strict";

  for (const button of document.querySelectorAll("[data-teacher-exit]")) {
    button.addEventListener("click", async () => {
      const confirmed = window.confirm(
        "Закрыть приложение? Активные экзамены будут прерваны и помечены как дисквалифицированные."
      );
      if (!confirmed) return;
      button.disabled = true;
      button.textContent = "Закрываем…";
      try {
        const response = await fetch("/api/desktop/force-exit", {
          method: "POST",
          credentials: "same-origin",
          headers: {
            "Content-Type": "application/json",
            "X-Teacher-Token": button.dataset.token || "",
          },
          body: "{}",
        });
        if (!response.ok) throw new Error("Не удалось закрыть приложение");
        button.textContent = "Приложение закрывается";
      } catch (error) {
        button.disabled = false;
        button.textContent = "Закрыть приложение";
        window.alert(error.message);
      }
    });
  }
})();
