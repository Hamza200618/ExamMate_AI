# ExamMate AI — Final Year Project Viva Preparation

> **Project:** ExamMate AI — AI-Powered Educational Quiz & Exam Preparation Platform
> **Developer Preparation Guide for Technical Viva & Exhibition**

---

## SECTION 1 — Project Overview

### What problem does this project solve?
Students struggle to prepare for exams efficiently. They have:
- Large volumes of lecture notes they must study
- Past papers they need to practice
- No way to know which topics are most important
- No AI-powered tool to quiz them dynamically
- No system to predict exam patterns from past papers

ExamMate AI solves all of these by providing a single platform where students upload notes, generate quizzes, get AI-powered study assistance, and receive predicted exam papers.

### Why was it developed?
- To bridge the gap between static study materials and interactive AI-powered learning
- To automate the tedious process of creating practice questions manually
- To provide data-driven insights into exam patterns
- To make quality exam preparation accessible to all students

### Target users
- University and college students
- Self-learners preparing for exams
- Educators who want to generate quiz content from their notes

### Real-world impact
- Reduces manual effort in question generation by **~90%**
- Provides **personalized** study recommendations based on performance
- Predicts exam topics with **confidence scoring**
- Supports **multilingual** education (English, Urdu, Roman Urdu)
- Handles both **digital and scanned** documents via OCR

### Overall workflow
```
User Uploads Notes (PDF/TXT/Image)
    ↓
OCR (if scanned) or Direct Text Extraction
    ↓
Text Preprocessing (cleaning, tokenization)
    ↓
Groq AI generates: Summary, MCQs, Questions, Explanations
    ↓
Quiz System lets students take timed/practice/exam/adaptive quizzes
    ↓
Analytics track performance, readiness, weak areas
    ↓
Study Buddy answers questions using RAG on uploaded content
    ↓
Exam Predictor analyzes lectures + past papers → Guess Paper
    ↓
PDF Report generated with predictions and study recommendations
```

---

## SECTION 2 — Architecture

### Overall System Architecture
ExamMate AI follows the **Flask Application Factory** pattern with **Blueprints** for modular route organization. The architecture is:

```
app.py (entry point)
    └── create_app() factory
        ├── config.py (configuration)
        ├── models/ (SQLAlchemy ORM)
        ├── routes/ (Flask Blueprints)
        ├── utils/ (service layer)
        ├── ml/ (machine learning)
        ├── templates/ (Jinja2 views)
        └── static/ (CSS, JS, images)
```

### Folder Structure
| Directory | Purpose |
|-----------|---------|
| `models/` | Database models (User, Upload, GeneratedContent, QuizResult) |
| `routes/` | Flask blueprints (auth, upload, quiz, ml, analytics, study_buddy, exam_predictor) |
| `utils/` | Business logic (file_handler, gemini_ai, text_preprocessing, translator, ocr_service, study_buddy, exam_predictor, pdf_generator, mistake_classifier) |
| `ml/` | Machine learning (train.py, predict.py, predict_pattern.py, dataset.csv) |
| `templates/` | Jinja2 HTML templates |
| `static/` | CSS, JavaScript, images |
| `uploads/` | User-uploaded files organized by user_id |

### Flask Architecture
- **Application Factory:** `create_app()` in `app.py` creates and configures the Flask instance
- **Blueprints:** 9 blueprints registered in `routes/__init__.py`:
  - `main_bp` — Home, health check, language switch
  - `auth_bp` — Signup, login, logout, profile
  - `dashboard_bp` — Main dashboard with stats
  - `upload_bp` — File upload and text extraction
  - `gemini_bp` — AI content generation (labeled "gemini" but uses Groq)
  - `quiz_bp` — Quiz system with 4 modes
  - `ml_bp` — ML dashboard and predictions
  - `analytics_bp` — Learning analytics
  - `study_buddy_bp` — AI Study Buddy chat
  - `exam_predictor_bp` — Guess Paper Generator

### Database Design
4 tables with MySQL via SQLAlchemy ORM:

**users:** id, username, email, password (hashed), preferred_language, created_at
**uploads:** id, user_id (FK), file_name, extracted_text, cleaned_text, upload_date
**generated_content:** id, user_id (FK), upload_id (FK), summary, mcqs (JSON), questions (JSON), explanations (JSON), language, created_at
**quiz_results:** id, user_id (FK), content_id (FK), topic, score, total_questions, answers (JSON), weak_areas (JSON), time_taken, attempted_at

### Data Flow
```
Upload → Extract → Preprocess → AI Generate → Store → Quiz → Grade → Analytics
                                              ↕
                                        Study Buddy (RAG)
                                              ↕
                                    Exam Predictor (TF-IDF + Cosine Similarity)
```

---

## SECTION 3 — Module-by-Module Explanation

### 3.1 Authentication Module
**Purpose:** User registration, login, session management, profile management

**Workflow:**
1. User signs up with username, email, password, preferred language
2. Password hashed with Werkzeug's `generate_password_hash()`
3. Session managed by Flask-Login with remember-me cookie (30 days)
4. CSRF protection via Flask-WTF

**Files:** `routes/auth.py`, `forms/auth.py`, `models/user.py`, `utils/login_manager.py`

**Why this approach:** Flask-Login is the standard for Flask authentication. Werkzeug hashing is industry-standard bcrypt-based. CSRF prevents cross-site request forgery.

### 3.2 Dashboard Module
**Purpose:** Central landing page showing user's learning statistics

**Features:**
- Greeting based on time of day
- Quiz stats (quizzes taken, avg score, study hours, streak)
- Weak topics (top 3 from quiz results)
- Recent activity feed (uploads + quizzes)
- Study progress percentage

**Files:** `routes/dashboard.py`, `templates/dashboard.html`

### 3.3 Upload System
**Purpose:** Handle file uploads (PDF, TXT, PNG, JPG) with intelligent document processing

**Workflow:**
1. Accept file upload (max 16MB)
2. Validate extension and file signature
3. For TXT: directly read text
4. For PDF: try PyPDF2 extraction first → if no text, fall back to OCR
5. For images: run OCR directly
6. Store raw + cleaned text in database

**Files:** `routes/upload.py`, `utils/file_handler.py`, `config.py`

### 3.4 OCR Pipeline (New)
**Purpose:** Extract text from scanned PDFs and images

**Technologies:** Tesseract OCR + OpenCV + PyMuPDF

**Preprocessing steps:**
1. Grayscale conversion
2. Bilateral filtering (noise removal, edge preservation)
3. Deskew (rotation correction via minAreaRect)
4. Adaptive thresholding (binarization)
5. OCR via Tesseract with LSTM engine (--oem 3 --psm 6)

**Caching:** MD5 hash of file → cached text stored in `cache/ocr/`

**Files:** `utils/ocr_service.py`

### 3.5 Text Preprocessing
**Purpose:** Clean and normalize extracted text for AI/ML consumption

**Pipeline:**
1. Unicode normalization (NFKD)
2. Remove unwanted symbols
3. Collapse whitespace
4. Lowercase
5. Tokenize
6. Remove stopwords (built-in English list)
7. Filter short tokens (min length 2)
8. Rejoin into string

**Chunking:** `chunk_tokens()` splits into overlapping segments (default 200 tokens, overlap 20)

**Files:** `utils/text_preprocessing.py`

### 3.6 Groq AI Integration
**Purpose:** Generate educational content using Groq's LLM API

**Model:** `llama-3.3-70b-versatile` via Groq REST API (OpenAI-compatible)

**Functions:**
- `generate_summary()` — Bullet-point summary
- `generate_mcqs()` — 5 MCQs with 4 options, returns JSON array
- `generate_short_questions()` — 5 short-answer questions with difficulty
- `generate_explanations()` — 3-5 key concepts with analogies
- `grade_short_answer()` — Semantic scoring 0-100
- `generate_all()` — Convenience wrapper

**Error handling:** Custom `GroqAPIError`, JSON parsing with markdown fence stripping

**Files:** `utils/gemini_ai.py`, `routes/gemini.py`

### 3.7 ML Analytics
**Purpose:** Predict topic importance (High/Medium/Low) using supervised learning

**Algorithm:** Logistic Regression on TF-IDF features

**Dataset:** 67 labeled sentences in `ml/dataset.csv`

**Pipeline:**
1. Load CSV → clean with NLTK (tokenize, stopwords, lemmatize)
2. TF-IDF vectorization (max 2000 features, unigrams + bigrams)
3. Train Logistic Regression (80/20 stratified split)
4. Evaluate: accuracy, precision, recall, F1, confusion matrix
5. Save model artifacts with joblib

**Files:** `ml/train.py`, `ml/predict.py`, `ml/dataset.csv`

### 3.8 Quiz System
**Purpose:** Interactive quiz-taking with 4 modes

