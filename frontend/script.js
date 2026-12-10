
/*
 * MEET MIND AI
 * Frontend: HTML, CSS, JavaScript
 * Backend: FastAPI
 *
 * Expected endpoints:
 * GET  /api/health
 * POST /api/process-with-chat
 * POST /api/ask/{session_id}
 * POST /api/download-audio
 * POST /api/upload-process (requires backend upload route)
 *
 * Languages:
 * English -> Whisper
 * Hindi   -> Sarvam AI
 * Telugu  -> Sarvam AI
 */

const API_BASE = "http://127.0.0.1:8000";

const $ = (id) => document.getElementById(id);

let activeSessionId = null;
let busy = false;

// --------------------------------------------------
// Loading and error handling
// --------------------------------------------------

function setBusy(
  on,
  title = "Preparing your meeting...",
  message = "This can take a few minutes."
) {
  busy = on;

  $("busy").classList.toggle("hide", !on);
  $("busyTitle").textContent = title;
  $("busyMessage").textContent = message;

  $("processUrl").disabled = on;
  $("chooseFile").disabled = on;

  $("uploadProcess").disabled =
    on || !$("fileInput").files.length;
}

function showError(message) {
  $("errorText").textContent =
    message || "An unexpected error occurred.";

  $("error").classList.remove("hide");
}

function clearError() {
  $("error").classList.add("hide");
}

// --------------------------------------------------
// API request helper
// --------------------------------------------------

async function api(url, options = {}) {
  let response;

  try {
    response = await fetch(url, options);
  } catch (error) {
    throw new Error(
      "Cannot connect to the FastAPI backend. " +
      "Make sure your backend is running at " +
      API_BASE
    );
  }

  const contentType =
    response.headers.get("content-type") || "";

  let data;

  if (contentType.includes("application/json")) {
    data = await response.json();
  } else {
    data = await response.text();
  }

  if (!response.ok) {
    const message =
      typeof data === "object" && data !== null
        ? data.detail || data.message || JSON.stringify(data)
        : data;

    throw new Error(message || `HTTP error ${response.status}`);
  }

  return data;
}

// --------------------------------------------------
// Backend connection status
// --------------------------------------------------

async function checkBackend() {
  try {
    await api(`${API_BASE}/api/health`);

    $("apiDot").className = "online";
    $("apiText").textContent = "Backend connected";
  } catch (error) {
    $("apiDot").className = "offline";
    $("apiText").textContent = "Backend not reachable";

    console.warn("Backend health check failed:", error.message);
  }
}

// --------------------------------------------------
// Source tabs
// --------------------------------------------------

function switchTab(tab) {
  document.querySelectorAll(".tab").forEach((button) => {
    button.classList.toggle(
      "selected",
      button.dataset.tab === tab
    );
  });

  $("youtubePane").classList.toggle(
    "hide",
    tab !== "youtube"
  );

  $("uploadPane").classList.toggle(
    "hide",
    tab !== "upload"
  );
}

// --------------------------------------------------
// Display formatting
// --------------------------------------------------

function displayValue(value) {
  if (
    value === null ||
    value === undefined ||
    value === ""
  ) {
    return "No information returned.";
  }

  if (Array.isArray(value)) {
    return value
      .map((item, index) => {
        const text =
          typeof item === "string"
            ? item
            : JSON.stringify(item, null, 2);

        return `${index + 1}. ${text}`;
      })
      .join("\n");
  }

  if (typeof value === "object") {
    return JSON.stringify(value, null, 2);
  }

  return String(value);
}

// --------------------------------------------------
// Render meeting results
// --------------------------------------------------

function showResults(data) {
  activeSessionId = data.session_id || null;

  $("meetingTitle").textContent =
    data.title || "Meeting insights";

  $("crumb").textContent =
    data.title || "Meeting";

  $("summaryContent").textContent =
    displayValue(data.summary);

  $("actionsContent").textContent =
    displayValue(data.action_items);

  $("decisionsContent").textContent =
    displayValue(data.key_decisions);

  $("questionsContent").textContent =
    displayValue(data.open_questions);

  $("transcriptContent").textContent =
    displayValue(data.transcript);

  // Transcript word count
  const transcript =
    typeof data.transcript === "string"
      ? data.transcript.trim()
      : "";

  const words = transcript
    ? transcript.split(/\s+/).filter(Boolean).length
    : 0;

  $("transcriptCount").textContent = words
    ? `${words.toLocaleString()} words`
    : "Ready";

  // Action item count
  const actions = data.action_items;

  let actionCount = 0;

  if (Array.isArray(actions)) {
    actionCount = actions.length;
  } else if (actions) {
    actionCount = String(actions)
      .split("\n")
      .filter((line) => line.trim()).length;
  }

  $("actionCount").textContent = actionCount
    ? `${actionCount} item${actionCount === 1 ? "" : "s"}`
    : "Reviewed";

  // Reset chat for the new meeting
  $("chatMessages").replaceChildren();

  appendMessage(
    "Your meeting is ready! Ask me about a decision, deadline, action item, or anything discussed in the recording.",
    "assistant"
  );

  $("results").classList.remove("hide");

  $("results").scrollIntoView({
    behavior: "smooth",
    block: "start"
  });
}

