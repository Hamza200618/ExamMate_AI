/**
 * ExamMate AI — AI Guess Paper Generator
 *
 * Handles file uploads, AJAX analysis, Chart.js rendering,
 * course validation, and professional PDF download.
 */
(function () {
    "use strict";

    const csrfToken = document.getElementById("csrfToken")?.value || "";

    // Upload state
    let lectureIds = [];
    let paperIds = [];
    let lectureCount = 0;
    let paperCount = 0;
    const MAX_FILES = 10;

    // DOM refs
    const lectureInput = document.getElementById("lectureInput");
    const paperInput = document.getElementById("paperInput");
    const lectureFiles = document.getElementById("lectureFiles");
    const paperFiles = document.getElementById("paperFiles");
    const analyseBtn = document.getElementById("analyseBtn");
    const uploadProgress = document.getElementById("uploadProgress");
    const progressBar = document.getElementById("progressBar");
    const progressText = document.getElementById("progressText");
    const reportSection = document.getElementById("reportSection");
    const courseAlert = document.getElementById("courseAlert");
    const courseErrorMsg = document.getElementById("courseErrorMessage");
    const downloadPdfBtn = document.getElementById("downloadPdfBtn");

    // ── Upload Zone Click → File Dialog ──────────────────────────
    document.getElementById("lectureBtn").addEventListener("click", function () {
        lectureInput.click();
    });
    document.getElementById("paperBtn").addEventListener("click", function () {
        paperInput.click();
    });

    // ── Drag & Drop ──────────────────────────────────────────────
    function setupDropZone(zoneId, inputId, category) {
        const zone = document.getElementById(zoneId);
        if (!zone) return;

        zone.addEventListener("dragover", function (e) {
            e.preventDefault();
            zone.classList.add("drag-over");
        });
        zone.addEventListener("dragleave", function () {
            zone.classList.remove("drag-over");
        });
        zone.addEventListener("drop", function (e) {
            e.preventDefault();
            zone.classList.remove("drag-over");
            const files = e.dataTransfer.files;
            if (files.length) {
                handleFiles(files, category);
            }
        });
    }
    setupDropZone("lectureZone", "lectureInput", "lecture");
    setupDropZone("paperZone", "paperInput", "past_paper");

    // ── File Input Change ────────────────────────────────────────
    lectureInput.addEventListener("change", function () {
        handleFiles(this.files, "lecture");
        this.value = "";
    });
    paperInput.addEventListener("change", function () {
        handleFiles(this.files, "past_paper");
        this.value = "";
    });

    // ── File Upload Handler ──────────────────────────────────────
    function handleFiles(files, category) {
        const currentCount = category === "lecture" ? lectureCount : paperCount;
        const remaining = MAX_FILES - currentCount;

        if (files.length > remaining) {
            alert("Maximum " + MAX_FILES + " files per category. You can add " + remaining + " more.");
            return;
        }

        uploadProgress.classList.remove("d-none");
        let completed = 0;
        const total = files.length;

        for (let i = 0; i < files.length; i++) {
            uploadFile(files[i], category, function (success, data) {
                completed++;
                const pct = Math.round((completed / total) * 100);
                progressBar.style.width = pct + "%";
                progressText.textContent = "Uploading " + completed + " of " + total + "...";

                if (completed === total) {
                    progressText.textContent = "All files uploaded!";
                    setTimeout(function () {
                        uploadProgress.classList.add("d-none");
                    }, 1500);
                }
            });
        }
    }

    function uploadFile(file, category, callback) {
        const formData = new FormData();
        formData.append("file", file);
        formData.append("category", category);

        fetch("/exam-predictor/upload", {
            method: "POST",
            headers: { "X-CSRFToken": csrfToken },
            body: formData,
        })
            .then(function (r) { return r.json(); })
            .then(function (data) {
                if (data.error) {
                    alert("Upload failed for " + file.name + ": " + data.error);
                    callback(false, data);
                    return;
                }
                if (category === "lecture") {
                    lectureIds.push(data.id);
                    lectureCount++;
                    addFileToList(lectureFiles, data.file_name, "lecture", data.id);
                } else {
                    paperIds.push(data.id);
                    paperCount++;
                    addFileToList(paperFiles, data.file_name, "past_paper", data.id);
                }
                updateAnalyseBtn();
                callback(true, data);
            })
            .catch(function (err) {
                alert("Upload error: " + err.message);
                callback(false, null);
            });
    }

    function addFileToList(container, fileName, category, id) {
        const div = document.createElement("div");
        div.className = "file-item";
        div.dataset.id = id;
        div.dataset.category = category;
        div.innerHTML =
            '<i class="bi bi-file-earmark me-1"></i>' +
            '<span class="file-item-name">' + fileName + '</span>' +
            '<button class="btn btn-sm btn-outline-glow file-remove" data-id="' + id + '" data-category="' + category + '"><i class="bi bi-x"></i></button>';
        container.appendChild(div);

        div.querySelector(".file-remove").addEventListener("click", function () {
            const fid = parseInt(this.dataset.id);
            const cat = this.dataset.category;
            if (cat === "lecture") {
                lectureIds = lectureIds.filter(function (i) { return i !== fid; });
                lectureCount--;
            } else {
                paperIds = paperIds.filter(function (i) { return i !== fid; });
                paperCount--;
            }
            div.remove();
            updateAnalyseBtn();
        });
    }

    function updateAnalyseBtn() {
        analyseBtn.disabled = paperCount === 0;
    }

    // ── Analyse ──────────────────────────────────────────────────
    analyseBtn.addEventListener("click", function () {
        if (paperCount === 0) {
            alert("Upload at least one past paper.");
            return;
        }

        analyseBtn.disabled = true;
        analyseBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Analysing...';
        reportSection.classList.add("d-none");
        courseAlert.classList.add("d-none");

        fetch("/exam-predictor/analyse", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken,
            },
            body: JSON.stringify({
                lecture_ids: lectureIds,
                past_paper_ids: paperIds,
            }),
        })
            .then(function (r) { return r.json(); })
            .then(function (data) {
                analyseBtn.disabled = false;
                analyseBtn.innerHTML = '<i class="bi bi-lightning-fill me-2"></i>Generate Guess Paper';

                if (data.error) {
                    // Check if it's a course mismatch
                    if (data.course_valid === false) {
                        showCourseMismatch(data);
                    } else {
                        alert("Analysis failed: " + data.error);
                    }
                    return;
                }

                renderReport(data);
            })
            .catch(function (err) {
                analyseBtn.disabled = false;
                analyseBtn.innerHTML = '<i class="bi bi-lightning-fill me-2"></i>Generate Guess Paper';
                alert("Analysis error: " + err.message);
            });
    });

    // ── Course Mismatch ──────────────────────────────────────────
    function showCourseMismatch(data) {
        courseAlert.classList.remove("d-none");
        courseAlert.scrollIntoView({ behavior: "smooth", block: "start" });

        var msg = '<p>' + data.error.replace(/\n/g, '<br>') + '</p>';
        msg += '<div class="row g-2 mt-2">';
        msg += '<div class="col-md-6"><div class="glass-panel p-2"><small class="text-muted">Lecture Course</small><h5 class="fw-semibold mb-0 text-danger">' + (data.lecture_course || "Unknown") + '</h5></div></div>';
        msg += '<div class="col-md-6"><div class="glass-panel p-2"><small class="text-muted">Past Paper Course</small><h5 class="fw-semibold mb-0 text-danger">' + (data.paper_course || "Unknown") + '</h5></div></div>';
        msg += '</div>';
        courseErrorMsg.innerHTML = msg;
    }

    // ── Render Report ────────────────────────────────────────────
    function renderReport(data) {
        reportSection.classList.remove("d-none");
        reportSection.scrollIntoView({ behavior: "smooth", block: "start" });

        // Course Info
        document.getElementById("lectureCourseDisplay").textContent = data.lecture_course || "-";
        document.getElementById("paperCourseDisplay").textContent = data.paper_course || "-";

        // Detected Topics
        renderDetectedTopics(data.detected_topics || []);

        // Stats
        document.getElementById("confidenceValue").textContent = (data.confidence_score?.overall || 0) + "%";
        document.getElementById("lectureCount").textContent = data.total_lectures || 0;
        document.getElementById("paperCount").textContent = data.total_past_papers || 0;
        document.getElementById("questionCount").textContent = data.total_questions_extracted || 0;
        document.getElementById("reportSubtitle").textContent =
            "Based on " + data.total_lectures + " lecture(s) and " + data.total_past_papers + " past paper(s) — " +
            data.total_questions_extracted + " questions analysed. Course: " + (data.detected_course || "N/A");

        // Charts
        renderTopicFreqChart(data);
        renderTopicProbChart(data);

        // High Probability Topics
        renderHighProbabilityTopics(data);

        // Repeated Questions
        renderRepeatedQuestions(data);

        // Matched Important Questions
        renderSuggestedQuestions(data);

        // Surprise Topics
        renderSurpriseTopics(data);

        // Suggested Long Questions
        renderQuestionList("suggestedLongQuestions", data.suggested_long_questions, "long");

        // Suggested Short Questions
        renderQuestionList("suggestedShortQuestions", data.suggested_short_questions, "short");

        // Suggested MCQs
        renderMcqs(data.suggested_mcqs);

        // Revision Recommendations
        renderRevisionRecommendations(data);

        // AI Remark
        var aiRemarkEl = document.getElementById("aiRemark");
        aiRemarkEl.innerHTML = data.ai_remark || "No AI remark available.";
        document.getElementById("finalConfidenceDisplay").textContent =
            "Final Prediction Confidence: " + (data.confidence_score?.overall || 0) + "%";

        // Probability Table
        renderProbabilityTable(data);
    }

    // ── Detected Topics ──────────────────────────────────────────
    function renderDetectedTopics(topics) {
        var container = document.getElementById("detectedTopics");
        if (!topics || topics.length === 0) {
            container.innerHTML = '<span class="text-muted">No topics detected.</span>';
            return;
        }
        container.innerHTML = topics.map(function (t) {
            return '<span class="badge badge-glass fs-6 px-3 py-2">' + t + '</span>';
        }).join("");
    }

    // ── Topic Frequency Chart ────────────────────────────────────
    function renderTopicFreqChart(data) {
        const ctx = document.getElementById("topicFreqChart");
        if (!ctx) return;

        // Destroy existing chart before creating a new one
        const existingFreq = Chart.getChart(ctx);
        if (existingFreq) {
            existingFreq.destroy();
        }

        const labels = data.chart_labels || [];
        const values = data.chart_data || [];
        const colors = data.chart_colors || [];

        new Chart(ctx, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [{
                    label: "Frequency %",
                    data: values,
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
                            label: function (ctx) { return ctx.parsed.x + "%"; },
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

    // ── Topic Probability Chart ──────────────────────────────────
    function renderTopicProbChart(data) {
        const ctx = document.getElementById("topicProbChart");
        if (!ctx) return;

        // Destroy existing chart before creating a new one
        const existingProb = Chart.getChart(ctx);
        if (existingProb) {
            existingProb.destroy();
        }

        const probs = data.topic_probabilities || [];
        const labels = probs.map(function (p) { return p.category; });
        const values = probs.map(function (p) { return p.probability; });
        const colors = ["#22d3ee", "#a78bfa", "#fbbf24", "#22c55e", "#fb7185", "#94a3b8", "#6366f1", "#fb923c"];

        new Chart(ctx, {
            type: "doughnut",
            data: {
                labels: labels,
                datasets: [{
                    data: values,
                    backgroundColor: colors.slice(0, labels.length),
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
                        labels: { color: "#94a3b8", font: { size: 10 }, padding: 8 },
                    },
                },
            },
        });
    }

    // ── High Probability Topics ──────────────────────────────────
    function renderHighProbabilityTopics(data) {
        const container = document.getElementById("highProbabilityTopics");
        const probs = data.topic_probabilities || [];
        const high = probs.filter(function (p) { return p.probability > 15; });

        if (high.length === 0) {
            container.innerHTML = '<p class="text-muted">No high-probability topics detected.</p>';
            return;
        }

        container.innerHTML = high.map(function (t) {
            var pct = t.probability;
            var barColor = pct >= 40 ? "#22c55e" : pct >= 25 ? "#fbbf24" : "#22d3ee";
            return '<div class="col-md-4 col-6">' +
                '<div class="topic-card">' +
                '<h4 class="topic-card-title">' + t.category + '</h4>' +
                '<div class="topic-card-bar"><div class="topic-card-fill" style="width:' + pct + '%;background:' + barColor + '"></div></div>' +
                '<span class="topic-card-pct" style="color:' + barColor + '">' + pct + '%</span>' +
                '</div></div>';
        }).join("");
    }

    // ── Repeated Questions ──────────────────────────────────────
    function renderRepeatedQuestions(data) {
        const container = document.getElementById("repeatedQuestions");
        const repeated = data.repeated_questions || [];

        if (repeated.length === 0) {
            container.innerHTML = '<p class="text-muted"><i class="bi bi-check-circle text-success me-1"></i>No repeated questions detected.</p>';
            return;
        }

        container.innerHTML = repeated.map(function (r) {
            return '<div class="topic-sentence-item">' +
                '<div class="d-flex justify-content-between align-items-start">' +
                '<span class="flex-grow-1"><strong>' + r.question + '</strong></span>' +
                '<span class="badge bg-info ms-2">' + r.topic + '</span>' +
                '</div>' +
                '<small class="text-muted">Similar to: ' + r.similar_to + ' (Jaccard: ' + r.similarity + ')</small>' +
                '</div>';
        }).join("");
    }

    // ── Suggested Questions ──────────────────────────────────────
    function renderSuggestedQuestions(data) {
        const container = document.getElementById("suggestedQuestions");
        const suggested = data.suggested_questions || [];

        if (suggested.length === 0) {
            container.innerHTML = '<p class="text-muted">No matched important questions available.</p>';
            return;
        }

        container.innerHTML = suggested.map(function (s) {
            return '<div class="topic-sentence-item">' +
                '<div class="d-flex justify-content-between align-items-start">' +
                '<span class="flex-grow-1">' + s.question + '</span>' +
                '<span class="badge bg-warning ms-2">' + s.probability + '%</span>' +
                '</div>' +
                '<small class="text-muted">' + s.reason + '</small>' +
                '</div>';
        }).join("");
    }

    // ── Surprise Topics ──────────────────────────────────────────
    function renderSurpriseTopics(data) {
        const container = document.getElementById("surpriseTopics");
        const surprise = data.surprise_topics || [];

        if (surprise.length === 0) {
            container.innerHTML = '<p class="text-muted">No surprise topics identified.</p>';
            return;
        }

        container.innerHTML = surprise.map(function (s) {
            return '<div class="col-md-4 col-6">' +
                '<div class="topic-card due-card">' +
                '<h4 class="topic-card-title">' + s.topic + '</h4>' +
                '<div class="small"><span class="text-success">Lecture: ' + s.lecture_strength + '%</span> &middot; <span class="text-muted">Paper: ' + s.past_paper_frequency + '%</span></div>' +
                '<span class="badge bg-primary mt-1">Surprise</span>' +
                '</div></div>';
        }).join("");
    }

    // ── Question List (Long/Short) ───────────────────────────────
    function renderQuestionList(elementId, questions, type) {
        const container = document.getElementById(elementId);
        if (!container) return;

        if (!questions || questions.length === 0) {
            container.innerHTML = '<p class="text-muted">No ' + type + ' questions generated.</p>';
            return;
        }

        container.innerHTML = questions.map(function (q, i) {
            var marksLabel = q.marks ? ' &nbsp;|&nbsp; Marks: ' + q.marks : '';
            return '<div class="topic-sentence-item">' +
                '<div class="d-flex justify-content-between align-items-start">' +
                '<span class="flex-grow-1"><strong>' + (i + 1) + '.</strong> ' + q.question + '</span>' +
                '<span class="badge bg-info ms-2">' + (q.topic || "General") + '</span>' +
                '</div>' +
                '<small class="text-muted">' + marksLabel + '</small>' +
                '</div>';
        }).join("");
    }

    // ── MCQs ─────────────────────────────────────────────────────
    function renderMcqs(mcqs) {
        const container = document.getElementById("suggestedMcqs");
        if (!container) return;

        if (!mcqs || mcqs.length === 0) {
            container.innerHTML = '<p class="text-muted">No MCQs generated.</p>';
            return;
        }

        container.innerHTML = mcqs.map(function (q, i) {
            var letters = ["A", "B", "C", "D"];
            var optionsHtml = (q.options || []).map(function (opt, j) {
                return '<div class="small ms-3">' + letters[j] + ') ' + opt + '</div>';
            }).join("");
            var answerHtml = '<small class="text-muted">Answer: ' + (q.answer || "N/A") + ' &nbsp;|&nbsp; Topic: ' + (q.topic || "General") + '</small>';
            return '<div class="topic-sentence-item">' +
                '<strong>' + (i + 1) + '.</strong> ' + q.question +
                optionsHtml +
                '<br>' + answerHtml +
                '</div>';
        }).join("");
    }

    // ── Revision Recommendations ─────────────────────────────────
    function renderRevisionRecommendations(data) {
        const container = document.getElementById("revisionRecommendations");
        const surprise = data.surprise_topics || [];

        if (surprise.length === 0) {
            container.innerHTML = '<p class="text-muted">No specific revision recommendations. Ensure you review all topics evenly.</p>';
            return;
        }

        container.innerHTML = '<div class="topic-sentences-list">' +
            surprise.map(function (s) {
                return '<div class="topic-sentence-item">' +
                    '<strong>' + s.topic + '</strong> &mdash; Lecture coverage: ' + s.lecture_strength +
                    '% (strongly covered, but only ' + s.past_paper_frequency + '% in past papers)' +
                    '</div>';
            }).join("") +
            '</div>';
    }

    // ── Probability Table ────────────────────────────────────────
    function renderProbabilityTable(data) {
        const tbody = document.getElementById("probabilityTableBody");
        const probs = data.topic_probabilities || [];
        const freqs = data.topic_frequencies || [];
        const confidence = data.confidence_score?.per_topic || [];

        const freqMap = {};
        freqs.forEach(function (f) { freqMap[f.topic] = f.frequency; });
        const confMap = {};
        confidence.forEach(function (c) { confMap[c.topic] = c.confidence; });

        tbody.innerHTML = probs.map(function (p) {
            var freq = freqMap[p.category] || 0;
            var conf = confMap[p.category] || 0;
            var status = p.probability > 30 ? '<span class="badge bg-success">High</span>' :
                p.probability > 15 ? '<span class="badge bg-warning text-dark">Medium</span>' :
                '<span class="badge bg-secondary">Low</span>';
            return '<tr>' +
                '<td class="fw-semibold">' + p.category + '</td>' +
                '<td>' + p.probability + '%</td>' +
                '<td>' + freq + '%</td>' +
                '<td>' + conf + '%</td>' +
                '<td>' + status + '</td>' +
                '</tr>';
        }).join("");
    }

    // ── Auto-load saved prediction from database ─────────────────
    function loadSavedPrediction() {
        fetch("/exam-predictor/saved-result", {
            method: "GET",
            headers: { "X-CSRFToken": csrfToken },
        })
            .then(function (r) {
                if (r.status === 404) return null;
                return r.json();
            })
            .then(function (data) {
                if (!data || !data.exists) return;

                // Restore file IDs
                lectureIds = data.lecture_ids || [];
                paperIds = data.past_paper_ids || [];
                lectureCount = lectureIds.length;
                paperCount = paperIds.length;

                // Show clear button
                var clearBtn = document.getElementById("clearPredictionBtn");
                if (clearBtn) clearBtn.style.display = "inline-block";

                // Update analyse button
                updateAnalyseBtn();

                // Render saved report
                var report = data.report_data;
                if (report && Object.keys(report).length > 0) {
                    renderReport(report);
                }
            })
            .catch(function () {
                // No saved result — normal state
            });
    }

    // ── Clear Prediction ─────────────────────────────────────────
    var clearPredictionBtn = document.getElementById("clearPredictionBtn");
    if (clearPredictionBtn) {
        clearPredictionBtn.addEventListener("click", function () {
            if (!confirm("Are you sure you want to remove all uploaded files and generated prediction data?\nThis action cannot be undone.")) {
                return;
            }

            fetch("/exam-predictor/clear-result", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                },
                body: JSON.stringify({}),
            })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    if (data.error) {
                        alert("Failed to clear: " + data.error);
                        return;
                    }

                    // Reset all state
                    lectureIds = [];
                    paperIds = [];
                    lectureCount = 0;
                    paperCount = 0;
                    lectureFiles.innerHTML = "";
                    paperFiles.innerHTML = "";
                    reportSection.classList.add("d-none");
                    courseAlert.classList.add("d-none");
                    clearPredictionBtn.style.display = "none";
                    updateAnalyseBtn();

                    // Reset analyse button
                    analyseBtn.disabled = true;
                    analyseBtn.innerHTML = '<i class="bi bi-lightning-fill me-2"></i>Generate Guess Paper';
                })
                .catch(function (err) {
                    alert("Failed to clear: " + err.message);
                });
        });
    }

    // ── Load saved prediction on page start ──────────────────────
    loadSavedPrediction();

    // ── PDF Download ─────────────────────────────────────────────
    downloadPdfBtn.addEventListener("click", function () {
        if (paperIds.length === 0) {
            alert("No data to download. Generate a report first.");
            return;
        }

        downloadPdfBtn.disabled = true;
        downloadPdfBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Generating PDF...';

        fetch("/exam-predictor/download-pdf", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken,
            },
            body: JSON.stringify({
                lecture_ids: lectureIds,
                past_paper_ids: paperIds,
            }),
        })
            .then(function (resp) {
                if (!resp.ok) {
                    return resp.json().then(function (err) {
                        throw new Error(err.error || "PDF generation failed");
                    });
                }
                return resp.blob();
            })
            .then(function (blob) {
                var url = window.URL.createObjectURL(blob);
                var a = document.createElement("a");
                a.href = url;
                a.download = "Guess_Paper.pdf";
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
                window.URL.revokeObjectURL(url);
            })
            .catch(function (err) {
                alert("PDF download failed: " + err.message);
            })
            .finally(function () {
                downloadPdfBtn.disabled = false;
                downloadPdfBtn.innerHTML = '<i class="bi bi-download me-1"></i>Download PDF';
            });
    });
})();