**Modes:**
| Mode | Timer | Feedback | Difficulty |
|------|-------|----------|------------|
| Standard | 60s/question | On review | Fixed |
| Practice | None | Instant + auto-advance | Fixed |
| Exam | 45s/question (stricter) | On review | Fixed |
| Adaptive | 60s/question | On review | Adjusts in real-time |

**Features:**
- Progress bar + dots
- Keyboard shortcuts (arrows, 1-4 for options)
- Session storage persistence (resume on refresh)
- Auto-submit on timer expiry

**Files:** `routes/quiz.py`, `templates/quiz.html`, `templates/quiz_list.html`, `static/js/quiz.js`

### 3.9 AI Study Buddy (RAG)
**Purpose:** Answer questions about uploaded notes using Retrieval-Augmented Generation

**Workflow:**
1. User selects upload → text chunked (300 tokens, 30 overlap)
2. User asks question → keyword overlap retrieval (top 3 chunks)
3. Constrained prompt: "Only answer based on context provided"
4. Groq API generates answer
5. Source chunks displayed in sidebar

**Files:** `utils/study_buddy.py`, `routes/study_buddy.py`, `templates/study_buddy.html`, `static/js/study_buddy.js`

### 3.10 Smart Exam Predictor
**Purpose:** Generate a complete "Guess Paper" from lecture notes + past papers

**Workflow:**
1. Course detection via Groq AI
2. Course validation (lectures ≠ past papers → stop)
3. Dynamic topic extraction from documents
4. TF-IDF + Cosine Similarity (lectures vs past questions)
5. Repeated question detection (Jaccard similarity > 0.85)
6. AI-generated questions (Long, Short, MCQs)
7. Surprise topic detection
8. Confidence scoring
9. Professional PDF generation via ReportLab

**Files:** `utils/guess_paper_generator.py`, `utils/exam_predictor.py`, `utils/pdf_generator.py`, `routes/exam_predictor.py`

### 3.11 PDF Generation
**Purpose:** Generate professional Guess Paper PDF

**Library:** ReportLab

**Sections:**
- Title page (ExamMate AI, Smart Exam Predictor, date)
- Course information table
- High Probability Topics table
- Repeated Questions with similarity scores
- Matched Important Questions
- Surprise Topics
- Suggested Long Questions
- Suggested Short Questions
- Suggested MCQs
- Revision Recommendations
- AI Remark

**Files:** `utils/pdf_generator.py`

### 3.12 Analytics Module
**Purpose:** Track learning performance and provide insights

**Metrics:**
- Readiness Score (Accuracy 40% + Consistency 25% + Weak Topics 20% + Time Management 15%)
- Average score, streak, study time
- Weak areas (frequency counter)
- Topic mastery (avg score per topic)
- Score distribution
- Personalized recommendations
- Comprehension Score

**Files:** `routes/analytics.py`, `templates/analytics.html`, `static/js/analytics.js`

### 3.13 Multilingual Support
**Purpose:** Support English, Urdu, and Roman Urdu

**Implementation:**
- GoogleTranslator (deep-translator library) for Urdu
- Built-in dictionary (~50 labels) for Roman Urdu
- Jinja2 `_()` function injected via context processor
- Language stored per user in `preferred_language`

**Files:** `utils/translator.py`

### 3.14 Mistake Pattern Classifier
**Purpose:** Classify quiz mistakes into Conceptual / Careless / Guessing

**Rules:**
- **Conceptual:** Low word overlap (Jaccard < 0.6), non-adjacent MCQ wrong
- **Careless:** Adjacent MCQ (A↔B), high word overlap (>0.6), typos
- **Guessing:** Single letter, "idk", "not sure", very low overlap (<0.3)

**Files:** `utils/mistake_classifier.py`

---

## SECTION 4 — Machine Learning Viva

### ML Algorithm Used
**Logistic Regression** with TF-IDF features for multi-class text classification (High, Medium, Low importance).

### Why Logistic Regression?
- Fast training and inference
- Works well with high-dimensional sparse data (TF-IDF vectors)
- Provides probability estimates via softmax (not just labels)
- Interpretable coefficients
- Good baseline for text classification

### Dataset Preparation
- 67 manually labeled sentences from educational content
- 3 classes: High (21), Medium (23), Low (23)
- Labels assigned by educational experts based on topic exam relevance

### Feature Engineering
- **TF-IDF Vectorization:** Converts text to numerical features
  - max_features=2000
  - ngram_range=(1,2) — unigrams + bigrams
  - min_df=2 (ignore rare terms)
  - max_df=0.85 (ignore overly common terms)
- **NLTK Preprocessing:**
  - Lowercase → remove punctuation/digits → tokenize → remove stopwords → lemmatize

### Train/Test Split
- 80/20 stratified split (preserves class distribution)
- random_state=42 for reproducibility

### Evaluation Metrics
```
Accuracy: ~57%
Precision, Recall, F1-Score: Per-class in classification report
Confusion Matrix: Saved as visualization
```

### Why 57% Accuracy?
**Reasons:**
1. Small dataset (67 samples) — insufficient for complex patterns
2. Class overlap — "Medium" importance is inherently ambiguous between High and Low
3. TF-IDF captures keyword frequency but not semantic meaning
4. Single model — no ensemble or deep learning

**How accuracy could be improved:**
1. Expand dataset to 500+ samples
2. Use word embeddings (Word2Vec, GloVe) instead of TF-IDF
3. Try BERT or other transformer models
4. Implement cross-validation (currently not used)
5. Add more features (sentence position, length, section headers)

### Model Limitations
- Dataset too small for deep learning approaches
- No cross-validation implemented
- Only English language supported in ML model
- Keyword-based → misses semantic nuance
- Linear model → can't capture complex patterns

### 30 ML Viva Questions & Answers

**Q1: Which ML algorithm did you use?**
A: Logistic Regression for multi-class text classification.

**Q2: Why Logistic Regression?**
A: It's fast, interpretable, works well with sparse TF-IDF vectors, and provides probability estimates.

**Q3: What is TF-IDF?**
A: Term Frequency-Inverse Document Frequency. It weights words by how frequently they appear in a document versus how rare they are across all documents.

**Q4: Why did you choose 2000 features?**
A: Balance between capturing enough vocabulary and avoiding the curse of dimensionality with only 67 samples.

**Q5: What preprocessing did you apply?**
A: NLTK pipeline — lowercase, remove punctuation/digits, tokenize, remove stopwords, lemmatize.

**Q6: What is your accuracy?**
A: Approximately 57%. It's acceptable for a small dataset but has room for improvement.

**Q7: Why is accuracy so low?**
A: Small dataset, class ambiguity (Medium is subjective), and TF-IDF's limited semantic capture.

**Q8: How could you improve accuracy?**
A: Larger dataset, word embeddings, BERT, ensemble methods, cross-validation.

**Q9: What is the confusion matrix?**
A: A table showing actual vs predicted classifications, saved as an image in `ml/plots/confusion_matrix.png`.

**Q10: What is precision?**
A: Of all items predicted as a class, how many were correct. TP / (TP + FP).

**Q11: What is recall?**
A: Of all actual items in a class, how many were correctly identified. TP / (TP + FN).

**Q12: What is F1-score?**
A: Harmonic mean of precision and recall. 2 * (P * R) / (P + R).

**Q13: Did you use cross-validation?**
A: No — only a single 80/20 split due to small dataset size.

**Q14: What is the train/test split ratio?**
A: 80% training, 20% testing, stratified by class.

**Q15: What is ngram_range?**
A: (1,2) — unigrams and bigrams capture both single words and two-word phrases.

**Q16: What is min_df?**
A: 2 — terms appearing in fewer than 2 documents are ignored (reduces noise).

**Q17: What is max_df?**
A: 0.85 — terms appearing in more than 85% of documents are ignored (too common to be discriminative).

**Q18: Why NLTK for preprocessing?**
A: NLTK provides robust tokenization, stopword lists, and lemmatization out of the box.

**Q19: What is lemmatization?**
A: Reducing words to their base form (e.g., "running" → "run", "better" → "good").

**Q20: How do you save the model?**
A: Using joblib — model, vectorizer, and label encoder are serialized to .joblib files.

**Q21: How does the prediction work in production?**
A: Lazy loading — model artifacts loaded on first call and cached in memory. `predict_importance()` takes text → preprocess → vectorize → predict → return class + probabilities.

**Q22: What classes do you predict?**
A: High, Medium, Low importance for educational topics.

**Q23: Is the model deployed?**
A: Yes — integrated into the ML dashboard where users can click topic sentences to get importance predictions.

**Q24: How is the model trained?**
A: Via `python ml/train.py` or through the web UI's "Train Model" button, which runs the script as a subprocess.

**Q25: What is subprocess training?**
A: The web route `/ml/train` calls `subprocess.run([sys.executable, "ml/train.py"])` — this runs training in a separate Python process.