// --------------------------------------------------
// Download YouTube audio
// --------------------------------------------------

async function downloadYoutubeAudio(source) {
  const response = await fetch(
    `${API_BASE}/api/download-audio`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        url: source
      })
    }
  );

  if (!response.ok) {
    let message = "Audio download failed.";

    try {
      const error = await response.json();
      message = error.detail || error.message || message;
    } catch {
      try {
        message = await response.text() || message;
      } catch {
        // Keep the default error message.
      }
    }

    throw new Error(message);
  }

  // This endpoint must return the actual audio file,
  // not JSON containing a filename.
  const contentType =
    response.headers.get("content-type") || "";

  if (contentType.includes("application/json")) {
    const data = await response.json();

    throw new Error(
      data.detail ||
      data.message ||
      "The download endpoint returned JSON instead of an audio file. Check main.py."
    );
  }

  const blob = await response.blob();
  const downloadUrl = URL.createObjectURL(blob);

  const link = document.createElement("a");
  link.href = downloadUrl;
  link.download = "meet-mind-audio.mp3";

  document.body.appendChild(link);
  link.click();
  link.remove();

  // Give the browser time to begin the download.
  setTimeout(() => URL.revokeObjectURL(downloadUrl), 5000);
}

// --------------------------------------------------
// Process a YouTube video
// --------------------------------------------------

async function processYoutube() {
  if (busy) return;

  clearError();

  const source = $("youtubeUrl").value.trim();
  const language = $("languageSelect").value;
  const mode = $("workflowSelect").value;

  if (!source) {
    showError("Please paste a YouTube URL first.");
    $("youtubeUrl").focus();
    return;
  }

  // Basic URL validation
  let parsedUrl;

  try {
    parsedUrl = new URL(source);
  } catch {
    showError("Please enter a valid YouTube URL.");
    return;
  }

  const hostname = parsedUrl.hostname
    .toLowerCase()
    .replace(/^www\./, "");

  if (
    hostname !== "youtube.com" &&
    hostname !== "m.youtube.com" &&
    hostname !== "youtu.be" &&
    hostname !== "youtube-nocookie.com"
  ) {
    showError("Please enter a valid YouTube video URL.");
    return;
  }

  try {
    // OPTION 1: Download audio only
    if (mode === "download") {
      setBusy(
        true,
        "Downloading audio...",
        "Extracting audio from your YouTube video. No transcription or AI analysis will run."
      );

      await downloadYoutubeAudio(source);

      toast("Your audio download has started.");
      return;
    }

    // OPTION 3: Download audio AND analyze
    if (mode === "both") {
      setBusy(
        true,
        "Downloading audio...",
        "Preparing the audio download before analyzing your meeting."
      );

      await downloadYoutubeAudio(source);
    }

    // OPTION 2: Analyze and chat
    // OPTION 3 continues here after downloading.
    setBusy(
      true,
      "Analyzing your video...",
      `Selected language: ${language}. Preparing transcription, meeting insights, and chat.`
    );

    const data = await api(
      `${API_BASE}/api/process-with-chat`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          source: source,
          language: language
        })
      }
    );

    showResults(data);

    if (!data.session_id) {
      toast(
        "Analysis completed, but chat may require a session_id from the backend."
      );
    }
  } catch (error) {
    console.error("YouTube processing failed:", error);

    showError(
      `${error.message}\n\n` +
      "Check the FastAPI terminal for the detailed error. " +
      "The backend must expose /api/process-with-chat and /api/download-audio."
    );
  } finally {
    setBusy(false);
  }
}

// --------------------------------------------------
// Upload a local audio or video file
// --------------------------------------------------

async function processUpload() {
  if (busy) return;

  clearError();

  const file = $("fileInput").files[0];

  if (!file) {
    showError("Please choose an audio or video file first.");
    return;
  }

  const language = $("uploadLanguageSelect").value;

  try {
    setBusy(
      true,
      "Uploading your file...",
      `Uploading your recording for ${language} transcription and meeting analysis.`
    );

    const formData = new FormData();

    formData.append("file", file);
    formData.append("language", language);

    const data = await api(
      `${API_BASE}/api/upload-process`,
      {
        method: "POST",
        body: formData
      }
    );

    showResults(data);
  } catch (error) {
    console.error("File upload failed:", error);

    showError(
      `${error.message}\n\n` +
      "File uploads require the POST /api/upload-process endpoint in main.py."
    );
  } finally {
    setBusy(false);
  }
}

// --------------------------------------------------
// Chat message display
// --------------------------------------------------

function appendMessage(message, role) {
  const row = document.createElement("div");

  row.className =
    role === "user" ? "user-msg" : "assistant-msg";

  if (role !== "user") {
    const avatar = document.createElement("span");

    avatar.className = "avatar";
    avatar.textContent = "✳";

    row.appendChild(avatar);
  }

  const paragraph = document.createElement("p");

  // textContent prevents HTML from being interpreted.
  paragraph.textContent = message;

  row.appendChild(paragraph);

  $("chatMessages").appendChild(row);

  $("chatMessages").scrollTop =
    $("chatMessages").scrollHeight;

  return paragraph;
}

