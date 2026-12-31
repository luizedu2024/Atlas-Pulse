(() => {
  const panel = document.getElementById("health-alert");
  if (!panel) return;

  let pending = null;
  let previous = "";

  function show(date, due) {
    const snapshot = JSON.stringify([date, due]);
    if (previous === snapshot) return;
    previous = snapshot;
    panel.replaceChildren();
    if (date !== panel.dataset.date) {
      const link = document.createElement("a");
      link.href = panel.dataset.agendaUrl;
      link.textContent = "O dia mudou. Atualizar agenda de hoje";
      panel.append(link);
    }
    for (const reminder of due) {
      const row = document.createElement("div");
      const label = document.createElement("span");
      label.textContent = "Medicamento · " + reminder.time + " · " + reminder.name;
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = "Confirmar lembrete";
      button.addEventListener("click", () => refresh(reminder, date));
      row.append(label, button);
      panel.append(row);
    }
    panel.hidden = !panel.childElementCount;
  }

  async function refresh(reminder, date) {
    if (!reminder && (pending || document.hidden)) return;
    if (pending) pending.abort();
    const controller = new AbortController();
    pending = controller;
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      if (reminder) {
        panel.querySelectorAll("button").forEach(button => { button.disabled = true; });
        const result = await fetch(reminder.confirm_url, {
          method: "POST",
          signal: controller.signal,
          mode: "same-origin",
          redirect: "error",
          headers: { "X-CSRFToken": document.querySelector("[name=csrfmiddlewaretoken]").value },
          body: new URLSearchParams({ date }),
        });
        if (!result.ok) throw new Error();
        const status = document.querySelector(`[data-confirmed-id="${reminder.id}"]`);
        if (status && date === panel.dataset.date) status.hidden = false;
      }
      const response = await fetch(panel.dataset.url, {
        signal: controller.signal,
        cache: "no-store", mode: "same-origin", redirect: "error",
      });
      if (!response.ok) throw new Error();
      const data = await response.json();
      show(data.date, data.due);
    } catch {
      if (pending !== controller) return;
      previous = "";
      panel.hidden = false;
      panel.textContent = "Não foi possível atualizar os lembretes. Confira a conexão e recarregue a página.";
    } finally {
      clearTimeout(timeout);
      if (pending === controller) {
        pending = null;
        panel.querySelectorAll("button").forEach(button => { button.disabled = false; });
      }
    }
  }

  refresh();
  setInterval(() => refresh(), 30000);
  document.addEventListener("visibilitychange", () => refresh());
})();
