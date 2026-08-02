/**
 * ExamMate AI — Quiz System
 *
 * Handles:
 *   - Standard mode: timed (60s/q), instant feedback, navigation
 *   - Practice mode: no timer, instant feedback on each answer
 *   - Exam mode: strict timer (45s/q), auto-submit on expiry
 *   - Adaptive mode: questions reordered by difficulty (correct→harder, wrong→easier)
 *   - Loading MCQs from hidden data, rendering questions & options
 *   - Timer countdown, progress indicators, submission via JSON POST
 *   - Redirect to results page
 *
 * All modes reuse the same submit endpoint and analytics.
 */
(function () {
    "use strict";

    // ── DOM refs ────────────────────────────────────────────────────
    const mcqsTextarea = document.getElementById("mcqsData");
    const contentIdEl = document.getElementById("contentId");
    const timeLimitEl = document.getElementById("timeLimit");
    const modeEl = document.getElementById("quizMode");
    const csrfTokenEl = document.getElementById("csrfToken");

    const questionNumEl = document.getElementById("questionNum");
    const questionTextEl = document.getElementById("questionText");
    const optionsContainer = document.getElementById("optionsContainer");
    const feedbackArea = document.getElementById("feedbackArea");
    const prevBtn = document.getElementById("prevBtn");
    const nextBtn = document.getElementById("nextBtn");
    const submitBtn = document.getElementById("submitBtn");
    const progressFill = document.getElementById("progressFill");
    const progressText = document.getElementById("progressText");
    const timerDisplay = document.getElementById("timerDisplay");

    // ── State ──────────────────────────────────────────────────────
    let mcqs = [];
    let currentIndex = 0;
    let answers = {};        // { "0": "A", "1": "C", ... }
    let timerInterval = null;
    let timeRemaining = 0;
    let quizMode = "standard";

    // Adaptive mode: difficulty queue
    let adaptiveQueue = []; // ordered indices

    // ── Init ───────────────────────────────────────────────────────
    function init() {
        if (!mcqsTextarea || !contentIdEl) return;

        try {
            mcqs = JSON.parse(mcqsTextarea.value);
        } catch (e) {
            console.error("Failed to parse MCQs:", e);
            return;
        }

        if (!Array.isArray(mcqs) || mcqs.length === 0) {
            questionTextEl.textContent = "No questions available.";
            return;
        }

        quizMode = (modeEl && modeEl.value) || "standard";

        // Set up mode-specific UI
        if (quizMode === "practice") {
            // Hide timer in practice mode
            if (timerDisplay) {
                timerDisplay.parentElement.style.display = "none";
            }
        }

        // Adaptive mode: build difficulty queue
        if (quizMode === "adaptive") {
            buildAdaptiveQueue();
        }

        // Restore saved state from sessionStorage
        const savedKey = "quiz_" + contentIdEl.value + "_" + quizMode;
        try {
            const saved = JSON.parse(sessionStorage.getItem(savedKey));
            if (saved && saved.answers) {
                answers = saved.answers;
                currentIndex = saved.currentIndex || 0;
                if (quizMode === "adaptive" && saved.adaptiveQueue) {
                    adaptiveQueue = saved.adaptiveQueue;
                }
            }
        } catch (e) { /* ignore */ }

        // Timer: practice mode has no timer
        if (quizMode !== "practice") {
            timeRemaining = parseInt(timeLimitEl?.value, 10) || (mcqs.length * 60);
            startTimer();
        }

        renderQuestion();
        updateProgress();
        updateNavButtons();

        // Auto-save to sessionStorage on answer change
        window.addEventListener("beforeunload", saveState);
    }

    // ── Adaptive Mode Queue ─────────────────────────────────────────
    function buildAdaptiveQueue() {
        // Separate by difficulty
        var easy = [];
        var medium = [];
        var hard = [];

        mcqs.forEach(function (mcq, i) {
            var diff = (mcq.difficulty || "medium").toLowerCase();
            if (diff === "easy") easy.push(i);
            else if (diff === "hard") hard.push(i);
            else medium.push(i);
        });

        // Interleave: easy → medium → hard → medium → hard → ...
        // Start with 1 easy, 1 medium, then adapt based on answers
        adaptiveQueue = [];
        // Take up to 2 easy first to build confidence
        adaptiveQueue = adaptiveQueue.concat(easy.slice(0, 2));
        // Then mix medium and hard
        var medIdx = 0, hardIdx = 0;
        while (medIdx < medium.length || hardIdx < hard.length) {
            if (medIdx < medium.length) {
                adaptiveQueue.push(medium[medIdx++]);
            }
            if (hardIdx < hard.length) {
                adaptiveQueue.push(hard[hardIdx++]);
            }
        }
        // Add remaining easy at end
        adaptiveQueue = adaptiveQueue.concat(easy.slice(2));

        // Fallback if empty
        if (adaptiveQueue.length === 0) {
            for (var i = 0; i < mcqs.length; i++) adaptiveQueue.push(i);
        }
    }

    function getAdaptiveIndex() {
        if (adaptiveQueue.length === 0) return currentIndex;
        return adaptiveQueue[currentIndex] !== undefined ? adaptiveQueue[currentIndex] : currentIndex;
    }

    // ── Rendering ──────────────────────────────────────────────────
    function renderQuestion() {
        var mcqIndex = (quizMode === "adaptive") ? getAdaptiveIndex() : currentIndex;
        var mcq = mcqs[mcqIndex];
        if (!mcq) return;

        questionNumEl.textContent = "Question " + (currentIndex + 1) + " of " + mcqs.length;

        // Show difficulty badge in adaptive mode
        if (quizMode === "adaptive" && mcq.difficulty) {
            questionNumEl.textContent += " · " + mcq.difficulty.charAt(0).toUpperCase() + mcq.difficulty.slice(1);
        }

        questionTextEl.textContent = mcq.question;

        // Render options
        var letters = ["A", "B", "C", "D"];
        var key = String(currentIndex);
        var selected = answers[key] || "";

        optionsContainer.innerHTML = "";
        feedbackArea.classList.add("d-none");
        feedbackArea.className = "quiz-feedback d-none";

        (mcq.options || []).forEach(function (opt, i) {
            var div = document.createElement("div");
            div.className = "quiz-option" + (selected === letters[i] ? " selected" : "");
            div.dataset.value = letters[i];
            div.innerHTML = `
                <span class="option-letter">${letters[i]}</span>
                <span class="option-text">${opt.replace(/^[A-D]\.\s*/, "")}</span>
            `;

            div.addEventListener("click", function () {
                selectOption(letters[i]);
            });

            optionsContainer.appendChild(div);
        });

        // In practice mode, show feedback immediately if already answered
        if (quizMode === "practice" && selected) {
            showFeedback(mcq, selected);
        }

        // Update dots
        document.querySelectorAll(".quiz-dot").forEach(function (dot) {
            var idx = parseInt(dot.dataset.index, 10);
            dot.className = "quiz-dot";
            if (idx === currentIndex) dot.classList.add("current");
            if (answers[String(idx)]) dot.classList.add("answered");
        });

        updateProgress();
        updateNavButtons();
    }

    // ── Option selection ───────────────────────────────────────────
    function selectOption(value) {
        var key = String(currentIndex);
        answers[key] = value;
        saveState();

        // Update visual
        document.querySelectorAll(".quiz-option").forEach(function (opt) {
            opt.classList.toggle("selected", opt.dataset.value === value);
        });

        // Mark dot as answered
        var dot = document.getElementById("dot-" + currentIndex);
        if (dot) {
            dot.className = "quiz-dot answered current";
        }

        // In practice mode: show feedback immediately and auto-advance
        if (quizMode === "practice") {
            var mcqIndex = (quizMode === "adaptive") ? getAdaptiveIndex() : currentIndex;
            showFeedback(mcqs[mcqIndex], value);

            // Auto-advance to next question after 1.5s
            setTimeout(function () {
                if (currentIndex < mcqs.length - 1) {
                    currentIndex++;
                    renderQuestion();
                } else {
                    // Last question: show submit
                    updateNavButtons();
                }
            }, 1500);
            return;
        }

        // Adaptive mode: adjust queue based on correctness
        if (quizMode === "adaptive") {
            var mcqIndex = getAdaptiveIndex();
            var mcq = mcqs[mcqIndex];
            var correct = (mcq.answer || "").toUpperCase().trim();
            var isCorrect = value.toUpperCase() === correct;

            // If correct, move to harder question; if wrong, move to easier
            reorderAdaptive(currentIndex, isCorrect);
        }

        updateProgress();
        updateNavButtons();
    }

    // ── Adaptive Reordering ─────────────────────────────────────────
    function reorderAdaptive(answerIdx, isCorrect) {
        if (adaptiveQueue.length < 2) return;

        var currentRealIdx = adaptiveQueue[answerIdx];
        var currentDifficulty = (mcqs[currentRealIdx].difficulty || "medium").toLowerCase();

        if (isCorrect) {
            // Move a harder question closer
            for (var i = answerIdx + 1; i < adaptiveQueue.length; i++) {
                var nextDiff = (mcqs[adaptiveQueue[i]].difficulty || "medium").toLowerCase();
                if (nextDiff === "hard" && currentDifficulty !== "hard") {
                    // Swap positions for next question
                    var tmp = adaptiveQueue[answerIdx + 1];
                    adaptiveQueue[answerIdx + 1] = adaptiveQueue[i];
                    adaptiveQueue[i] = tmp;
                    break;
                }
                if (nextDiff === "medium" && currentDifficulty === "easy") {
                    var tmp = adaptiveQueue[answerIdx + 1];
                    adaptiveQueue[answerIdx + 1] = adaptiveQueue[i];
                    adaptiveQueue[i] = tmp;
                    break;
                }
            }
        } else {
            // Move an easier question closer
            for (var i = answerIdx + 1; i < adaptiveQueue.length; i++) {
                var prevDiff = (mcqs[adaptiveQueue[i]].difficulty || "medium").toLowerCase();
                if (prevDiff === "easy" && currentDifficulty !== "easy") {
                    var tmp = adaptiveQueue[answerIdx + 1];
                    adaptiveQueue[answerIdx + 1] = adaptiveQueue[i];
                    adaptiveQueue[i] = tmp;
                    break;
                }
                if (prevDiff === "medium" && currentDifficulty === "hard") {
                    var tmp = adaptiveQueue[answerIdx + 1];
                    adaptiveQueue[answerIdx + 1] = adaptiveQueue[i];
                    adaptiveQueue[i] = tmp;
                    break;
                }
            }
        }
    }

    // ── Instant feedback ──────────────────────────────────────────
    function showFeedback(mcq, value) {
        if (!mcq) return;

        var correct = (mcq.answer || "").toUpperCase().trim();
        var isCorrect = value.toUpperCase() === correct;

        feedbackArea.classList.remove("d-none", "correct", "wrong");
        feedbackArea.classList.add(isCorrect ? "correct" : "wrong");

        if (isCorrect) {
            feedbackArea.innerHTML = '<i class="bi bi-check-circle-fill me-1"></i> Correct! ' +
                (mcq.explanation ? '<br><small>' + mcq.explanation + '</small>' : '');
        } else {
            feedbackArea.innerHTML = '<i class="bi bi-x-circle-fill me-1"></i> Incorrect. The correct answer is <strong>' + correct + '</strong>. ' +
                (mcq.explanation ? '<br><small>' + mcq.explanation + '</small>' : '');
        }
    }

    // ── Navigation ─────────────────────────────────────────────────
    function goToPrev() {
        if (currentIndex > 0) {
            currentIndex--;
            renderQuestion();
        }
    }

    function goToNext() {
        if (currentIndex < mcqs.length - 1) {
            currentIndex++;
            renderQuestion();
        }
    }

    function updateNavButtons() {
        prevBtn.disabled = currentIndex === 0;
        nextBtn.classList.toggle("d-none", currentIndex === mcqs.length - 1);
        submitBtn.classList.toggle("d-none", currentIndex !== mcqs.length - 1);
    }

    // ── Progress ────────────────────────────────────────────────────
    function updateProgress() {
        var answered = Object.keys(answers).length;
        var pct = (answered / mcqs.length) * 100;
        progressFill.style.width = Math.min(pct, 100) + "%";
        progressText.textContent = answered + " / " + mcqs.length;
    }

    // ── Timer ──────────────────────────────────────────────────────
    function startTimer() {
        if (!timerDisplay) return;
        updateTimerDisplay();

        timerInterval = setInterval(function () {
            timeRemaining--;
            updateTimerDisplay();

            if (timeRemaining <= 60) {
                timerDisplay.classList.add("warning");
            }

            if (timeRemaining <= 0) {
                clearInterval(timerInterval);
                autoSubmit();
            }
        }, 1000);
    }

    function updateTimerDisplay() {
        var mins = Math.floor(timeRemaining / 60);
        var secs = timeRemaining % 60;
        timerDisplay.textContent =
            String(mins).padStart(2, "0") + ":" + String(secs).padStart(2, "0");
    }

    // ── Auto-submit on timer expiry ────────────────────────────────
    function autoSubmit() {
        if (quizMode === "practice") return; // never auto-submit in practice
        alert("Time's up! Submitting your quiz.");
        submitQuiz();
    }

    // ── Submission ─────────────────────────────────────────────────
    function submitQuiz() {
        // Disable everything
        if (prevBtn) prevBtn.disabled = true;
        if (nextBtn) nextBtn.disabled = true;
        if (submitBtn) submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Submitting...';
        clearInterval(timerInterval);

        var timeTaken = 0;
        if (quizMode !== "practice") {
            timeTaken = (parseInt(timeLimitEl?.value, 10) || 0) - timeRemaining;
        }

        var payload = {
            content_id: parseInt(contentIdEl.value, 10),
            answers: answers,
            time_taken: timeTaken,
        };

        fetch("/quiz/submit", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfTokenEl.value,
            },
            body: JSON.stringify(payload),
        })
            .then(function (resp) {
                if (!resp.ok) {
                    return resp.json().then(function (err) {
                        throw new Error(err.error || "Submission failed");
                    });
                }
                return resp.json();
            })
            .then(function (data) {
                // Clear saved state
                var savedKey = "quiz_" + contentIdEl.value + "_" + quizMode;
                sessionStorage.removeItem(savedKey);

                // Redirect to results page
                if (data.redirect_url) {
                    window.location.href = data.redirect_url;
                }
            })
            .catch(function (err) {
                alert("Failed to submit quiz: " + err.message);
                if (prevBtn) prevBtn.disabled = false;
                if (nextBtn) nextBtn.disabled = false;
                if (submitBtn) submitBtn.disabled = false;
                submitBtn.innerHTML = '<i class="bi bi-check-lg me-1"></i>Submit Quiz';
            });
    }

    // ── State persistence ──────────────────────────────────────────
    function saveState() {
        var savedKey = "quiz_" + contentIdEl.value + "_" + quizMode;
        try {
            var state = { answers: answers, currentIndex: currentIndex };
            if (quizMode === "adaptive") {
                state.adaptiveQueue = adaptiveQueue;
            }
            sessionStorage.setItem(savedKey, JSON.stringify(state));
        } catch (e) { /* ignore */ }
    }

    // ── Event listeners ────────────────────────────────────────────
    if (prevBtn) prevBtn.addEventListener("click", goToPrev);
    if (nextBtn) nextBtn.addEventListener("click", goToNext);
    if (submitBtn) submitBtn.addEventListener("click", submitQuiz);

    // Keyboard shortcuts
    document.addEventListener("keydown", function (e) {
        if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA") return;

        if (e.key === "ArrowLeft" && !prevBtn?.disabled) goToPrev();
        if (e.key === "ArrowRight" && !nextBtn?.disabled) goToNext();

        // Number keys 1-4 for options
        var num = parseInt(e.key, 10);
        if (num >= 1 && num <= 4) {
            var options = optionsContainer.querySelectorAll(".quiz-option");
            if (options[num - 1]) options[num - 1].click();
        }
    });

    // ── Boot ───────────────────────────────────────────────────────
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();