const RASA_API = "http://localhost:5005/webhooks/rest/webhook";
const RASA_STATUS = "http://localhost:5005/status";

const chatMessages = document.getElementById("chatMessages");
const messageInput = document.getElementById("messageInput");
const sendButton = document.getElementById("sendButton");
const restartButton = document.getElementById("restartButton");
const connectionStatus = document.getElementById("connectionStatus");

const SENDER_ID = "campus-it-web-user";

let isSending = false;

function addMessage(message, sender) {
    const messageElement = document.createElement("div");

    messageElement.classList.add("message");
    messageElement.classList.add(
        sender === "user" ? "user-message" : "bot-message"
    );

    messageElement.textContent = message;
    chatMessages.appendChild(messageElement);

    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function addQuickReplies(buttons) {
    if (!buttons || buttons.length === 0) {
        return;
    }

    const replyContainer = document.createElement("div");
    replyContainer.className = "quick-replies";

    buttons.forEach((button) => {
        const replyButton = document.createElement("button");

        replyButton.className = "quick-reply-button";
        replyButton.textContent = button.title;

        replyButton.addEventListener("click", () => {
            sendMessage(button.payload);
        });

        replyContainer.appendChild(replyButton);
    });

    chatMessages.appendChild(replyContainer);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

async function sendMessage(message) {
    const userMessage = message.trim();

    if (!userMessage || isSending) {
        return;
    }

    addMessage(userMessage, "user");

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
                message: userMessage
            })
        });

        if (!response.ok) {
            throw new Error(`HTTP error: ${response.status}`);
        }

        const botResponses = await response.json();

        if (!Array.isArray(botResponses) || botResponses.length === 0) {
            addMessage(
                "I received your message, but I don't have a response to display. Could you please explain your issue another way?",
                "bot"
            );
        } else {
            botResponses.forEach((botResponse) => {
                if (botResponse.text) {
                    addMessage(botResponse.text, "bot");
                }

                if (botResponse.buttons) {
                    addQuickReplies(botResponse.buttons);
                }
            });
        }

        connectionStatus.textContent =
            "Connected to the helpdesk assistant.";

    } catch (error) {
        console.error("Rasa connection error:", error);

        addMessage(
            "I'm unable to connect to the helpdesk server right now. Please check whether the Rasa server is running and try again.",
            "bot"
        );

        connectionStatus.textContent =
            "Connection unavailable. Check the Rasa server.";
    } finally {
        isSending = false;
        sendButton.disabled = false;
        messageInput.focus();
    }
}

sendButton.addEventListener("click", () => {
    sendMessage(messageInput.value);
});

messageInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
        sendMessage(messageInput.value);
    }
});

document.querySelectorAll(".category-card").forEach((card) => {
    card.addEventListener("click", () => {
        sendMessage(card.dataset.message);
    });
});

restartButton.addEventListener("click", () => {
    sendMessage("/restart");
});

async function checkConnection() {
    try {
        const response = await fetch(RASA_STATUS);

        if (!response.ok) {
            throw new Error("Rasa server unavailable");
        }

        connectionStatus.textContent =
            "Connected to the helpdesk assistant.";

    } catch (error) {
        connectionStatus.textContent =
            "Waiting for the Rasa server to start.";
    }
}

checkConnection();