**Q26: What are the risks of subprocess training?**
A: Blocks the web request for up to 120 seconds. Multiple simultaneous training requests could exhaust server resources.

**Q27: How would you improve this?**
A: Move training to a background task queue (Celery, RQ) and notify the user when complete.

**Q28: What is the LabelEncoder for?**
A: Converts string labels (High, Medium, Low) to integer values (0, 1, 2) for the Logistic Regression model.

**Q29: How do you get prediction probabilities?**
A: `model.predict_proba()` returns probability distribution across all classes.

**Q30: Can the model handle multiple languages?**
A: No — the stopword list and NLTK pipeline are English-only. Multilingual support is handled separately via the translator module.

---

## SECTION 5 — Groq AI Viva

### How Groq API Works
Groq provides ultra-fast LLM inference via custom hardware (Language Processing Units). The API is OpenAI-compatible — we send prompts as chat completions and receive text responses.

**Endpoint:** `https://api.groq.com/openai/v1/chat/completions`
**Model:** `llama-3.3-70b-versatile`
**Authentication:** API key in `ANTHROPIC_API_KEY` environment variable
**Timeout:** 120 seconds

### Why Groq Instead of Gemini?
- **Speed:** Groq's LPU architecture provides significantly faster inference
- **Cost:** Free tier available with generous rate limits
- **Compatibility:** OpenAI-compatible API — easy to switch providers
- **Quality:** Llama 3.3 70B provides high-quality educational content

### Prompt Engineering
All prompts follow a strict pattern:
1. System role: "You are an expert educational AI assistant for ExamMate"
2. Task instruction: Clear, specific instructions
3. Output format: "Return ONLY valid JSON" with explicit schema
4. Source text: Truncated to 15,000 characters
5. Language instruction: "Answer in {language}"

### How Summaries Are Generated
Prompt: "Write a clear, concise summary. Highlight key concepts. Use bullet points."
Returns: Plain text with bullet points.

### How MCQs Are Generated
Prompt: "Generate exactly 5 MCQs. Each must have 4 options (A-D) and one correct answer. Return ONLY valid JSON array."
Returns JSON with: question, options, answer, explanation.

### How Recommendations Are Generated
Rule-based in Python (not AI-generated). Logic in `routes/analytics.py`:
- If avg_score < 50 → "Review Core Concepts"
- If avg_score < 75 → "Focus on Weak Areas"
- If streak >= 3 → congratulate on streak
- Based on weak topics → suggest review

### How Semantic Scoring Works
`grade_short_answer()` sends student answer + reference answer to Groq with prompt:
"Evaluate semantic similarity, key concepts covered, and accuracy. Return score 0-100, feedback, strengths, weaknesses."

### How Study Buddy Answers Questions
RAG pipeline:
1. Chunk uploaded notes
2. On question → keyword overlap retrieval (top 3 chunks)
3. Constrained prompt: "Only answer based on context. If context insufficient, say 'I cannot find this information in your notes.'"
4. Return answer + source chunks

### 25 AI Viva Questions & Answers

**Q1: Which AI provider do you use?**
A: Groq, with the Llama 3.3 70B model via OpenAI-compatible API.

**Q2: Why did you choose Groq?**
A: Fast inference speed, generous free tier, OpenAI-compatible API for easy switching.

**Q3: What is the API endpoint?**
A: `https://api.groq.com/openai/v1/chat/completions`

**Q4: How do you handle API errors?**
A: Custom `GroqAPIError` exception class with try/except blocks in every caller.

**Q5: What is the timeout?**
A: 120 seconds — API calls to LLMs can be slow for long content.

**Q6: How do you ensure JSON output?**
A: Strict prompt engineering and `_parse_json_list()` / `_parse_json_dict()` helpers that strip markdown fences.

**Q7: What happens if Groq returns malformed JSON?**
A: `_parse_json_list()` raises `GroqAPIError` with the raw response snippet for debugging.

**Q8: How do you handle rate limiting?**
A: Currently no retry logic — this is a limitation. Recommendation: add exponential backoff.

**Q9: How do you generate MCQs?**
A: Prompt instructs Groq to return a JSON array of objects with question, options (A-D), answer, and explanation.

**Q10: How do you ensure MCQ quality?**
A: The prompt explicitly specifies structure, and we validate it's a valid JSON array.

**Q11: Why is the blueprint called "gemini" if you use Groq?**
A: Historical naming — started with Gemini, switched to Groq for speed. The name was never updated.

**Q12: What is the temperature setting?**
A: 0.7 — balances creativity and determinism.

**Q13: What is max_tokens?**
A: 4096 — allows for reasonably long responses.

**Q14: How do you handle the API key?**
A: Environment variable `ANTHROPIC_API_KEY`, loaded at module level in `utils/gemini_ai.py`.

**Q15: What happens if the API key is missing?**
A: `AnthropicAPIError("ANTHROPIC_API_KEY is not set in the environment.")` is raised.

**Q16: How do you categorize exam questions?**
A: Prompt instructs Groq to classify into one of the dynamically extracted topics.

**Q17: How do you detect the course name?**
A: Prompt: "Analyze these documents and determine the exact course name." Returns JSON with course_name and confidence.

**Q18: How do you generate suggested exam questions?**
A: Separate prompts for Long, Short, and MCQ types — each with lecture content as context and explicit JSON schema.

**Q19: How do you grade short answers?**
A: `grade_short_answer()` sends student + reference answer to Groq with scoring instructions.

**Q20: What is the prompt strategy for Study Buddy?**
A: "Only answer based on context provided. If context doesn't contain enough info, say so. Do NOT use external knowledge."

**Q21: How do you prevent hallucination in Study Buddy?**
A: The constrained prompt explicitly forbids external knowledge. However, this is a soft constraint — LLMs can still hallucinate.

**Q22: What is the language support?**
A: Every generation function accepts a `language` parameter. The prompt includes "Answer in {language}."

**Q23: How do you translate AI content?**
A: `translate_ai_content()` function in `utils/translator.py` iterates through MCQ options, questions, and explanations, translating each field via GoogleTranslator.

**Q24: What is the cost of running Groq API?**
A: The free tier of Groq provides sufficient credits for development. Production would require paid API access.

**Q25: Can you switch to another provider?**
A: Yes — the `_call_groq()` function is a single point of change. The OpenAI-compatible format means switching to OpenAI, Anthropic, or any compatible provider requires minimal code changes.

---

## SECTION 6 — Study Buddy (RAG) Viva

### Complete Workflow
1. **Upload:** User uploads lecture notes (PDF, TXT, or image via OCR)
2. **Chunking:** Text is split into overlapping segments of 300 tokens with 30 token overlap
3. **Question:** User types a question in the chat interface
4. **Retrieval:** Keyword overlap scoring finds top 3 relevant chunks
5. **Context Construction:** Top chunks formatted as [Chunk 1], [Chunk 2], [Chunk 3]
6. **Prompt Construction:** "Only answer based on the context below. If insufficient info, say you can't find it."
7. **Generation:** Groq API generates the answer
8. **Display:** Answer shown in chat + source chunks in sidebar

### Document Upload Flow
```
User selects upload from dropdown
    ↓
POST /study-buddy/select with upload_id
    ↓
Route fetches Upload from DB
    ↓
chunk_text() splits into 300-token segments
    ↓
Chunks returned to frontend JS
    ↓
Input enabled, user can ask questions
```

### Chunking Details
- **Chunk size:** 300 tokens (words)
- **Overlap:** 30 tokens between consecutive chunks
- **Method:** Reuses `utils/text_preprocessing.py`'s `chunk_tokens()` function
- **Why overlap?** Ensures context isn't lost at chunk boundaries

### Retrieval Approach (Keyword Overlap)
- **Not vector embeddings** — this is a simpler approach
- Question is tokenized into lowercase words
- Each chunk is tokenized into lowercase words
- Score = number of overlapping tokens / total question tokens
- Top 3 chunks by score are selected
- **Fallback:** If all scores are 0, first 3 chunks are used

### Why keyword overlap instead of embeddings?
- Simpler implementation — no need for sentence-transformer models
- Faster — no embedding computation needed
- Acceptable for small documents (lecture notes)
- **Trade-off:** Less semantically accurate than embeddings

### Advantages of the RAG approach
- Answers are grounded in user's content (not general knowledge)
- Constrained prompt reduces hallucination
- Source chunks are displayed for verification
- No fine-tuning needed — works out of the box with any uploaded content

### Limitations
- Keyword retrieval misses semantic similarity
- No embeddings → "car" and "automobile" wouldn't match
- 300-token chunks may split important context
- Only top 3 chunks used → may miss relevant content
- No conversation memory between questions

### 20 Study Buddy Viva Questions & Answers

**Q1: What is RAG?**
A: Retrieval-Augmented Generation — retrieving relevant context from documents before sending to the LLM for answer generation.

