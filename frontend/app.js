const RASA_API = "http://localhost:5005/webhooks/rest/webhook";
const RASA_STATUS = "http://localhost:5005/status";
const RASA_TRACKER_BASE = "http://localhost:5005/conversations/";

const chatMessages = document.getElementById("chatMessages");
const messageInput = document.getElementById("messageInput");
const sendButton = document.getElementById("sendButton");
const restartButton = document.getElementById("restartButton");
const connectionStatus = document.getElementById("connectionStatus");
const currentIssueSummary = document.getElementById("currentIssueSummary");

const SENDER_ID = (() => {
    const key = "campus-it-helpdesk-sender-id";

    try {
        let id = sessionStorage.getItem(key);

        if (!id) {
            id = window.crypto?.randomUUID
                ? window.crypto.randomUUID()
                : `campus-it-${Date.now()}`;

            sessionStorage.setItem(key, id);
        }

        return id;
    } catch {
        return `campus-it-${Date.now()}`;
    }
})();

let isSending = false;

function addMessage(message, sender) {
    const element = document.createElement("div");

    element.className = sender === "user"
        ? "message user-message"
        : "message bot-message";

    element.textContent = message;
    chatMessages.appendChild(element);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function addSolutionCard(data) {
    const card = document.createElement("article");
    card.className = "message bot-message solution-card";

    const label = document.createElement("p");
    label.className = "solution-card-label";
    label.textContent = "Local demonstration guide";

    const title = document.createElement("h4");
    title.textContent = data.title || "Campus IT guide";

    const source = document.createElement("p");
    source.textContent = `Source: ${data.source || "Local demonstration knowledge base"}`;

    const progress = document.createElement("p");
    progress.textContent = `Step ${data.step_number || 1} of ${data.step_count || 1}`;

    const steps = document.createElement("ol");
    const step = document.createElement("li");
    step.textContent = data.step || "";
    steps.appendChild(step);

    card.append(label, title, source, progress, steps);
    chatMessages.appendChild(card);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function disableQuickReplies() {
    document.querySelectorAll(".quick-reply-button").forEach(button => {
        button.disabled = true;
    });
}

function addQuickReplies(buttons) {
    if (!Array.isArray(buttons) || buttons.length === 0) return;

    const container = document.createElement("div");
    container.className = "quick-replies";

    buttons.forEach(button => {
        const reply = document.createElement("button");

        reply.type = "button";
        reply.className = "quick-reply-button";
        reply.textContent = button.title || "Select";
        reply.disabled = false;

        reply.addEventListener("click", () => {
            sendMessage(
                button.payload || button.title,
                button.title || button.payload
            );
        });

        container.appendChild(reply);
    });

    chatMessages.appendChild(container);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

async function sendMessage(rawMessage, visibleMessage = rawMessage) {
    const request = String(rawMessage || "").trim();

    if (!request || isSending) return;

    disableQuickReplies();

    // Show readable text, not the Rasa JSON payload.
    addMessage(String(visibleMessage || request), "user");

    messageInput.value = "";
    isSending = true;
    sendButton.disabled = true;
    connectionStatus.textContent = "Assistant is responding...";

    try {
        const response = await fetch(RASA_API, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                sender: SENDER_ID,
                message: request
            })
        });

        if (!response.ok) {
            throw new Error(`Rasa HTTP error: ${response.status}`);
        }

        const responses = await response.json();

        if (!Array.isArray(responses) || responses.length === 0) {
            addMessage(
                "I could not generate a response. Please describe your issue again.",
                "bot"
            );
        } else {
            responses.forEach(item => {
                if (item.custom?.type === "solution_card") {
                    addSolutionCard(item.custom);
                } else if (item.text) {
                    addMessage(item.text, "bot");
                }

                if (item.buttons) {
                    addQuickReplies(item.buttons);
                }
            });
        }
        await refreshCurrentIssueSummary();


        connectionStatus.textContent =
            "Connected to the Campus IT Helpdesk Assistant.";

    } catch (error) {
        console.error("Rasa connection error:", error);

        addMessage(
            "I cannot connect to the helpdesk server. Please check the Rasa server.",
            "bot"
        );

        connectionStatus.textContent = "Connection unavailable.";

    } finally {
        isSending = false;
        sendButton.disabled = false;
        messageInput.focus();
    }
}


async function refreshCurrentIssueSummary() {
    if (!currentIssueSummary) return;

    try {
        const response = await fetch(
            `${RASA_TRACKER_BASE}${encodeURIComponent(SENDER_ID)}/tracker`
        );
        if (!response.ok) return;

        const tracker = await response.json();
        const slots = tracker.slots || {};
        const labels = {
            wifi: "Wi-Fi and network",
            lms: "Learning platform",
            av: "Audio and video"
        };
        const lines = [];

        if (slots.service) lines.push(`Service: ${labels[slots.service] || slots.service}`);
        if (slots.device) lines.push(`Device: ${slots.device}`);
        if (slots.error_type) lines.push(`Symptom: ${slots.error_type}`);
        if (slots.kb_title) lines.push(`Local demonstration guide: ${slots.kb_title}`);

        const steps = Array.isArray(slots.kb_steps) ? slots.kb_steps : [];
        if (slots.kb_found && steps.length) {
            const completed = Array.isArray(slots.attempted_steps) ? slots.attempted_steps.length : 0;
            lines.push(`Troubleshooting progress: ${completed} of ${steps.length} steps completed`);
        }

        if (slots.ticket_consent_pending) {
            lines.push("Escalation status: awaiting your consent. Review the support summary in the chat.");
        }
        if (slots.ticket_reference) {
            lines.push(`Escalation status: simulated record created locally (${slots.ticket_reference}); no real staff were notified.`);
        }

        currentIssueSummary.textContent = lines.length
            ? lines.join("\n")
            : "No active troubleshooting request. Select a support category to begin.";
    } catch (error) {
        // The chat remains usable if the tracker summary endpoint is temporarily unavailable.
        console.warn("Could not refresh issue summary:", error);
    }
}

sendButton.addEventListener("click", () => {
    sendMessage(messageInput.value);
});

messageInput.addEventListener("keydown", event => {
    if (event.key === "Enter") {
        sendMessage(messageInput.value);
    }
});

document.querySelectorAll(".category-card").forEach(card => {
    card.addEventListener("click", () => {
        sendMessage(card.dataset.message);
    });
});

restartButton.addEventListener("click", () => {
    sendMessage("/restart", "Restart conversation");
});

async function checkConnection() {
    try {
        const response = await fetch(RASA_STATUS);

        if (!response.ok) throw new Error("Rasa unavailable");

        connectionStatus.textContent =
            "Connected to the Campus IT Helpdesk Assistant.";

    } catch {
        connectionStatus.textContent =
            "Waiting for the Rasa server to start.";
    }
}

checkConnection();
refreshCurrentIssueSummary();
