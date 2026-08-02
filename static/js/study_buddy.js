/**
 * ExamMate AI — AI Study Buddy Chat
 *
 * Handles upload selection, question asking, answer grading,
 * chat persistence, and clear conversation.
 */
(function () {
    "use strict";

    const uploadSelect = document.getElementById("uploadSelect");
    const questionInput = document.getElementById("questionInput");
    const askButton = document.getElementById("askButton");
    const chatMessages = document.getElementById("chatMessages");
    const chatStatus = document.getElementById("chatStatus");
    const chunkCount = document.getElementById("chunkCount");
    const chatHint = document.getElementById("chatHint");
    const contextContent = document.getElementById("contextContent");
    const clearChatBtn = document.getElementById("clearChatBtn");

    const gradeButton = document.getElementById("gradeButton");
    const gradeResult = document.getElementById("gradeResult");

    // CSRF token for Flask-WTF protection
    const csrfToken = (document.getElementById("csrfToken") || {}).value || "";

    let currentChunks = [];
    let currentUploadName = "";
    let currentUploadId = null;
    let isAsking = false;

    // ── Helper: fetch with CSRF headers ───────────────────────────
    function apiPost(url, body) {
        return fetch(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken,
            },
            body: JSON.stringify(body),
        });
    }

    function apiGet(url) {
        return fetch(url, {
            method: "GET",
            headers: { "X-CSRFToken": csrfToken },
        });
    }

    // ── Load persisted chat history on page load ──────────────────
    function loadChatHistory() {
        apiGet("/study-buddy/history")
            .then(function (r) { return r.json(); })
            .then(function (messages) {
                if (!messages || messages.length === 0) return;

                // Clear the welcome message
                chatMessages.innerHTML = "";

                // Keep track of which upload was used
                var lastUploadId = null;
                var lastUploadName = "";

                messages.forEach(function (msg) {
                    addMessage(msg.role, msg.content);
                    if (msg.upload_id) lastUploadId = msg.upload_id;
                    if (msg.upload_name) lastUploadName = msg.upload_name;
                });

                // Auto-select the upload from history
                if (lastUploadId && uploadSelect) {
                    for (var i = 0; i < uploadSelect.options.length; i++) {
                        if (uploadSelect.options[i].value == lastUploadId) {
                            uploadSelect.value = lastUploadId;
                            // Trigger change to reload chunks
                            var event = new Event("change");
                            uploadSelect.dispatchEvent(event);
                            break;
                        }
                    }
                }

                setStatus("ready", "Loaded " + messages.length + " messages");
            })
            .catch(function () {
                // No history or error — show welcome message
            });
    }

    // ── Upload Selection ──────────────────────────────────────────

    uploadSelect.addEventListener("change", function () {
        const uploadId = this.value;
        if (!uploadId) {
            resetChat();
            return;
        }

        setStatus("loading", "Loading notes...");
        disableInput(true);

        apiPost("/study-buddy/select", { upload_id: parseInt(uploadId) })
            .then(function (r) { return r.json(); })
            .then(function (data) {
                if (data.error) {
                    setStatus("error", data.error);
                    return;
                }
                currentChunks = data.chunks || [];
                currentUploadName = data.upload_name;
                currentUploadId = parseInt(uploadId);
                chunkCount.textContent = data.chunk_count + " chunks";
                setStatus("ready", "Ready — " + data.upload_name);
                enableInput(true);
                chatHint.textContent = 'Ask a question about "' + data.upload_name + '"';
                // Only add system message if no history was loaded
                if (chatMessages.children.length <= 1) {
                    addMessage("buddy", 'Notes loaded: <strong>' + data.upload_name + '</strong> (' + data.chunk_count + ' chunks). Ask me anything!');
                }
            })
            .catch(function (err) {
                setStatus("error", "Failed to load notes.");
                console.error(err);
            });
    });

    // ── Asking Questions ──────────────────────────────────────────

    function askQuestion() {
        const question = questionInput.value.trim();
        if (!question || isAsking || currentChunks.length === 0) return;

        isAsking = true;
        disableInput(true);
        setStatus("thinking", "Thinking...");

        // Add user message
        addMessage("user", question);
        questionInput.value = "";

        // Add loading indicator
        const loadingId = addLoadingMessage();

        apiPost("/study-buddy/ask", {
            question: question,
            chunks: currentChunks,
            language: "English",
            upload_id: currentUploadId,
            upload_name: currentUploadName,
        })
            .then(function (r) { return r.json(); })
            .then(function (data) {
                removeMessage(loadingId);
                if (data.error) {
                    addMessage("buddy", "Sorry, I encountered an error: " + data.error);
                    setStatus("error", "Error");
                    return;
                }
                addMessage("buddy", data.answer);
                setStatus("ready", "Answered");
                showSources(data.sources);
            })
            .catch(function (err) {
                removeMessage(loadingId);
                addMessage("buddy", "Sorry, something went wrong. Please try again.");
                setStatus("error", "Connection error");
                console.error(err);
            })
            .finally(function () {
                isAsking = false;
                enableInput(true);
                questionInput.focus();
            });
    }

    askButton.addEventListener("click", askQuestion);
    questionInput.addEventListener("keydown", function (e) {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            askQuestion();
        }
    });

    // ── Clear Chat ────────────────────────────────────────────────

    if (clearChatBtn) {
        clearChatBtn.addEventListener("click", function () {
            if (!confirm("Are you sure you want to delete this conversation?\nThis action cannot be undone.")) {
                return;
            }

            apiPost("/study-buddy/clear", {})
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    if (data.error) {
                        alert("Failed to clear: " + data.error);
                        return;
                    }
                    // Clear chat UI
                    chatMessages.innerHTML =
                        '<div class="message buddy-message">' +
                        '<div class="message-avatar"><i class="bi bi-robot"></i></div>' +
                        '<div class="message-bubble"><p class="mb-0">Hello! I\'m your AI Study Buddy. Select your notes from the dropdown above, then ask me anything about them.</p></div>' +
                        '</div>';
                    setStatus("idle", "Conversation cleared");
                    chatHint.textContent = "Select notes and type a question to start";
                })
                .catch(function (err) {
                    alert("Failed to clear conversation: " + err.message);
                });
        });
    }

    // ── Grade Answer ──────────────────────────────────────────────

    gradeButton.addEventListener("click", function () {
        const question = document.getElementById("gradeQuestion").value.trim();
        const studentAnswer = document.getElementById("gradeStudentAnswer").value.trim();
        const referenceAnswer = document.getElementById("gradeReferenceAnswer").value.trim();

        if (!studentAnswer || !referenceAnswer) {
            gradeResult.style.display = "block";
            gradeResult.className = "grade-result mt-2 grade-error";
            gradeResult.innerHTML = "Please enter both your answer and the reference answer.";
            return;
        }

        gradeButton.disabled = true;
        gradeButton.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Grading...';
        gradeResult.style.display = "none";

        apiPost("/quiz/grade-answer", {
            question: question,
            student_answer: studentAnswer,
            reference_answer: referenceAnswer,
        })
            .then(function (r) { return r.json(); })
            .then(function (data) {
                if (data.error) {
                    gradeResult.style.display = "block";
                    gradeResult.className = "grade-result mt-2 grade-error";
                    gradeResult.innerHTML = data.error;
                    return;
                }
                gradeResult.style.display = "block";
                gradeResult.className = "grade-result mt-2";

                var scoreClass = "grade-score-low";
                if (data.score >= 80) scoreClass = "grade-score-high";
                else if (data.score >= 50) scoreClass = "grade-score-medium";

                var strengthsHtml = "";
                if (data.strengths && data.strengths.length) {
                    strengthsHtml = '<div class="grade-section"><strong>Strengths:</strong><ul>' +
                        data.strengths.map(function (s) { return "<li>" + s + "</li>"; }).join("") +
                        "</ul></div>";
                }
                var weaknessesHtml = "";
                if (data.weaknesses && data.weaknesses.length) {
                    weaknessesHtml = '<div class="grade-section"><strong>Weaknesses:</strong><ul>' +
                        data.weaknesses.map(function (w) { return "<li>" + w + "</li>"; }).join("") +
                        "</ul></div>";
                }

                gradeResult.innerHTML =
                    '<div class="grade-score ' + scoreClass + '">Score: ' + data.score + '/100</div>' +
                    '<div class="grade-feedback">' + data.feedback + "</div>" +
                    strengthsHtml +
                    weaknessesHtml;
            })
            .catch(function (err) {
                gradeResult.style.display = "block";
                gradeResult.className = "grade-result mt-2 grade-error";
                gradeResult.innerHTML = "Grading failed. Please try again.";
                console.error(err);
            })
            .finally(function () {
                gradeButton.disabled = false;
                gradeButton.innerHTML = '<i class="bi bi-check-lg me-1"></i>Grade Answer';
            });
    });

    // ── Helpers ───────────────────────────────────────────────────

    function addMessage(type, text) {
        var div = document.createElement("div");
        div.className = "message " + (type === "user" ? "user-message" : "buddy-message");

        var avatar = document.createElement("div");
        avatar.className = "message-avatar";
        avatar.innerHTML = type === "user"
            ? '<i class="bi bi-person-fill"></i>'
            : '<i class="bi bi-robot"></i>';

        var bubble = document.createElement("div");
        bubble.className = "message-bubble";
        bubble.innerHTML = "<p class='mb-0'>" + text + "</p>";

        div.appendChild(avatar);
        div.appendChild(bubble);
        chatMessages.appendChild(div);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        return div;
    }

    function addLoadingMessage() {
        var div = document.createElement("div");
        div.className = "message buddy-message";
        div.id = "loading-msg";
        var avatar = document.createElement("div");
        avatar.className = "message-avatar";
        avatar.innerHTML = '<i class="bi bi-robot"></i>';
        var bubble = document.createElement("div");
        bubble.className = "message-bubble";
        bubble.innerHTML = '<div class="typing-indicator"><span></span><span></span><span></span></div>';
        div.appendChild(avatar);
        div.appendChild(bubble);
        chatMessages.appendChild(div);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        return div;
    }

    function removeMessage(el) {
        if (el && el.parentNode) el.parentNode.removeChild(el);
    }

    function setStatus(type, text) {
        var dot = chatStatus.querySelector(".status-dot");
        var txt = chatStatus.querySelector(".status-text");
        dot.className = "status-dot status-" + type;
        txt.textContent = text;
    }

    function disableInput(state) {
        questionInput.disabled = state;
        askButton.disabled = state;
    }

    function enableInput(state) {
        questionInput.disabled = !state;
        askButton.disabled = !state;
    }

    function resetChat() {
        currentChunks = [];
        currentUploadName = "";
        currentUploadId = null;
        chunkCount.textContent = "No notes loaded";
        setStatus("idle", "Select notes to begin");
        chatHint.textContent = "Select notes and type a question to start";
        disableInput(true);
        contextContent.innerHTML =
            '<div class="text-center text-muted py-4">' +
            '<i class="bi bi-arrow-left-circle" style="font-size: 2rem;"></i>' +
            '<p class="mt-2 mb-0">Ask a question to see which parts of your notes were used.</p></div>';
    }

    function showSources(sources) {
        if (!sources || sources.length === 0) {
            contextContent.innerHTML =
                '<div class="text-center text-muted py-3">' +
                '<p class="mb-0">No specific source chunks matched.</p></div>';
            return;
        }
        var html = "";
        sources.forEach(function (s, i) {
            var relevance = s.score > 0 ? Math.round(s.score * 100) + "% match" : "fallback";
            html +=
                '<div class="context-chunk">' +
                '<div class="chunk-header">' +
                '<span class="chunk-index">Chunk ' + (s.index + 1) + '</span>' +
                '<span class="chunk-score">' + relevance + '</span>' +
                '</div>' +
                '<div class="chunk-text">' + s.text.substring(0, 200) + '…</div>' +
                '</div>';
        });
        contextContent.innerHTML = html;
    }

    // ── Load history on page load ────────────────────────────────
    loadChatHistory();
})();