**Q2: How does your RAG implementation work?**
A: Chunk uploads → on question, retrieve top 3 chunks via keyword overlap → construct constrained prompt → generate answer via Groq.

**Q3: What chunk size did you use?**
A: 300 tokens with 30 token overlap.

**Q4: Why 300 tokens?**
A: Balances context completeness with the LLM's context window limits.

**Q5: What retrieval method did you use?**
A: Keyword overlap scoring — not vector embeddings.

**Q6: Why not use embeddings?**
A: Simpler implementation, faster, acceptable for lecture notes. Trade-off: less semantic accuracy.

**Q7: What is the overlap for?**
A: Ensures context isn't cut off at chunk boundaries.

**Q8: How do you construct the prompt?**
A: "Only answer based on context provided. If insufficient, say 'I cannot find this information.' Do NOT use external knowledge."

**Q9: How do you prevent hallucination?**
A: Constrained prompt and displayed source chunks for verification. However, it's a soft constraint.

**Q10: What happens if no chunks match?**
A: Fallback to first 3 chunks. The LLM will respond "I cannot find this information in your notes."

**Q11: Is there conversation memory?**
A: No — each question is independent. This is a limitation.

**Q12: How would you add memory?**
A: Store chat history in the frontend and include last N exchanges in the prompt context.

**Q13: How do you display sources?**
A: Source Context sidebar shows the top 3 chunks with match percentage and chunk text.

**Q14: What is the score shown for each chunk?**
A: `(overlapping tokens / question tokens) * 100` as a percentage.

**Q15: Can the Study Buddy handle multiple uploads?**
A: Yes — user can select any upload from the dropdown. Only one upload at a time.

**Q16: How is the Study Buddy different from regular chat with an LLM?**
A: Regular chat uses general knowledge. Study Buddy is grounded in the user's specific uploaded content.

**Q17: What happens if the uploaded document is very large?**
A: Chunking limits to 120 items. Large documents may not be fully covered.

**Q18: How would you improve the retrieval?**
A: Add sentence-transformer embeddings, vector database (Chroma, FAISS), and semantic search.

**Q19: Is the Study Buddy multilingual?**
A: The prompt includes "Answer in {language}" — passed from the user's preferred language setting.

**Q20: How do you handle API errors in Study Buddy?**
A: Try/except wraps the Groq call. On error, returns "Sorry, I encountered an error: {message}".

---

## SECTION 7 — Smart Exam Predictor Viva

### Complete Workflow
```
Upload Lecture Notes + Past Papers
    ↓
Course Detection (Groq AI)
    ↓
Course Validation (same course?)
    ↓
Dynamic Topic Extraction (Groq AI)
    ↓
Split past papers into individual questions
    ↓
Categorize questions into topics
    ↓
TF-IDF Vectorization (lectures + questions)
    ↓
Cosine Similarity (lecture vectors × question vectors)
    ↓
Repeated Question Detection (Jaccard similarity > 0.85)
    ↓
Topic Probability Scoring
    ↓
AI Question Generation (Long, Short, MCQs)
    ↓
Surprise Topic Detection
    ↓
Confidence Scoring
    ↓
Professional PDF Generation (ReportLab)
```

### Topic Extraction
- **Old approach (removed):** Predefined 8 categories (Biology, Chemistry, etc.)
- **New approach:** Groq AI extracts topics dynamically from the actual uploaded documents
- **Example:** For Communication Skills notes → Communication Process, Listening Skills, Verbal Communication, Presentation Skills

### Course Detection
- Groq AI analyzes lecture notes → returns course name + confidence score
- Separate analysis for past papers
- If courses don't match → prediction stops with error message

### Course Validation
- Normalizes both course names to lowercase
- Checks: exact match, substring match (lecture in paper name or vice versa)
- If different → returns error: "Lecture Course: {X} vs Past Paper Course: {Y}. Please upload files from the same course."

### TF-IDF
- Max 1000 features
- Stop words removed
- Applied to combined lecture texts + question texts

### Cosine Similarity
- Lecture vectors vs question vectors
- Average similarity per question
- Higher similarity → question well-covered by lectures

### Probability Score
Composite of:
- Past paper frequency (30%)
- Cosine similarity × 100 (30%)
- Lecture keyword coverage (40%)

### Guess Paper Contents
1. High Probability Topics (cards with animated bars)
2. Repeated Questions (Jaccard > 0.85)
3. Matched Important Questions (from high-probability topics)
4. Surprise Topics (high lecture coverage, low paper frequency)
5. Suggested Long Questions (AI-generated, with marks)
6. Suggested Short Questions (AI-generated, with marks)
7. Suggested MCQs (AI-generated, with options + answers)
8. Revision Recommendations
9. AI Remark

### Charts
- **Topic Frequency Chart:** Horizontal bar chart showing % of past paper questions per topic
- **Topic Probability Chart:** Doughnut chart showing lecture-paper similarity per topic

### PDF Generation
- **Library:** ReportLab
- **Format:** Professional A4 PDF with:
  - Title page (ExamMate AI, Smart Exam Predictor, date)
  - Course information table
  - All sections with proper headings, tables, and spacing

### 25 Exam Predictor Viva Questions & Answers

**Q1: What is the Smart Exam Predictor?**
A: A system that analyzes lecture notes and past papers to generate a predicted "Guess Paper" with topic probabilities, repeated questions, and AI-generated sample questions.

**Q2: How does course detection work?**
A: Groq AI analyzes uploaded documents and returns a course name with confidence score. Separate detection for lectures and past papers.

**Q3: What happens if courses don't match?**
A: Prediction stops with an error message showing both detected courses and asking the user to upload matching files.

**Q4: How are topics extracted?**
A: Groq AI dynamically extracts topics from the documents — no hardcoded subject lists.

**Q5: What is the difference between the old and new topic approach?**
A: Old: 8 predefined categories (Computer Science, Physics, etc.). New: Groq AI extracts topics from actual content.

**Q6: How are past paper questions split?**
A: Regex-based splitting on patterns like "1.", "Q1)", "Question 1:", etc.

**Q7: How are questions categorized into topics?**
A: Groq AI classifies each question into one of the dynamically extracted topics.

**Q8: What is TF-IDF used for?**
A: Converting text into numerical vectors for similarity comparison between lectures and questions.

**Q9: What is cosine similarity?**
A: A measure of similarity between two non-zero vectors, ranging from 0 (no similarity) to 1 (identical).

**Q10: How do you calculate topic probability?**
A: Composite: past paper frequency (30%) + cosine similarity × 100 (30%) + lecture keyword coverage (40%).

**Q11: How do you detect repeated questions?**
A: Jaccard similarity > 0.85 — measures word overlap between pairs of questions.

**Q12: What is Jaccard similarity?**
A: Size of intersection divided by size of union of word sets. 1.0 = identical, 0.0 = completely different.

**Q13: How are suggested questions generated?**
A: Groq AI generates them based on lecture content, with separate prompts for Long, Short, and MCQ types.

**Q14: What are "surprise topics"?**
A: Topics strongly covered in lectures but rarely appearing in past papers — likely to appear in future exams.

**Q15: How is confidence scored?**
A: Based on lecture count (max 10), question count (max 50), and average cosine similarity.

**Q16: What libraries are used for PDF generation?**
A: ReportLab — creates professional A4 PDFs with tables, headings, and formatted text.

**Q17: What sections are in the PDF?**
A: Course info, High Probability Topics, Repeated Questions, Matched Questions, Surprise Topics, Long/Short/MCQ questions, Revision Recommendations, AI Remark.

**Q18: What is the AI Remark?**
A: A Groq-generated paragraph explaining how the Guess Paper was created (TF-IDF, cosine similarity, frequency analysis, Groq AI).

**Q19: How are charts generated?**
A: Chart.js on the frontend — horizontal bar for topic frequency, doughnut for topic probability.

**Q20: Can this work with scanned documents?**
A: Yes — the OCR pipeline extracts text from scanned PDFs and images before analysis.

**Q21: How long does analysis take?**
A: Variable — depends on document size and number of Groq API calls (course detection + topic extraction + question categorization + question generation).

**Q22: What is the max file limit?**
A: 10 files per category (lectures and past papers).

**Q23: What file types are supported?**
A: PDF, TXT, PNG, JPG — plus OCR for scanned PDFs.

**Q24: How would you improve the predictor?**
A: Add vector embeddings for better similarity, more training data for topic classification, and a larger dataset for confidence calibration.

**Q25: Is this module connected to the ML module?**
A: Originally yes — it used `predict_pattern()` for topic probability. The new version uses Groq AI exclusively for dynamic extraction.

---

## SECTION 8 — Object-Oriented Programming Viva

### Classes in the Project

