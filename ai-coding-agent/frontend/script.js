async function run() {
  const taskInput = document.getElementById("task");
  const task = taskInput.value.trim();
  if (!task) return;

  const chat = document.getElementById("chat");
  const button = document.querySelector("#input-bar button");

  // user bubble
  const userBubble = document.createElement("div");
  userBubble.className = "user-bubble";
  userBubble.textContent = task;
  chat.appendChild(userBubble);

  taskInput.value = "";
  button.disabled = true;

  // intro line
  const intro = document.createElement("p");
  intro.className = "intro-line";
  intro.textContent = "Generating a solution for: " + task;
  chat.appendChild(intro);

  try {
    const response = await fetch("/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task: task, max_iterations: 5 })
    });

    if (!response.ok) {
      intro.textContent = "Error: " + response.status + " " + response.statusText;
      return;
    }

    const data = await response.json();
    intro.textContent = data.success
      ? "Here's a working Python solution."
      : "Here's the best attempt (tests did not fully pass).";

    // code panel
    const wrapper = document.createElement("div");
    wrapper.className = "code-wrapper";

    const header = document.createElement("div");
    header.className = "code-header";

    const lang = document.createElement("span");
    lang.className = "code-lang";
    lang.textContent = "Python";
    header.appendChild(lang);

    const actions = document.createElement("div");
    actions.className = "code-actions";

    const copyBtn = document.createElement("button");
    copyBtn.textContent = "Copy";
    copyBtn.onclick = () => {
      navigator.clipboard.writeText(data.answer);
      copyBtn.textContent = "Copied!";
      setTimeout(() => (copyBtn.textContent = "Copy"), 1500);
    };
    actions.appendChild(copyBtn);
    header.appendChild(actions);

    wrapper.appendChild(header);

    const pre = document.createElement("pre");
    const code = document.createElement("code");
    code.textContent = data.answer;
    pre.appendChild(code);
    wrapper.appendChild(pre);

    chat.appendChild(wrapper);

    // output panel
    const outputHeading = document.createElement("h3");
    outputHeading.className = "output-heading";
    outputHeading.textContent = "Test Result";
    chat.appendChild(outputHeading);

    const outputBox = document.createElement("pre");
    outputBox.className = "output-box " + (data.success ? "output-pass" : "output-fail");
    outputBox.textContent = data.success ? "All tests passed." : "Some tests failed.";
    chat.appendChild(outputBox);

    chat.scrollTop = chat.scrollHeight;
  } catch (err) {
    intro.textContent = "Request failed: " + err;
  } finally {
    button.disabled = false;
  }
}

document.getElementById("task").addEventListener("keydown", function (e) {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    run();
  }
});