/**
 * ExamMate AI — ML Dashboard
 *
 * Workflow:
 *   1. User sees uploaded notes cards
 *   2. Clicks "Analyse Topics" → loads topic sentences from /ml/upload/<id>
 *   3. Clicks a sentence → POST /ml/predict (validated against upload content)
 *   4. Result shown in result panel
 *   5. "Analyse All" runs batch prediction on all sentences
 */
(function () {
    "use strict";

    const csrfToken = document.getElementById("csrfToken")?.value || "";
    const uploadList = document.getElementById("uploadList");
    const topicsPanel = document.getElementById("topicsPanel");
    const topicSentencesList = document.getElementById("topicSentencesList");
    const topicsTitle = document.getElementById("topicsTitle");
    const topicsSubtitle = document.getElementById("topicsSubtitle");
    const resultPanel = document.getElementById("resultPanel");
    const resultContent = document.getElementById("resultContent");
    const batchBtn = document.getElementById("batchAnalyseBtn");

    let currentUploadId = null;
    let currentUploadName = "";
    let allSentences = [];

    /* ── Select upload → load topic sentences ────────────────────── */
    document.addEventListener("click", function (e) {
        const btn = e.target.closest(".select-upload-btn");
        if (!btn) return;

        const card = btn.closest("[data-upload-id]");
        if (!card) return;

        const uploadId = card.dataset.uploadId;
        if (!uploadId) return;

        currentUploadId = parseInt(uploadId, 10);
        loadTopics(currentUploadId);
    });

    function loadTopics(uploadId) {
        topicsPanel.classList.remove("d-none");
        topicsPanel.classList.add("animate-in");
        resultPanel.classList.add("d-none");

        topicSentencesList.innerHTML = `
            <div class="text-center py-3">
                <div class="spinner-border text-primary" role="status"></div>
                <p class="text-muted mt-2 mb-0">Loading topic sentences...</p>
            </div>`;

        topicsTitle.innerHTML = `<i class="bi bi-list-columns me-2 text-primary"></i>Topic Sentences`;
        topicsSubtitle.textContent = "Click a sentence to predict its importance level";

        fetch("/ml/upload/" + uploadId, {
            headers: { "X-CSRFToken": csrfToken }
        })
            .then(function (resp) {
                if (resp.redirected) {
                    window.location.href = resp.url;
                    return null;
                }
                if (!resp.ok) throw new Error("Failed to load topics");
                return resp.text();
            })
            .then(function (html) {
                if (!html) return;

                // Extract the sentences from the returned HTML partial
                // We use a JSON endpoint approach instead
                // Re-fetch as JSON directly from a new endpoint
                return loadTopicsJSON(uploadId);
            })
            .catch(function (err) {
                topicSentencesList.innerHTML = `
                    <div class="ml-error text-center py-3">
                        <i class="bi bi-exclamation-triangle me-1"></i>${err.message}
                    </div>`;
            });
    }

    /* ── Load topic sentences via JSON AJAX ──────────────────────── */
    function loadTopicsJSON(uploadId) {
        // We'll use a direct JSON response approach by fetching from upload detail
        // Actually, let's use the batch-analyse preview approach: call predict
        // but just to get sentences, we'll fetch the page and parse.
        // Better: use the /ml/upload/<id> page as a rendered partial.
        // The template returns a full page with sentences. We'll parse it.
        // But actually for clean JS, let's create a dedicated endpoint.
        // For now, let's use the existing /ml/batch-analyse/<id> as POST
        // and extract sentences from the response.
        // Actually no — let me just use a simpler approach:
        // Fetch the HTML, extract topic-sentence data- attributes

        // Simplest: re-fetch as text and look for topic items
        fetch("/ml/upload/" + uploadId, {
            headers: { "X-CSRFToken": csrfToken }
        })
            .then(function (resp) { return resp.text(); })
            .then(function (html) {
                // Create a temporary container to extract
                var parser = new DOMParser();
                var doc = parser.parseFromString(html, "text/html");
                var items = doc.querySelectorAll(".topic-sentence-item");

                allSentences = [];
                topicSentencesList.innerHTML = "";

                if (!items || items.length === 0) {
                    topicSentencesList.innerHTML = `
                        <div class="text-center py-4">
                            <i class="bi bi-inbox text-muted fs-1"></i>
                            <p class="text-muted mt-2 mb-0">No topic sentences found in this upload.</p>
                        </div>`;
                    return;
                }

                items.forEach(function (item) {
                    var text = item.dataset.text || item.textContent.trim();
                    var index = item.dataset.index || "0";
                    allSentences.push({ index: parseInt(index, 10), text: text });

                    var div = document.createElement("div");
                    div.className = "topic-sentence-item btn btn-outline-glow btn-sm text-start w-100 mb-1";
                    div.dataset.index = index;
                    div.dataset.text = text;
                    div.textContent = text.length > 120 ? text.substring(0, 120) + "…" : text;
                    div.addEventListener("click", function () {
                        predictSingle(text, uploadId);
                    });
                    topicSentencesList.appendChild(div);
                });

                topicsTitle.innerHTML =
                    '<i class="bi bi-list-columns me-2 text-primary"></i>Topic Sentences (' +
                    items.length + ')';

                // Show upload name
                var nameEl = doc.querySelector(".upload-name-display");
                if (nameEl) currentUploadName = nameEl.textContent;
            })
            .catch(function (err) {
                topicSentencesList.innerHTML = `
                    <div class="ml-error text-center py-3">
                        <i class="bi bi-exclamation-triangle me-1"></i>${err.message}
                    </div>`;
            });
    }

    /* ── Single prediction ───────────────────────────────────────── */
    function predictSingle(text, uploadId) {
        resultPanel.classList.remove("d-none");
        resultContent.innerHTML = `
            <div class="text-center py-3">
                <div class="spinner-border text-primary mb-2" role="status"></div>
                <p class="text-muted mb-0">Classifying topic...</p>
            </div>`;

        fetch("/ml/predict", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken,
            },
            body: JSON.stringify({ text: text, upload_id: uploadId }),
        })
            .then(function (resp) {
                if (!resp.ok) {
                    return resp.json().then(function (err) {
                        throw new Error(err.error || "Prediction failed");
                    });
                }
                return resp.json();
            })
            .then(function (data) {
                renderPrediction(data, text);
            })
            .catch(function (err) {
                resultContent.innerHTML = `
                    <div class="ml-error">
                        <i class="bi bi-exclamation-triangle me-1"></i>${err.message}
                    </div>`;
            });
    }

    /* ── Batch analysis ──────────────────────────────────────────── */
    if (batchBtn) {
        batchBtn.addEventListener("click", function () {
            if (!currentUploadId || allSentences.length === 0) return;

            batchBtn.disabled = true;
            batchBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Analysing...';

            resultPanel.classList.remove("d-none");
            resultContent.innerHTML = `
                <div class="text-center py-3">
                    <div class="spinner-border text-primary mb-2" role="status"></div>
                    <p class="text-muted mb-0">Analysing ${allSentences.length} topic sentences...</p>
                </div>`;

            fetch("/ml/batch-analyse/" + currentUploadId, {
                method: "POST",
                headers: {
                    "X-CSRFToken": csrfToken,
                },
            })
                .then(function (resp) {
                    if (!resp.ok) {
                        return resp.json().then(function (err) {
                            throw new Error(err.error || "Batch analysis failed");
                        });
                    }
                    return resp.json();
                })
                .then(function (data) {
                    renderBatchResult(data);
                })
                .catch(function (err) {
                    resultContent.innerHTML = `
                        <div class="ml-error">
                            <i class="bi bi-exclamation-triangle me-1"></i>${err.message}
                        </div>`;
                })
                .finally(function () {
                    batchBtn.disabled = false;
                    batchBtn.innerHTML = '<i class="bi bi-lightning me-1"></i>Analyse All';
                });
        });
    }

    /* ── Retrain model ───────────────────────────────────────────── */
    var retrainBtn = document.getElementById("retrainBtn");
    var retrainStatus = document.getElementById("retrainStatus");
    var trainBtn = document.getElementById("trainBtn");
    var trainStatus = document.getElementById("trainStatus");

    function triggerTrain(btn, statusEl) {
        if (btn) btn.disabled = true;
        if (statusEl) {
            statusEl.classList.remove("d-none");
            statusEl.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Training...';
        }

        fetch("/ml/train", {
            method: "POST",
            headers: { "X-CSRFToken": csrfToken },
        })
            .then(function (resp) {
                if (!resp.ok) return resp.json().then(function (err) { throw new Error(err.error); });
                return resp.json();
            })
            .then(function (data) {
                if (statusEl) {
                    statusEl.innerHTML = '<span class="text-success"><i class="bi bi-check-circle me-1"></i>Training complete! Accuracy: ' + (data.accuracy * 100).toFixed(1) + '%</span>';
                }
                setTimeout(function () { location.reload(); }, 2000);
            })
            .catch(function (err) {
                if (statusEl) {
                    statusEl.innerHTML = '<span class="text-danger"><i class="bi bi-x-circle me-1"></i>' + err.message + '</span>';
                }
                if (btn) btn.disabled = false;
            });
    }

    if (retrainBtn && retrainStatus) {
        retrainBtn.addEventListener("click", function () {
            triggerTrain(retrainBtn, retrainStatus);
        });
    }
    if (trainBtn && trainStatus) {
        trainBtn.addEventListener("click", function () {
            triggerTrain(trainBtn, trainStatus);
        });
    }

    /* ── Render helpers ──────────────────────────────────────────── */
    function renderPrediction(data, text) {
        var imp = data.importance ? data.importance.toLowerCase() : "low";
        var confidence = data.confidence || 0;
        var probs = data.probabilities || {};

        resultContent.innerHTML = `
            <div class="ml-prediction-card importance-${imp}">
                <p class="small text-muted mb-2"><i class="bi bi-quote me-1"></i>${text}</p>
                <div class="d-flex align-items-center gap-3 mb-2">
                    <span class="ml-prediction-badge ${imp}">${data.importance || "Unknown"}</span>
                    <span class="text-muted small">Confidence: ${(confidence * 100).toFixed(1)}%</span>
                </div>
                <div class="ml-confidence-bar">
                    <div class="ml-confidence-fill ${imp}" style="width:${(confidence * 100).toFixed(0)}%"></div>
                </div>
                <div class="row g-2 mt-3">
                    ${Object.entries(probs).map(function ([cls, prob]) {
                        return '<div class="col-4 text-center small">' +
                            '<div class="fw-semibold">' + cls + '</div>' +
                            '<div class="text-muted">' + (prob * 100).toFixed(1) + '%</div>' +
                            '</div>';
                    }).join("")}
                </div>
            </div>`;
    }

    function renderBatchResult(data) {
        var summary = data.summary || {};
        var total = data.total || 0;

        resultContent.innerHTML = `
            <div class="glass-panel">
                <h4 class="fw-semibold mb-3">Batch Analysis: ${data.upload_name || "Notes"}</h4>
                <div class="ml-batch-summary mb-3">
                    <div class="ml-batch-stat">
                        <span class="stat-num" style="color:#22c55e">${summary.High || 0}</span>
                        <span class="stat-label">High Importance</span>
                    </div>
                    <div class="ml-batch-stat">
                        <span class="stat-num" style="color:#fbbf24">${summary.Medium || 0}</span>
                        <span class="stat-label">Medium Importance</span>
                    </div>
                    <div class="ml-batch-stat">
                        <span class="stat-num" style="color:#94a3b8">${summary.Low || 0}</span>
                        <span class="stat-label">Low Importance</span>
                    </div>
                    <div class="ml-batch-stat">
                        <span class="stat-num" style="color:var(--dash-cyan)">${total}</span>
                        <span class="stat-label">Total Topics</span>
                    </div>
                </div>
                <p class="text-muted small mb-0">
                    <i class="bi bi-info-circle me-1"></i>
                    Model analysed ${total} topic sentences. Focus study time on High-importance topics.
                </p>
            </div>`;
    }

    // ── Past Paper Pattern Predictor ──────────────────────────────
    const predictPatternBtn = document.getElementById("predictPatternBtn");
    const patternResult = document.getElementById("patternResult");
    const patternEmpty = document.getElementById("patternEmpty");
    const patternSummary = document.getElementById("patternSummary");

    if (predictPatternBtn) {
        // Enable button when upload is selected
        document.addEventListener("click", function (e) {
            var btn = e.target.closest(".select-upload-btn");
            if (btn) {
                predictPatternBtn.disabled = false;
            }
        });

        predictPatternBtn.addEventListener("click", function () {
            if (!currentUploadId) {
                alert("Select an upload first.");
                return;
            }

            predictPatternBtn.disabled = true;
            predictPatternBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Analysing...';

            apiPost("/ml/predict-pattern/" + currentUploadId, {})
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    predictPatternBtn.disabled = false;
                    predictPatternBtn.innerHTML = '<i class="bi bi-lightning me-1"></i>Predict Pattern';

                    if (data.error) {
                        alert(data.error);
                        return;
                    }

                    patternEmpty.classList.add("d-none");
                    patternResult.classList.remove("d-none");

                    renderPatternChart(data);
                    renderPatternSummary(data);
                })
                .catch(function (err) {
                    predictPatternBtn.disabled = false;
                    predictPatternBtn.innerHTML = '<i class="bi bi-lightning me-1"></i>Predict Pattern';
                    console.error(err);
                    alert("Failed to analyse pattern.");
                });
        });
    }

    function renderPatternChart(data) {
        var predictions = data.predictions || [];
        var labels = predictions.map(function (p) { return p.category; });
        var scores = predictions.map(function (p) { return p.probability; });

        var colors = [
            "rgba(34,211,238,0.7)", "rgba(167,139,250,0.7)", "rgba(251,191,36,0.7)",
            "rgba(34,197,94,0.7)", "rgba(251,113,133,0.7)", "rgba(148,163,184,0.7)",
            "rgba(99,102,241,0.7)", "rgba(251,146,60,0.7)",
        ];

        var ctx = document.getElementById("patternChart");
        if (!ctx) return;

        // Destroy existing chart using Chart.getChart()
        const existingPattern = Chart.getChart(ctx);
        if (existingPattern) existingPattern.destroy();

        new Chart(ctx, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [{
                    label: "Probability %",
                    data: scores,
                    backgroundColor: colors.slice(0, labels.length),
                    borderWidth: 0,
                    borderRadius: 4,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: "y",
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: function (ctx) {
                                return ctx.parsed.x + "%";
                            },
                        },
                    },
                },
                scales: {
                    x: {
                        grid: { color: "rgba(148,163,184,0.1)" },
                        ticks: { color: "#94a3b8", font: { size: 11 } },
                        max: 100,
                    },
                    y: {
                        grid: { display: false },
                        ticks: { color: "#94a3b8", font: { size: 11 } },
                    },
                },
            },
        });
    }

    function renderPatternSummary(data) {
        var html = '<div class="pattern-summary">';
        html += '<h4 class="fw-semibold mb-2">' + data.dominant_category + '</h4>';
        html += '<p class="display-6 fw-bold" style="color:#22d3ee">' + data.dominant_probability + '%</p>';
        html += '<p class="text-muted small mb-3">Dominant topic probability</p>';
        html += '<p class="small text-muted mb-0"><i class="bi bi-key me-1"></i>' + data.total_keywords + ' keywords matched across ' + (data.predictions || []).length + ' categories</p>';
        html += '</div>';
        patternSummary.innerHTML = html;
    }

    // ── Mistake Pattern Classifier ────────────────────────────────
    const analyseMistakesBtn = document.getElementById("analyseMistakesBtn");
    const mistakeResult = document.getElementById("mistakeResult");
    const mistakeEmpty = document.getElementById("mistakeEmpty");
    const mistakeSummary = document.getElementById("mistakeSummary");

    if (analyseMistakesBtn) {
        analyseMistakesBtn.addEventListener("click", function () {
            analyseMistakesBtn.disabled = true;
            analyseMistakesBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Analysing...';

            apiGet("/ml/mistake-analysis")
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    analyseMistakesBtn.disabled = false;
                    analyseMistakesBtn.innerHTML = '<i class="bi bi-search me-1"></i>Analyse Mistakes';

                    if (data.error) {
                        alert(data.error);
                        return;
                    }

                    mistakeEmpty.classList.add("d-none");
                    mistakeResult.classList.remove("d-none");

                    renderMistakeChart(data);
                    renderMistakeSummary(data);
                })
                .catch(function (err) {
                    analyseMistakesBtn.disabled = false;
                    analyseMistakesBtn.innerHTML = '<i class="bi bi-search me-1"></i>Analyse Mistakes';
                    console.error(err);
                    alert("Failed to analyse mistakes.");
                });
        });
    }

    function renderMistakeChart(data) {
        var agg = data.aggregate || {};
        var labels = ["Conceptual", "Careless", "Guessing"];
        var values = [agg.Conceptual || 0, agg.Careless || 0, agg.Guessing || 0];
        var colors = ["#fb7185", "#fbbf24", "#22d3ee"];

        var ctx = document.getElementById("mistakeChart");
        if (!ctx) return;

        // Destroy existing chart using Chart.getChart()
        const existingMistake = Chart.getChart(ctx);
        if (existingMistake) existingMistake.destroy();

        new Chart(ctx, {
            type: "doughnut",
            data: {
                labels: labels,
                datasets: [{
                    data: values,
                    backgroundColor: colors,
                    borderWidth: 0,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "55%",
                plugins: {
                    legend: {
                        position: "bottom",
                        labels: { color: "#94a3b8", font: { size: 11 }, padding: 12 },
                    },
                },
            },
        });
    }

    function renderMistakeSummary(data) {
        var agg = data.aggregate || {};
        var total = data.total_quizzes || 0;
        var dominant = data.dominant_overall || "None";

        var adviceClass = "text-muted";
        var adviceIcon = "bi-info-circle";
        if (dominant === "Conceptual") { adviceClass = "text-danger"; adviceIcon = "bi-book"; }
        else if (dominant === "Careless") { adviceClass = "text-warning"; adviceIcon = "bi-eye"; }
        else if (dominant === "Guessing") { adviceClass = "text-info"; adviceIcon = "bi-question-circle"; }

        var html = '<div class="mistake-summary">';
        html += '<div class="row g-2 mb-3">';
        html += '<div class="col-4"><div class="mistake-stat"><span class="mistake-num" style="color:#fb7185">' + (agg.Conceptual || 0) + '</span><span class="mistake-label">Conceptual</span></div></div>';
        html += '<div class="col-4"><div class="mistake-stat"><span class="mistake-num" style="color:#fbbf24">' + (agg.Careless || 0) + '</span><span class="mistake-label">Careless</span></div></div>';
        html += '<div class="col-4"><div class="mistake-stat"><span class="mistake-num" style="color:#22d3ee">' + (agg.Guessing || 0) + '</span><span class="mistake-label">Guessing</span></div></div>';
        html += '</div>';

        if (data.per_quiz && data.per_quiz.length > 0) {
            html += '<h6 class="fw-semibold mb-2">Per-Quiz Breakdown</h6><div class="mistake-per-quiz">';
            data.per_quiz.slice(0, 5).forEach(function (q) {
                var c = q.categories || {};
                var badgeClass = "badge bg-secondary";
                if (q.dominant === "Conceptual") badgeClass = "badge bg-danger";
                else if (q.dominant === "Careless") badgeClass = "badge bg-warning text-dark";
                else if (q.dominant === "Guessing") badgeClass = "badge bg-info";
                html += '<div class="mistake-quiz-row"><span class="mistake-quiz-name">' + q.topic.substring(0, 40) + '</span><span class="' + badgeClass + '">' + q.dominant + '</span></div>';
            });
            html += '</div>';
        }

        html += '<hr><div class="' + adviceClass + ' small"><i class="bi ' + adviceIcon + ' me-1"></i>' + (data.advice || "Keep practicing!") + '</div>';
        html += '<p class="text-muted small mt-2 mb-0">Based on ' + total + ' quiz attempt(s)</p>';
        html += '</div>';
        mistakeSummary.innerHTML = html;
    }

    // ── API helpers ───────────────────────────────────────────────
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
})();