// --------------------------------------------------
// Ask a question about the processed meeting
// --------------------------------------------------

async function askMeeting(question) {
  if (!activeSessionId) {
    appendMessage(
      "No chat session was returned by the backend. Please check that /api/process-with-chat returns a session_id.",
      "assistant"
    );

    return;
  }

  const answerNode = appendMessage(
    "Thinking...",
    "assistant"
  );

  try {
    const data = await api(
      `${API_BASE}/api/ask/${encodeURIComponent(activeSessionId)}`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          question: question
        })
      }
    );

    answerNode.textContent =
      typeof data === "string"
        ? data
        : data.answer ||
          data.response ||
          JSON.stringify(data, null, 2);
  } catch (error) {
    console.error("Meeting chat failed:", error);

    answerNode.textContent =
      `Couldn't get an answer: ${error.message}`;
  }

  $("chatMessages").scrollTop =
    $("chatMessages").scrollHeight;
}

// --------------------------------------------------
// Notifications
// --------------------------------------------------

function toast(message) {
  const node = document.createElement("div");

  node.className = "toast";
  node.textContent = message;

  // Basic styling so the notification is visible
  // even if .toast is not defined in style.css.
  Object.assign(node.style, {
    position: "fixed",
    right: "24px",
    bottom: "24px",
    zIndex: "9999",
    maxWidth: "min(420px, calc(100vw - 48px))",
    padding: "14px 18px",
    borderRadius: "12px",
    background: "#202940",
    color: "#ffffff",
    border: "1px solid #414d6b",
    boxShadow: "0 8px 30px rgba(0,0,0,.3)",
    fontSize: "14px"
  });

  document.body.appendChild(node);

  setTimeout(() => {
    node.remove();
  }, 3500);
}

// --------------------------------------------------
// Copy text to clipboard
// --------------------------------------------------

async function copyText(text, label) {
  try {
    await navigator.clipboard.writeText(text || "");
    toast(`${label} copied successfully.`);
  } catch (error) {
    toast("Clipboard access was blocked by the browser.");
  }
}

// --------------------------------------------------
// Event listeners
// --------------------------------------------------

// Switch between YouTube and file upload tabs.
document.querySelectorAll(".tab").forEach((button) => {
  button.addEventListener("click", () => {
    switchTab(button.dataset.tab);
  });
});

// Process YouTube URL.
$("processUrl").addEventListener("click", processYoutube);

$("youtubeUrl").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !busy) {
    processYoutube();
  }
});

// Open the native file picker.
$("chooseFile").addEventListener("click", () => {
  if (!busy) {
    $("fileInput").click();
  }
});

// Show the selected file.
$("fileInput").addEventListener("change", () => {
  const file = $("fileInput").files[0];

  $("selectedFile").classList.toggle(
    "hide",
    !file
  );

  $("fileName").textContent = file
    ? `${file.name} · ${(file.size / 1048576).toFixed(1)} MB`
    : "";

  $("uploadProcess").disabled = !file || busy;
});

// Remove selected file.
$("removeFile").addEventListener("click", () => {
  $("fileInput").value = "";

  $("selectedFile").classList.add("hide");
  $("fileName").textContent = "";

  $("uploadProcess").disabled = true;
});

// Process uploaded file.
$("uploadProcess").addEventListener(
  "click",
  processUpload
);

// Dismiss error message.
$("dismissError").addEventListener(
  "click",
  clearError
);

// Start a new meeting.
$("newMeeting").addEventListener("click", () => {
  activeSessionId = null;

  $("results").classList.add("hide");

  $("youtubeUrl").value = "";
  $("fileInput").value = "";

  $("selectedFile").classList.add("hide");
  $("fileName").textContent = "";

  $("uploadProcess").disabled = true;

  clearError();

  window.scrollTo({
    top: 0,
    behavior: "smooth"
  });
});

// Copy summary.
$("copySummary").addEventListener("click", () => {
  copyText(
    $("summaryContent").textContent,
    "Summary"
  );
});

// Copy transcript.
$("copyTranscript").addEventListener("click", () => {
  copyText(
    $("transcriptContent").textContent,
    "Transcript"
  );
});

// Submit chat question.
$("chatForm").addEventListener(
  "submit",
  async (event) => {
    event.preventDefault();

    const question = $("question").value.trim();

    if (!question) return;

    $("question").value = "";

    appendMessage(question, "user");

    await askMeeting(question);
  }
);

// Sidebar navigation.
document.querySelectorAll(".nav").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelectorAll(".nav").forEach((nav) => {
      nav.classList.toggle("active", nav === button);
    });

    const target = $(button.dataset.scroll);

    if (target) {
      target.scrollIntoView({
        behavior: "smooth",
        block: "start"
      });
    }

    if (
      button.dataset.scroll === "chatPanel" &&
      $("results").classList.contains("hide")
    ) {
      toast("Process a meeting first to start asking questions.");
    }
  });
});

// --------------------------------------------------
// Initialize the dashboard
// --------------------------------------------------

checkBackend();