**Model Classes (SQLAlchemy ORM):**
1. `User(db.Model, UserMixin)` — User accounts
2. `Upload(db.Model)` — Uploaded files with extracted text
3. `GeneratedContent(db.Model)` — AI-generated content
4. `QuizResult(db.Model)` — Quiz attempts and scores

**Exception Classes:**
5. `UploadError(Exception)` — File upload errors
6. `GroqAPIError(Exception)` — Groq API errors

**Form Classes (Flask-WTF):**
7. `SignupForm(FlaskForm)` — Registration form
8. `LoginForm(FlaskForm)` — Login form
9. `ProfileForm(FlaskForm)` — Profile edit form

**Configuration Classes:**
10. `Config` — Base configuration
11. `DevelopmentConfig(Config)` — Development settings
12. `ProductionConfig(Config)` — Production settings
13. `TestingConfig(Config)` — Testing settings

### OOP Concepts

**Encapsulation:**
- Model classes encapsulate data + behavior (e.g., `User.set_password()`, `User.check_password()`)
- `QuizResult.percentage` property computes from score/total
- `Upload.preview_text()` method encapsulates truncation logic

**Inheritance:**
- `User` inherits from `db.Model` and `UserMixin`
- `Config` → `DevelopmentConfig`, `ProductionConfig`, `TestingConfig`
- Forms inherit from `FlaskForm`
- `UploadError` and `GroqAPIError` inherit from `Exception`

**Polymorphism:**
- `db.Model` subclasses all have `__repr__()` with different implementations
- `predict_pattern()` in `ml/predict_pattern.py` vs `categorize_question()` in guess_paper_generator — both "classify" but via different methods

**Abstraction:**
- `process_upload()` in `file_handler.py` abstracts away file validation, saving, and text extraction
- `_call_groq()` in `gemini_ai.py` abstracts HTTP request details
- `generate_guess_paper_pdf()` abstracts ReportLab complexity

### Composition
- `app.py` composes multiple services: db, csrf, login_manager, blueprints, error handlers
- `routes/__init__.py` composes blueprints into a single app

### Association
- User "has many" Uploads (one-to-many via `db.relationship`)
- Upload "has many" GeneratedContent
- GeneratedContent "has many" QuizResult

### 30 OOP Viva Questions & Answers

**Q1: What classes exist in your project?**
A: 13+ classes including model classes (User, Upload, GeneratedContent, QuizResult), exception classes (UploadError, GroqAPIError), form classes (SignupForm, LoginForm, ProfileForm), and configuration classes.

**Q2: Which class demonstrates inheritance?**
A: `DevelopmentConfig(Config)` inherits from `Config`.

**Q3: Which classes demonstrate encapsulation?**
A: `User` encapsulates password hashing — `set_password()` and `check_password()` hide implementation details.

**Q4: What is the parent class of all database models?**
A: `db.Model` from SQLAlchemy.

**Q5: What is UserMixin?**
A: A Flask-Login mixin that provides default implementations for `is_authenticated`, `is_active`, `is_anonymous`, and `get_id()`.

**Q6: How does your project use composition?**
A: `app.py` composes database, CSRF protection, login manager, blueprints, and error handlers.

**Q7: Give an example of polymorphism.**
A: All models implement `__repr__()` differently — `User` returns username, `Upload` returns filename, `QuizResult` returns topic and score.

**Q8: What is abstraction in your project?**
A: `process_upload()` abstracts file handling complexity — callers don't need to know about validation, saving, or text extraction internals.

**Q9: How do you handle exceptions?**
A: Custom exception classes (`UploadError`, `GroqAPIError`) with try/except blocks in all consumers.

**Q10: Why did you create custom exception classes?**
A: For specific error handling — upload errors vs API errors vs general errors.

**Q11: What is the relationship between User and Upload?**
A: One-to-many — one user can have many uploads, defined via `db.relationship`.

**Q12: What is the difference between a property and a method?**
A: A property (like `QuizResult.percentage`) is accessed like an attribute without parentheses. A method requires `()`.

**Q13: Give an example of a property in your code.**
A: `QuizResult.percentage` — computes `round((self.score / self.total_questions) * 100, 1)`.

**Q14: How does FlaskForm use inheritance?**
A: All forms inherit from `FlaskForm` which provides CSRF protection, validation, and rendering support.

**Q15: What is the purpose of `__init__.py`?**
A: Marks directories as Python packages and controls imports.

**Q16: How do you use composition in the configuration?**
A: `config_by_name` dict maps strings to Config classes — the app selects the right config based on environment variable.

**Q17: What design pattern does app.py use?**
A: Factory pattern — `create_app()` creates and returns a configured Flask application instance.

**Q18: What design pattern do routes use?**
A: Blueprint pattern — each route module is a separate blueprint, all registered in the app factory.

**Q19: What is the difference between association and composition?**
A: Association is a "has-a" relationship (User has Uploads). Composition is a stronger "part-of" relationship where parts don't exist independently.

**Q20: Is there any abstract class in your project?**
A: No formal abstract classes (Python ABC). However, `Config` serves as a base class that subclasses extend.

**Q21: How does Flask-Login integrate with your User class?**
A: `User` inherits `UserMixin` and Flask-Login's `@login_manager.user_loader` loads users by ID from the database.

**Q22: What is the purpose of `__repr__`?**
A: Provides a human-readable string representation of an object, useful for debugging.

**Q23: Give an example of method overriding.**
A: `ProductionConfig(Config)` overrides `DEBUG = False` while keeping all other Config attributes.

**Q24: How do you ensure data validation in forms?**
A: WTForms validators — `DataRequired`, `Email`, `Length`, `EqualTo`, `Optional`, plus custom `validate_*` methods.

**Q25: What is the Single Responsibility Principle example in your project?**
A: Each route file handles one domain — `routes/quiz.py` only handles quizzes, `routes/upload.py` only handles uploads.

**Q26: Where do you use the Observer pattern?**
A: JavaScript event listeners — DOM elements are subjects, callback functions are observers.

**Q27: Where do you use the Strategy pattern?**
A: Four quiz modes (Standard, Practice, Exam, Adaptive) — each mode is a strategy for timer, feedback, and difficulty.

**Q28: What is the difference between `classmethod` and `staticmethod`?**
A: `classmethod` receives the class as `cls`, `staticmethod` receives nothing. Neither receives the instance.

**Q29: Are any decorators used on methods?**
A: Yes — `@property` on `QuizResult.percentage` and `QuizResult.passed`, `@login_required` on routes, `@app.template_filter()`.

**Q30: How would you add a new model?**
A: Create new class in `models/`, inherit `db.Model`, define columns and relationships, import in `models/__init__.py`.

---

## SECTION 9 — Database Viva

### Tables

**users** — User accounts
| Column | Type | Constraints |
|--------|------|-------------|
| id | Integer | PK, autoincrement |
| username | String(100) | NOT NULL |
| email | String(150) | UNIQUE, NOT NULL, INDEX |
| password | String(255) | NOT NULL |
| preferred_language | String(20) | NOT NULL, default "English" |
| created_at | DateTime | NOT NULL |

**uploads** — Uploaded files
| Column | Type | Constraints |
|--------|------|-------------|
| id | Integer | PK, autoincrement |
| user_id | Integer | FK → users.id, NOT NULL, INDEX |
| file_name | String(255) | NOT NULL |
| extracted_text | Text | NULLABLE |
| cleaned_text | Text | NULLABLE (added via migration) |
| upload_date | DateTime | NOT NULL |

**generated_content** — AI-generated content
| Column | Type | Constraints |
|--------|------|-------------|
| id | Integer | PK, autoincrement |
| user_id | Integer | FK → users.id, NOT NULL, INDEX |
| upload_id | Integer | FK → uploads.id, NOT NULL, INDEX |
| summary | Text | NULLABLE |
| mcqs | Text | NULLABLE (JSON string) |
| questions | Text | NULLABLE (JSON string) |
| explanations | Text | NULLABLE (JSON string) |
| language | String(50) | NOT NULL |
| created_at | DateTime | NOT NULL |

**quiz_results** — Quiz attempts
| Column | Type | Constraints |
|--------|------|-------------|
| id | Integer | PK, autoincrement |
| user_id | Integer | FK → users.id, NOT NULL, INDEX |
| content_id | Integer | FK → generated_content.id, NULLABLE, INDEX |
| topic | String(255) | NOT NULL |
| score | Integer | NOT NULL |
| total_questions | Integer | NOT NULL |
| answers | Text | NULLABLE (JSON) |
| weak_areas | Text | NULLABLE (JSON) |
| time_taken | Integer | NULLABLE (seconds) |
| attempted_at | DateTime | NOT NULL |

### Relationships
```
User ──1:N──→ Upload ──1:N──→ GeneratedContent ──1:N──→ QuizResult
  │                                                         │
  └─────────────────────1:N─────────────────────────────────┘
```

### Normalization
- 3NF (Third Normal Form): No transitive dependencies
- User email stored once, referenced by ID everywhere
- Quiz results reference content via content_id, not duplicate content

