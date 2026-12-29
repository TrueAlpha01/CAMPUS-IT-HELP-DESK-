const RASA_API = "http://localhost:5005/webhooks/rest/webhook";
const RASA_STATUS = "http://localhost:5005/status";

const chatMessages = document.getElementById("chatMessages");
const messageInput = document.getElementById("messageInput");
const sendButton = document.getElementById("sendButton");
const restartButton = document.getElementById("restartButton");
const connectionStatus = document.getElementById("connectionStatus");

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
                if (item.text) {
                    addMessage(item.text, "bot");
                }

                if (item.buttons) {
                    addQuickReplies(item.buttons);
                }
            });
        }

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
