document.querySelectorAll(".subscribe form").forEach((form) => {
  const button = form.querySelector("button");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const body = new URLSearchParams(new FormData(form));
    body.set("first_url", location.href);
    body.set("current_url", location.href);
    body.set("current_referrer", document.referrer);
    button.disabled = true;
    button.textContent = "subscribing…";
    try {
      await fetch(form.action, { method: "POST", mode: "no-cors", body });
      const note = document.createElement("p");
      note.className = "subscribed";
      note.setAttribute("role", "status");
      note.textContent = "you’re in. new essays will come to your inbox.";
      form.replaceWith(note);
    } catch {
      button.disabled = false;
      button.textContent = "try again";
    }
  });
});