### Indexes
- `users.email` (unique index for fast login lookup)
- `uploads.user_id` (fast lookup of user's uploads)
- `generated_content.user_id`, `generated_content.upload_id`
- `quiz_results.user_id`, `quiz_results.content_id`

### 20 Database Viva Questions & Answers

**Q1: What database are you using?**
A: MySQL (configurable via environment variables, falls back to MySQL with pymysql driver).

**Q2: How many tables do you have?**
A: 4 — users, uploads, generated_content, quiz_results.

**Q3: What ORM are you using?**
A: SQLAlchemy with Flask-SQLAlchemy extension.

**Q4: What is the primary key strategy?**
A: Auto-incrementing integers on all tables.

**Q5: What foreign keys exist?**
A: uploads.user_id → users.id, generated_content.user_id → users.id, generated_content.upload_id → uploads.id, quiz_results.user_id → users.id, quiz_results.content_id → generated_content.id.

**Q6: What is the relationship between User and Upload?**
A: One-to-many — defined by `db.relationship("User", backref=db.backref("uploads", lazy="dynamic"))`.

**Q7: Why do you store JSON strings instead of separate tables?**
A: MCQs, answers, and weak areas are variable-length lists with no fixed schema. JSON strings are simpler than creating separate tables for each.

**Q8: What is the disadvantage of storing JSON?**
A: Cannot query individual JSON fields efficiently, no referential integrity, harder to validate.

**Q9: How do you handle schema migrations?**
A: `utils/migrate.py` — custom script that checks for missing columns and runs ALTER TABLE if needed.

**Q10: Why not use Flask-Migrate/Alembic?**
A: The project started without it. The custom migration script handles the few schema changes needed.

**Q11: What columns were added via migration?**
A: `uploads.cleaned_text`, `quiz_results.content_id`, `quiz_results.total_questions`, `quiz_results.answers`, `quiz_results.time_taken`.

**Q12: Is the database normalized?**
A: Yes, to 3NF. No transitive dependencies.

**Q13: What indexes exist?**
A: Index on `users.email` for fast login, plus foreign key indexes on user_id and content_id columns.

**Q14: How do you prevent SQL injection?**
A: SQLAlchemy ORM uses parameterized queries — no raw SQL in the application code.

**Q15: How is user password stored?**
A: Werkzeug's `generate_password_hash()` — bcrypt-based hashing, not plaintext.

**Q16: What happens if the database is unavailable?**
A: SQLAlchemy raises an OperationalError, which propagates as a 500 error via the error handlers.

**Q17: How do you configure the database?**
A: Environment variables in `.env` — `DATABASE_URL` or individual MySQL config vars.

**Q18: Can you switch to another database?**
A: Yes — SQLAlchemy abstracts the underlying database. Change `SQLALCHEMY_DATABASE_URI` to use PostgreSQL, SQLite, etc.

**Q19: How do you handle concurrent uploads?**
A: Each upload creates a new database record. SQLAlchemy session handling with commit/rollback ensures data integrity.

**Q20: Do you use database transactions?**
A: SQLAlchemy sessions are transactional — `db.session.commit()` commits, `db.session.rollback()` reverts on error.

---

## SECTION 10 — Flask Viva

### 30 Flask Viva Questions & Answers

**Q1: What is Flask?**
A: A lightweight Python web framework for building web applications.

**Q2: What is the Application Factory pattern?**
A: A function (`create_app()`) that creates and configures the Flask instance. Allows multiple configurations and testing without side effects.

**Q3: What are Blueprints?**
A: Modular route containers that can be registered with a Flask app. Each blueprint can have its own routes, templates, and static files.

**Q4: How many blueprints do you have?**
A: 9 — main, auth, dashboard, upload, gemini, quiz, ml, analytics, study_buddy, exam_predictor (10 total).

**Q5: What is Jinja2?**
A: Flask's default templating engine. Supports template inheritance, filters, macros, and sandboxed execution.

**Q6: What template inheritance does your project use?**
A: `base.html` defines the layout (navbar, sidebar, main content, footer). All other templates extend it and override blocks.

**Q7: What is `url_for()`?**
A: Flask function that generates URLs from endpoint names. Allows changing routes without updating templates.

**Q8: How does Flask handle routing?**
A: Via decorators (`@app.route()` or `@blueprint.route()`) that map URLs to view functions.

**Q9: What is Flask-Login?**
A: Extension for user session management. Provides login/logout, session persistence, and `@login_required` decorator.

**Q10: How does Flask-Login track users?**
A: Stores user ID in the session cookie. On each request, loads user via `@login_manager.user_loader`.

**Q11: What is Flask-WTF?**
A: Extension for WTForms integration. Provides CSRF protection, form rendering, and validation.

**Q12: How does CSRF protection work?**
A: Flask-WTF generates a unique token per session. Forms must include this token. POST requests without valid token are rejected.

**Q13: What is SQLAlchemy?**
A: Python ORM (Object-Relational Mapper) that abstracts database operations. Flask-SQLAlchemy integrates it with Flask.

**Q14: What is `db.session`?**
A: SQLAlchemy session — tracks changes and manages database transactions. `commit()` persists changes, `rollback()` reverts.

**Q15: How do you handle environment variables?**
A: `python-dotenv` loads `.env` file. `os.getenv()` retrieves values. Config class maps them to Flask config.

**Q16: What is the Flask request lifecycle?**
A: Request → WSGI → Flask creates request context → route matching → view function executes → response returned → context torn down.

**Q17: What is `g` in Flask?**
A: Application context global — stores data during a single request. Not used in this project (could be for request-level caching).

**Q18: What is `current_app`?**
A: Proxy to the active Flask application instance. Used to access app config from blueprints.

**Q19: How do you handle file uploads in Flask?**
A: `request.files.get('file')` returns a FileStorage object. `file.save(path)` saves to the filesystem.

**Q20: What is `secure_filename()`?**
A: Werkzeug function that sanitizes filenames — removes path separators and dangerous characters.

**Q21: How do you serve static files?**
A: Flask serves files from the `static/` folder automatically. `url_for('static', filename='css/style.css')` generates the URL.

**Q22: What is a context processor?**
A: A function that injects variables into all templates. Used here to inject `app_name`, `current_year`, `_()` translation function.

**Q23: What is a template filter?**
A: A function that transforms template variables. `from_json` filter parses JSON strings in templates.

**Q24: How do you handle 404 errors?**
A: `@app.errorhandler(404)` renders a custom error template with branding.

**Q25: How do you handle 500 errors?**
A: `@app.errorhandler(500)` logs the error, rolls back the DB session, and renders a branded error page.

**Q26: What is `flash()`?**
A: Flask function to store messages in the session for display on the next request. Used for success/error notifications.

**Q27: How do you display flash messages?**
A: Templates include `{% include 'partials/_flash_messages.html' %}` which iterates over `get_flashed_messages()`.

**Q28: What is `redirect()` vs `render_template()`?**
A: `redirect()` sends HTTP 302 to another URL. `render_template()` renders a Jinja2 template and returns HTML.

**Q29: How do you handle AJAX requests?**
A: Routes check `request.is_json` or `request.get_json(silent=True)`. Return `jsonify()` for JSON responses.

**Q30: What is the difference between `url_prefix` and `host_matching`?**
A: `url_prefix` adds a prefix to all routes in a blueprint (e.g., `/quiz/start`). `host_matching` routes based on hostname (not used here).

---

## SECTION 11 — Frequently Asked Judge Questions (100)

**Q1: What is the name of your project?**
A: ExamMate AI

**Q2: What problem does it solve?**
A: Helps students prepare for exams by generating quizzes from notes, predicting exam patterns from past papers, and providing AI-powered study assistance.

**Q3: Who are the target users?**
A: University and college students.

**Q4: What technology stack did you use?**
A: Python Flask backend, MySQL database, Jinja2 templates, Bootstrap CSS, Chart.js for visualization, Groq AI for LLM, Tesseract OCR, Scikit-learn for ML.

**Q5: Why Flask instead of Django?**
A: Flask is lightweight, flexible, and better suited for API-centric applications. Django would be overkill.

**Q6: How does the upload system work?**
A: Users upload PDF, TXT, or images. For digital PDFs, PyPDF2 extracts text. For scanned PDFs and images, Tesseract OCR extracts text.

**Q7: How does OCR work?**
A: PyMuPDF converts PDF pages to images. OpenCV preprocesses (grayscale, denoise, deskew, threshold). Tesseract OCR extracts text. Results are cached by MD5 hash.

**Q8: What is the accuracy of your ML model?**
A: Approximately 57% — limited by the small dataset (67 samples). Designed as a proof-of-concept.

**Q9: Why is accuracy so low?**
A: Small dataset, class ambiguity (Medium is inherently subjective), and TF-IDF's limited semantic capture.

**Q10: How could you improve accuracy?**
A: Larger dataset (500+), word embeddings, BERT, ensemble methods, cross-validation.

**Q11: Which ML algorithm did you use?**
A: Logistic Regression with TF-IDF features for multi-class text classification.

**Q12: Why Logistic Regression?**
A: Fast, interpretable, works well with sparse TF-IDF vectors, and provides probability estimates.

**Q13: What is TF-IDF?**
A: Term Frequency-Inverse Document Frequency — weights words by their importance in a document relative to a collection.

**Q14: How does the quiz system work?**
A: Students select a quiz generated from their notes. Questions are displayed one at a time. They select answers, navigate with Previous/Next, and submit. Results are stored with weak areas.

**Q15: What quiz modes do you have?**
A: Standard (60s/q), Practice (no timer, instant feedback), Exam (45s/q, auto-submit), Adaptive (reorders by difficulty).

**Q16: How does adaptive difficulty work?**
A: Questions sorted by difficulty. Correct answer → harder question moves up. Wrong answer → easier question moves up.

**Q17: What is the Study Buddy?**
A: A RAG (Retrieval-Augmented Generation) chatbot that answers questions based on the user's uploaded notes only.

**Q18: How does the Study Buddy retrieve relevant content?**
A: Keyword overlap scoring — finds top 3 chunks that share the most words with the user's question.

**Q19: Why not use vector embeddings for retrieval?**
A: Simpler and faster for lecture notes. Embeddings would be more semantically accurate but require additional model dependencies.

**Q20: What is the Smart Exam Predictor?**
A: Analyzes lecture notes + past papers to generate a predicted Guess Paper with topic probabilities, repeated questions, and AI-generated sample questions.

**Q21: How does course detection work?**
A: Groq AI analyzes documents and returns course name + confidence. Separate detection for lectures and past papers. Validation ensures they match.

**Q22: What happens if courses don't match?**
A: Prediction stops with an error showing both detected courses.

**Q23: How are topics extracted?**
A: Groq AI dynamically extracts topics from uploaded documents — no hardcoded categories.

**Q24: How is the Guess Paper generated?**
A: TF-IDF + cosine similarity → topic probability → repeated question detection → AI question generation → PDF generation.

**Q25: What libraries are used for PDF generation?**
A: ReportLab — creates professional A4 PDFs with tables, headings, and formatted text.

**Q26: How does the analytics module work?**
A: Computes Readiness Score (accuracy 40%, consistency 25%, weak topics 20%, time management 15%), weak areas, topic mastery, and recommendations.

**Q27: What is the Readiness Score?**
A: 0-100% score measuring exam readiness based on quiz performance across four dimensions.

**Q28: How are weak areas detected?**
A: Questions answered incorrectly are extracted from quiz results and counted by frequency.

**Q29: Is there multilingual support?**
A: Yes — English, Urdu (via GoogleTranslator), and Roman Urdu (via built-in dictionary).

**Q30: How does translation work?**
A: UI labels translated via `_()` function. Content translated via GoogleTranslator. Roman Urdu via dictionary lookup.

**Q31: How do you handle API errors from Groq?**
A: Custom `GroqAPIError` exception. Try/except in all callers. Errors are logged and displayed to the user.

**Q32: What is the Groq API timeout?**
A: 120 seconds.

**Q33: What model does Groq use?**
A: `llama-3.3-70b-versatile`.

**Q34: How do you ensure JSON output from the AI?**
A: Strict prompt engineering with explicit schema. Markdown fences stripped. `_parse_json_list()` and `_parse_json_dict()` for parsing.

**Q35: How are MCQs generated?**
A: Prompt instructs Groq to return a JSON array with question, 4 options, answer letter, and explanation.

**Q36: How are short questions generated?**
A: Prompt for JSON array with question, answer, and difficulty (easy/medium/hard).

**Q37: How are explanations generated?**
A: Prompt identifies 3-5 key concepts and returns JSON with topic, explanation, and analogy.

**Q38: How does the dashboard calculate streak?**
A: Counts consecutive days with at least one quiz attempt, going backward from today.

**Q39: How is study time estimated?**
A: Each upload ≈ 0.5 hours, each quiz ≈ 0.25 hours. This is an estimate, not actual tracked time.

**Q40: How do you handle concurrent users?**
A: Flask's development server is single-threaded. Production deployment (Gunicorn/Waitress) handles concurrency.

**Q41: Is the application deployed?**
A: Designed for local deployment. Can be deployed on any platform that supports Flask.

**Q42: How do you handle security?**
A: CSRF protection, password hashing (Werkzeug), session management (Flask-Login), file validation, SQLAlchemy parameterized queries.

**Q43: How are files validated?**
A: Extension check (allowed list), file signature check (magic bytes), size check (max 16MB).

**Q44: What happens if a user uploads a malicious file?**
A: File signature validation rejects non-PDF/TXT/image files. `secure_filename()` sanitizes the stored name.

**Q45: How do you handle database failures?**
A: Try/except with `db.session.rollback()` in upload routes. Global 500 error handler for unhandled errors.

**Q46: What is the `from_json` template filter?**
A: A custom Jinja2 filter that parses JSON strings in templates — used to count MCQ questions in quiz list.

**Q47: How does the `_()` function work?**
A: Injected via context processor. Calls `translate_ui_label()` to translate UI text based on user's preferred language.

**Q48: How does the mistake classifier work?**
A: Rule-based: adjacent MCQ options = Careless, low word overlap = Conceptual, guessing keywords = Guessing.

**Q49: What is the comprehension score?**
A: Average score on quizzes that have associated summary content — measures how well users understand summarized material.

**Q50: How are recommendations generated?**
A: Rule-based in Python — not AI. Based on average score, weak areas, streak days, and readiness score.

**Q51: What is the difference between Standard and Exam mode?**
A: Standard = 60s/q. Exam = 45s/q with auto-submit on expiry (stricter, simulates real exam conditions).

**Q52: How does session storage work in quizzes?**
A: Answers saved to `sessionStorage` with key `quiz_{contentId}_{mode}`. Restored on page refresh.

**Q53: What happens when the timer reaches zero?**
A: `autoSubmit()` is called — submits the quiz with current answers.

**Q54: How are repeated questions detected?**
A: Jaccard similarity between pairs of questions. If > 0.85, marked as repeated.

**Q55: What is Jaccard similarity?**
A: |A ∩ B| / |A ∪ B| — intersection size divided by union size of word sets.

**Q56: How is the confidence score calculated?**
A: 30% lecture factor (max 10), 30% question factor (max 50), 40% similarity factor.

**Q57: How are surprise topics detected?**
A: Topics with high lecture keyword coverage (>2 occurrences) but low past paper frequency (<20%).

**Q58: How does the PDF download work?**
A: Backend generates PDF via ReportLab, returns as bytes, frontend creates blob URL and triggers download.

**Q59: What is the purpose of the AI Remark?**
A: Explains the methodology used to generate the Guess Paper (TF-IDF, cosine similarity, frequency analysis, Groq AI).

**Q60: How does course validation work?**
A: Names normalized to lowercase. Checks exact match, substring match. If different → error with both course names.

**Q61: What is the maximum files per category?**
A: 10 files per category (lectures and past papers).

**Q62: Why 10 files?**
A: Practical limit — most courses have 5-15 lecture units. 10 provides sufficient coverage without overwhelming the AI.

**Q63: How does the Study Buddy handle large documents?**
A: Text is chunked into 300-token segments. Only top 3 chunks by relevance are used for each question.

**Q64: Why 300 tokens per chunk?**
A: Balances context completeness with retrieval precision.

**Q65: What are the limitations of keyword retrieval?**
A: Misses synonyms ("car" ≠ "automobile"), doesn't capture semantic meaning, relies on exact word matches.

**Q66: How would you improve retrieval?**
A: Add sentence-transformer embeddings and a vector database (Chroma, FAISS).

**Q67: Does the Study Buddy have conversation memory?**
A: No — each question is independent. This is a limitation for follow-up questions.

**Q68: How does the translator handle Roman Urdu?**
A: Built-in dictionary of ~50 common UI labels. Content is translated via GoogleTranslator.

**Q69: What languages are supported?**
A: English, Urdu (Nastaliq script), Roman Urdu (Latin script Urdu).

**Q70: How does language affect quizzes?**
A: Users can generate quiz content in their preferred language via the language parameter in AI generation.

**Q71: What is the purpose of `utils/migrate.py`?**
A: Schema migration utility — adds columns that were introduced after the initial deployment.

**Q72: Why not use Flask-Migrate?**
A: The project evolved incrementally. The custom migration script handles the few schema changes needed.

**Q73: How does the ML model predict in real-time?**
A: Model artifacts are lazy-loaded on first call and cached in memory for subsequent predictions.

**Q74: What does the ML dashboard show?**
A: Model accuracy, training samples, classification report (precision/recall/F1 per class), confusion matrix.

**Q75: How do you train the model?**
A: Click "Train Model" in the ML dashboard or run `python ml/train.py`.

**Q76: How does batch analysis work?**
A: Analyzes all topic sentences in an upload at once, returns importance distribution (High/Medium/Low counts).

**Q77: What is the dataset size?**
A: 67 labeled sentences — 21 High, 23 Medium, 23 Low.

**Q78: How was the dataset created?**
A: Manually labeled educational sentences by relevance for exam preparation.

**Q79: Is the dataset balanced?**
A: Reasonably — 21/23/23 split across the three classes.

**Q80: What preprocessing does the ML pipeline use?**
A: NLTK — lowercase, remove punctuation/digits, tokenize, remove stopwords, lemmatize.

**Q81: What is lemmatization?**
A: Reducing words to base form (running → run, better → good).

**Q82: How are model artifacts saved?**
A: joblib serialization — model, vectorizer, and label encoder saved as .joblib files.

**Q83: What is the test split?**
A: 80/20 stratified split (preserves class distribution).

**Q84: Is cross-validation used?**
A: No — only a single split due to small dataset size.

**Q85: How does the error handler work?**
A: `utils/errors.py` registers handlers for 401, 403, 404, 413, 429, 500. Returns JSON for API routes, HTML for pages.

**Q86: What happens on a 413 error?**
A: File too large handler shows max upload size and redirects to upload page.

**Q87: How do you handle 500 errors in production?**
A: Logs the error, rolls back DB session, returns branded error page.

**Q88: How does the login manager handle unauthorized access?**
A: Redirects to login page with flash message. Returns JSON error for API routes.

**Q89: What is the remember-me duration?**
A: 30 days via Flask-Login's `REMEMBER_COOKIE_DURATION`.

**Q90: How are session cookies configured?**
A: HTTP-only (not accessible via JavaScript), not secure (HTTP allowed in development).

**Q91: What is the maximum upload size?**
A: 16 MB, configurable via environment variable.

**Q92: What file types are supported?**
A: PDF, TXT, PNG, JPG, JPEG.

**Q93: How does the file validation work?**
A: Extension check + magic byte signature check (PDF starts with %PDF, PNG with 89 50 4E 47, JPEG with FF D8 FF).

**Q94: How does the app handle database connection failures?**
A: SQLAlchemy raises OperationalError → caught by error handlers → 500 response.

**Q95: Can the app run without an internet connection?**
A: Partially — upload, preprocessing, and quiz review work offline. AI features (generation, Study Buddy, Exam Predictor) require internet for Groq API.

**Q96: What would you add if you had more time?**
A: Vector embeddings for retrieval, conversation memory for Study Buddy, cross-validation for ML model, deployment to cloud, mobile app.

**Q97: How does the project handle scalability?**
A: Currently designed for single-user/small-group use. Scaling would require database connection pooling, caching, async task queue.

**Q98: What is the most technically challenging feature?**
A: The Smart Exam Predictor — combines Groq AI, TF-IDF, cosine similarity, Jaccard analysis, and PDF generation in a single pipeline.

**Q99: What is the most user-visible feature?**
A: The AI Study Buddy — users immediately understand the chat interface and can test it with their own content.

**Q100: What makes this project unique?**
A: Combining quiz generation, exam prediction, mistake analysis, and AI study assistance in a single platform with multilingual support and OCR for scanned documents.

---

## SECTION 12 — Weaknesses & How to Answer

### Weakness 1: Small ML Dataset (67 samples)
**How to answer:** "We were aware of this limitation. The dataset was manually created to demonstrate the ML pipeline concept. We prioritized having a working end-to-end system over a larger dataset. With more time, we would expand to 500+ samples using semi-automated labeling. The current 57% accuracy is a baseline that validates the approach — topic importance classification is inherently challenging even for humans."

### Weakness 2: No Cross-Validation
**How to answer:** "Cross-validation was excluded due to the small dataset size — with only 67 samples, each fold would have too few examples per class. For production, we would implement 5-fold cross-validation after expanding the dataset."

### Weakness 3: Rule-Based Mistake Classifier (Not AI)
**How to answer:** "The mistake classifier uses rule-based heuristics by design. This makes it deterministic, explainable, and zero-cost. An AI-based approach would require labeled mistake data and could be integrated as an enhancement."

### Weakness 4: No Vector Embeddings for Study Buddy
**How to answer:** "We chose keyword overlap retrieval for simplicity and speed. It's adequate for lecture notes where key terms repeat frequently. For production, we would integrate sentence-transformer embeddings with a vector database like Chroma."

### Weakness 5: No Conversation Memory
**How to answer:** "The Study Buddy treats each question independently. This simplifies the architecture. Adding memory would require conversation context management, which we identified as a future enhancement."

### Weakness 6: Single Groq API Dependency
**How to answer:** "All AI features depend on Groq API availability. We implemented comprehensive error handling, and the OpenAI-compatible design makes switching providers straightforward."

### Weakness 7: Synchronous API Calls (120s Timeout)
**How to answer:** "AI generation blocks the request thread. For production, we would implement async task queues (Celery) to avoid blocking."

### Weakness 8: JSON Storage in Database
**How to answer:** "MCQs, answers, and weak areas are stored as JSON strings. This sacrifices query-ability for simplicity. For production analytics, these would be normalized into separate tables."

### Weakness 9: No Alembic Migrations
**How to answer:** "We used a custom migration script instead of Flask-Migrate/Alembic. This works for the current scale but would be replaced with proper migrations for production."

### Weakness 10: Estimated Study Hours
**How to answer:** "Study hours are estimated (0.5h per upload, 0.25h per quiz) rather than tracked. This is labeled as an estimate in the dashboard. Actual time tracking would require a timer feature."

---

## SECTION 13 — Presentation Tips

### What to Demonstrate First
1. **Landing page** — Show the professional UI first
2. **Upload a document** — Demonstrate file upload + processing (5 seconds)
3. **Generate AI content** — Click generate, show summary + MCQs
4. **Take a quiz** — Show the interactive quiz interface (most visually impressive)
5. **View Analytics** — Show the Readiness Score gauge
6. **Study Buddy** — Ask a question about the uploaded notes
7. **Exam Predictor** — Upload lecture + past paper, generate Guess Paper

### Features That Impress Judges Most
1. **OCR Pipeline** — "It automatically detects scanned PDFs and runs OCR"
2. **Adaptive Quiz Mode** — "Questions get harder when you answer correctly"
3. **Smart Exam Predictor** — "AI predicts exam topics from your past papers"
4. **Professional PDF Download** — "Generates a formatted Guess Paper PDF"
5. **Multilingual Support** — "Switch between English, Urdu, and Roman Urdu"
6. **Mistake Classification** — "Tells you if mistakes are conceptual, careless, or guessing"

### Technical Terms to Mention
- **RAG** (Retrieval-Augmented Generation) — for Study Buddy
- **TF-IDF** + **Cosine Similarity** — for Exam Predictor
- **Jaccard Similarity** — for repeated question detection
- **Logistic Regression** — for ML classifier
- **Lazy Loading** — for model artifacts
- **Application Factory** — Flask architectural pattern
- **Blueprint** — Flask modular routing
- **CSRF Protection** — security
- **Jinja2 Template Inheritance** — for UI
- **OpenCV Preprocessing** — grayscale, denoise, deskew, threshold

### Mistakes to Avoid
1. **Don't say "I don't know"** — Say "That's an area for future enhancement"
2. **Don't claim features that don't exist** — "The project doesn't use deep learning"
3. **Don't bad-mouth your own work** — Frame limitations as "designed choices" or "future improvements"
4. **Don't get stuck on accuracy** — If asked about 57%, immediately discuss how to improve it
5. **Don't ignore security questions** — Be ready to discuss CSRF, password hashing, file validation
6. **Don't be vague about technologies** — Know exact library versions and why you chose them

### Sample Opening Statement
"ExamMate AI is an AI-powered educational platform that helps students prepare for exams more efficiently. Students upload their lecture notes — whether digital PDFs or scanned documents — and the system automatically extracts text using OCR, generates quizzes and summaries using Groq's LLM, provides a Study Buddy chatbot for questions, and even predicts exam patterns from past papers. The entire system is built with Python Flask, uses MySQL for storage, and integrates machine learning for topic importance classification."

### Sample Closing Statement
"In summary, ExamMate AI transforms passive study materials into an interactive learning experience. It combines OCR document processing, AI content generation, adaptive quiz systems, RAG-based study assistance, and data-driven exam prediction into a single, cohesive platform. The modular Flask architecture ensures maintainability, and the API-driven AI integration allows for future provider flexibility. This project demonstrates practical applications of natural language processing, machine learning, and web development in the educational domain."