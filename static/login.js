const form = document.getElementById("login");
const field = form.elements.password;
const button = form.querySelector("button");
const error = document.getElementById("error");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  error.textContent = "";
  button.disabled = true;
  try {
    const response = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password: field.value }),
    });
    if (response.ok) {
      location.replace("/");
      return;
    }
    const body = await response.json().catch(() => ({}));
    error.textContent = body.error ?? `Login failed (${response.status})`;
    field.select();
  } catch {
    error.textContent = "Cannot reach the server";
  }
  button.disabled = false;
});
