# ExamMate AI — Phase M0: V2 Architecture Analysis Report

> **Date:** 2026-07-22  
> **Status:** Complete analysis of existing ML architecture for V2 planning  
> **Purpose:** Identify all current ML components, assess reusability, and recommend V2 changes

---

## 1. Current ML Architecture

The existing system has **five semi-independent ML/analytics components**, none of which share a common ML infrastructure:

### 1.1 Topic Importance Classifier (`ml/`)
```
ml/
├── train.py             ← Training pipeline (NLTK → TF-IDF → Logistic Regression)
├── predict.py           ← Lazy-loaded cached prediction (single + batch)
├── predict_pattern.py   ← Keyword-based heuristic topic predictor
├── dataset.csv           ← 66 labeled training samples
├── nltk_data/           ← Downloaded NLTK resources
├── models/              ← joblib artifacts (model, vectorizer, encoder, metrics)
│   ├── importance_model.joblib
│   ├── tfidf_vectorizer.joblib
│   ├── label_encoder.joblib
│   └── evaluation_metrics.json
└── plots/               ← Confusion matrix PNG
```
- **Algorithm:** Logistic Regression on TF-IDF features (max 2000, ngram 1-2)
- **Classes:** High, Medium, Low (3-class classification)
- **Preprocessing:** NLTK (word_tokenize, stopwords, WordNetLemmatizer)
- **Training:** Subprocess via `routes/ml.py` `POST /ml/train`, blocks request up to 120s
- **Dataset size:** 66 samples — critically small

### 1.2 Topic Pattern Predictor (`ml/predict_pattern.py`)
- **Algorithm:** Rule-based keyword overlap + cosine similarity against 8 hardcoded category keyword sets
- **No trained model** — purely heuristic, uses TF-IDF vectorizer from importance classifier
- **8 categories:** Biology, Chemistry, Physics, Mathematics, History, Literature, Computer Science, Economics
- **Output:** Probability scores per category based on keyword match ratio

### 1.3 Mistake Classifier (`utils/mistake_classifier.py`)
- **Algorithm:** Rule-based heuristics (regex pattern matching + Jaccard word overlap)
- **3 categories:** Conceptual, Careless, Guessing
- **No ML model** — purely rule-based
- **Input:** `QuizResult.answers` JSON (student answers + correct answers)
- **Output:** Per-question classification + aggregate + advice text

### 1.4 Study Buddy Q&A (`utils/study_buddy.py`)
- **Algorithm:** Simple keyword overlap retrieval (bag-of-words intersection scoring)
- **Generation:** Groq API (`llama-3.3-70b-versatile`) with constrained prompt
- **No trained ML model** — uses token overlap for retrieval
- **Chunking:** 300-token chunks with 30-token overlap

### 1.5 Exam Predictor / Guess Paper (`utils/exam_predictor.py` + `utils/guess_paper_generator.py`)
- **Algorithm:** TF-IDF + cosine similarity between lecture notes and past paper questions
- **No trained model** — fresh TF-IDF vectorization per analysis
- **Output:** Topic probabilities, confidence scores, AI-generated suggested questions

---

## 2. Current Datasets

| Dataset | Location | Format | Size | Features | Labels |
|---------|----------|--------|------|----------|--------|
| Importance training | `ml/dataset.csv` | CSV (2 cols) | 66 rows | `text` (educational sentence) | `importance` (High/Medium/Low) |
| Quiz answers | `quiz_results` DB table | JSON in `answers` column | User-dependent | Questions, options, user_answer, correct_answer, is_correct | Implicit (wrong vs right) |
| Weak areas | `quiz_results` DB table | JSON in `weak_areas` column | User-dependent | Question text snippets | Implicit (frequency counted) |
| Generated MCQs | `generated_content` DB table | JSON in `mcqs` column | User-dependent | Questions, 4 options, answer, explanation, difficulty (sometimes) | None |
| Uploaded notes | `uploads` DB table | Text in `extracted_text`, `cleaned_text` | User-dependent | Raw educational content | None |
| NLTK data | `ml/nltk_data/` | punkt, stopwords, wordnet | ~15MB | N/A | N/A |

### Key Observations
- **Training dataset is critically small:** 66 rows for a 3-class classifier → unreliable for production
- **No validation set** — only 80/20 train/test split
- **No real-world data** — dataset is manually written, not from actual users
- **No difficulty labels** — MCQs have no validated difficulty metric
- **No student performance history stored as features** — only aggregate scores

---

## 3. Current Training Pipeline

```
                    ┌──────────────────┐
                    │  ml/dataset.csv   │
                    │  (66 labeled rows)│
                    └────────┬─────────┘
                             │
                             ▼
              ┌──────────────────────────┐
              │  NLTK Preprocessing      │
              │  • Lowercase             │
              │  • Remove punctuation    │
              │  • Tokenize (word_token) │
              │  • Stopword removal      │
              │  • Lemmatization         │
              └──────────┬───────────────┘
                         │
                         ▼
              ┌──────────────────────────┐
              │  TF-IDF Vectorizer       │
              │  • max_features=2000     │
              │  • ngram_range=(1,2)     │
              │  • min_df=2              │
              │  • max_df=0.85           │
              └──────────┬───────────────┘
                         │
                         ▼
              ┌──────────────────────────┐
              │  Train/Test Split        │
              │  • 80/20 stratified      │
              │  • random_state=42       │
              └──────────┬───────────────┘
                         │
                         ▼
              ┌──────────────────────────┐
              │  Logistic Regression     │
              │  • C=1.0                 │
              │  • solver=lbfgs          │
              │  • max_iter=1000         │
              └──────────┬───────────────┘
                         │
            ┌────────────┼────────────┐
            ▼            ▼            ▼
     ┌──────────┐ ┌──────────┐ ┌──────────┐
     │ Model    │ │Vectorizer│ │Encoder   │
     │ .joblib  │ │ .joblib  │ │ .joblib  │
     └──────────┘ └──────────┘ └──────────┘
```

### Pipeline Issues
1. **No experiment tracking** — no versioning, no hyperparameter search logs
2. **No cross-validation** — single 80/20 split, high variance with 66 samples
3. **No feature importance analysis** — TF-IDF features are opaque
4. **No model registry** — overwrites artifacts on each training run
5. **Subprocess training** — `subprocess.run()` from web route blocks request thread
6. **No training lock** — multiple concurrent requests could cause race conditions
7. **No automated retraining** — requires manual trigger via dashboard

---

## 4. Existing ML Models

| Model | Type | Features | Output | Location |
|-------|------|----------|--------|----------|
| **Importance Classifier** | Logistic Regression (sklearn) | TF-IDF vectors (2000 dim) | High/Medium/Low + probabilities | `ml/models/importance_model.joblib` |
| **Topic Pattern Predictor** | Heuristic (keyword overlap) | Token presence in 8 categories | 8 probability scores | `ml/predict_pattern.py` (inline) |
| **Mistake Classifier** | Rule-based (regex + Jaccard) | Student answer vs correct answer | Conceptual/Careless/Guessing | `utils/mistake_classifier.py` (inline) |
| **Study Buddy Retriever** | Keyword overlap scoring | Token intersection | Top-k chunk indices | `utils/study_buddy.py` (inline) |
| **Exam Predictor** | TF-IDF + cosine similarity | TF-IDF vectors (1000 dim) | Similarity scores | `utils/exam_predictor.py` (inline) |

**None of these are deep learning models.** All are traditional ML or heuristics.

---

## 5. Existing Quiz Data Available

### 5.1 Database Schema (Quiz-Related)

#### `quiz_results` Table
| Column | Type | Use for ML |
|--------|------|------------|
| `id` | Integer | Primary key |
| `user_id` | Integer FK | User identification |
| `content_id` | Integer FK | Links to generated MCQs |
| `topic` | String | Quiz topic label |
| `score` | Integer | Correct answers count |
| `total_questions` | Integer | Total questions count |
| `answers` | Text (JSON) | **Primary ML data** — array of `{question, options, user_answer, correct_answer, is_correct, explanation}` |
| `weak_areas` | Text (JSON) | Question snippets user got wrong |
| `time_taken` | Integer | Seconds spent on quiz |
| `attempted_at` | DateTime | Timestamp |

#### `generated_content` Table
| Column | Type | Use for ML |
|--------|------|------------|
| `id` | Integer | Primary key |
| `upload_id` | Integer FK | Links to source notes |
| `summary` | Text | AI-generated summary |
| `mcqs` | Text (JSON) | **Questions themselves** — `{question, options, answer, explanation, difficulty?}` |
| `created_at` | DateTime | Timestamp |

#### `uploads` Table
| Column | Type | Use for ML |
|--------|------|------------|
| `id` | Integer | Primary key |
| `user_id` | Integer FK | User identification |
| `file_name` | String | Source filename |
| `extracted_text` | Text | Raw OCR/text extraction |
| `cleaned_text` | Text | Preprocessed text |
| `upload_date` | DateTime | Timestamp |

### 5.2 Quiz Data Characteristics
- **Structure:** MCQs with 4 options (A/B/C/D), short answer via AI grading
- **Scoring:** Exact match (MCQ), AI-graded (short answer via Groq)
- **Quiz modes:** Standard (timed), Practice (untimed, instant feedback), Exam (strict), Adaptive (difficulty-based reordering)
- **Weak areas:** Extracted from question text (first 100 chars) — not normalized topics
- **Pass threshold:** 50%
- **Difficulty labeling:** Optional field in MCQ JSON — not consistently present

---

## 6. Which Data Can Be Reused for New ML Models

### High Reusability

| Data Source | ML Use Case | Reason |
|-------------|-------------|--------|
| `quiz_results.answers` (JSON) | Question difficulty prediction, student knowledge tracing, answer pattern analysis | Contains student responses + correct answers + question text. Each wrong answer is a training signal. |
| `quiz_results.score` + `total_questions` | Performance prediction, exam readiness scoring | Simple numerical features for regression/classification |
| `quiz_results.time_taken` | Time management model, question time estimation | Per-quiz timing data |
| `quiz_results.weak_areas` (JSON) | Topic clustering, concept gap identification | Text snippets of misunderstood content |
| `generated_content.mcqs` (JSON) | Question quality assessment, difficulty calibration | The questions themselves with answer/explanation |
| `uploads.cleaned_text` | Content embedding, topic modeling, similarity search | Clean educational text from user notes |
| `generated_content.summary` | Text summarization evaluation, content quality | AI-generated summaries |

### Medium Reusability

| Data Source | ML Use Case | Limitations |
|-------------|-------------|-------------|
| `ml/dataset.csv` | Transfer learning seed | Only 66 rows, manually written, may not reflect real user data |
| User demographics (language preference) | Personalization features | Only 1 field (`preferred_language`) |
| `quiz_results.attempted_at` | Study time pattern analysis, scheduling | Only timestamp — no study session boundaries |

### Low Reusability

| Data Source | Reason |
|-------------|--------|
| OCR/PDF extraction artifacts | Raw text with noise — cleaned_text is preferred |
| Existing joblib model artifacts | Will be replaced by V2 models |
| NLTK data | Can be replaced by more modern tokenization (spaCy, transformers) |

---

## 7. Recommended Database Changes

### 7.1 New Tables

#### `question_difficulty` — Calibrated question difficulty
```sql
CREATE TABLE question_difficulty (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content_id INTEGER NOT NULL REFERENCES generated_content(id),
    question_index INTEGER NOT NULL,       -- index in mcqs JSON array
    question_text TEXT NOT NULL,
    difficulty_score REAL DEFAULT 0.5,       -- 0.0 (easiest) to 1.0 (hardest)
    discrimination REAL DEFAULT 0.0,         -- item discrimination index
    guess_probability REAL DEFAULT 0.25,     -- probability of guessing correctly
    times_answered INTEGER DEFAULT 0,        -- how many times this question was answered
    times_correct INTEGER DEFAULT 0,         -- how many times answered correctly
    last_calibrated DATETIME,
    UNIQUE(content_id, question_index)
);
```

#### `student_knowledge_state` — Per-student knowledge state
```sql
CREATE TABLE student_knowledge_state (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    topic TEXT NOT NULL,
    mastery_level REAL DEFAULT 0.0,           -- 0.0 to 1.0
    confidence REAL DEFAULT 0.0,              -- confidence in mastery estimate
    last_updated DATETIME,
    total_attempts INTEGER DEFAULT 0,
    correct_attempts INTEGER DEFAULT 0,
    UNIQUE(user_id, topic)
);
```

#### `study_sessions` — Session-level tracking
```sql
CREATE TABLE study_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    start_time DATETIME NOT NULL,
    end_time DATETIME,
    session_type TEXT,                        -- 'quiz', 'review', 'study_buddy'
    content_id INTEGER REFERENCES generated_content(id),
    quiz_result_id INTEGER REFERENCES quiz_results(id),
    items_studied INTEGER DEFAULT 0,
    items_correct INTEGER DEFAULT 0
);
```

#### `learning_paths` — Personalized learning paths
```sql
CREATE TABLE learning_paths (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    name TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT DEFAULT 'active',              -- 'active', 'completed', 'paused'
    progress REAL DEFAULT 0.0
);

CREATE TABLE learning_path_steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path_id INTEGER NOT NULL REFERENCES learning_paths(id),
    step_order INTEGER NOT NULL,
    topic TEXT NOT NULL,
    recommended_action TEXT,                   -- 'review', 'quiz', 'study_buddy'
    difficulty_target TEXT,
    completed BOOLEAN DEFAULT FALSE,
    completed_at DATETIME
);
```

### 7.2 New Columns for Existing Tables

#### `quiz_results` additions
| Column | Type | Purpose |
|--------|------|---------|
| `question_times` | Text (JSON) | Per-question time spent (array of seconds) |
| `conceptual_score` | Integer | Score on conceptual questions |
| `procedural_score` | Integer | Score on procedural/calculation questions |
| `estimated_ability` | REAL | IRT-based ability estimate (theta) |

#### `generated_content` additions
| Column | Type | Purpose |
|--------|------|---------|
| `avg_difficulty` | REAL | Average difficulty of MCQs in this set |
| `topic_tags` | Text (JSON) | AI-extracted topic tags for this content |
| `question_types` | Text (JSON) | Classification of each question type |

#### `uploads` additions
| Column | Type | Purpose |
|--------|------|---------|
| `topic_vector` | BLOB | Pre-computed embedding vector for similarity search |
| `word_count` | Integer | Total word count |
| `estimated_reading_time` | Integer | Estimated minutes to read |
| `language_detected` | String | Auto-detected language |

### 7.3 Migration Strategy
- Add new `ALTER TABLE` statements to `utils/migrate.py` for existing table changes
- New tables will be auto-created by `db.create_all()` when models are imported
- Use `db.session.execute()` with existence checks (same pattern as current migrations)
- No Alembic required — maintain current migration approach

---

## 8. Recommended Folder Structure (V2)

```
project/
├── ml/                              # ← Refactored ML module
│   ├── __init__.py
│   ├── base.py                      # Base model class, shared utilities
│   ├── config.py                    # ML-specific configuration
│   │
│   ├── models/                      # Trained model artifacts
│   │   ├── importance/              # One directory per model
│   │   ├── difficulty/
│   │   ├── knowledge_tracing/
│   │   └── embeddings/
│   │
│   ├── datasets/                    # Training/evaluation datasets
│   │   ├── importance_dataset.csv
│   │   ├── difficulty_dataset.csv
│   │   └── synthetic/               # Augmented/generated training data
│   │
│   ├── training/                    # Training pipelines
│   │   ├── train_importance.py
│   │   ├── train_difficulty.py
│   │   ├── train_knowledge_tracing.py
│   │   └── train_embeddings.py
│   │
│   ├── prediction/                  # Prediction modules
│   │   ├── predict_importance.py
│   │   ├── predict_difficulty.py
│   │   ├── predict_knowledge.py
│   │   └── predict_embeddings.py
│   │
│   ├── features/                    # Feature engineering
│   │   ├── __init__.py
│   │   ├── text_features.py         # TF-IDF, embeddings
│   │   ├── quiz_features.py         # Answer pattern features
│   │   ├── temporal_features.py     # Time-based features
│   │   └── student_features.py      # Knowledge state features
│   │
│   ├── evaluation/                  # Evaluation scripts
│   │   ├── evaluate_importance.py
│   │   ├── evaluate_difficulty.py
│   │   └── cross_validate.py
│   │
│   ├── pipelines/                   # Scikit-learn Pipelines
│   │   ├── importance_pipeline.py
│   │   └── difficulty_pipeline.py
│   │
│   └── utils/                       # ML-specific utilities
│       ├── __init__.py
│       ├── serialization.py         # Model save/load with versioning
│       ├── preprocessing.py         # NLTK/SpaCy preprocessing
│       ├── metrics.py               # Custom evaluation metrics
│       └── calibration.py           # Probability calibration tools
│
├── models/                          # ← Database models (unchanged)
│   ├── __init__.py
│   ├── user.py
│   ├── upload.py
│   ├── generated.py
│   ├── quiz.py
│   └── V2_NEW:                      # New models will be added here
│       ├── difficulty.py
│       ├── knowledge_state.py
│       ├── study_session.py
│       └── learning_path.py
│
├── routes/                          # ← Routes updated for V2
│   ├── __init__.py
│   ├── auth.py
│   ├── dashboard.py
│   ├── upload.py
│   ├── gemini.py
│   ├── quiz.py
│   ├── ml.py                        # ← Updated: V2 ML endpoints
│   ├── analytics.py                 # ← Updated: V2 analytics
│   ├── study_buddy.py
│   └── exam_predictor.py
│
├── utils/                           # ← Utility modules
│   ├── __init__.py
│   ├── gemini_ai.py                 # Groq API wrapper (unchanged)
│   ├── study_buddy.py               # ← NEW: replace with embedding-based RAG
│   ├── mistake_classifier.py        # ← NEW: replace with ML-based classifier
│   ├── exam_predictor.py            # ← Minor updates
│   ├── text_preprocessing.py        # ← Updated: add spaCy support
│   ├── translator.py                # Unchanged
│   ├── file_handler.py              # Unchanged
│   ├── migrate.py
│   └── errors.py
│
├── tests/                           # ← NEW: test suite
│   ├── __init__.py
│   ├── test_ml/
│   │   ├── test_importance.py
│   │   ├── test_difficulty.py
│   │   └── test_knowledge_tracing.py
│   ├── test_analytics.py
│   ├── test_quiz.py
│   └── fixtures/
│
└── notebooks/                       # ← NEW: Jupyter notebooks for exploration
    ├── data_exploration.ipynb
    ├── difficulty_modeling.ipynb
    └── knowledge_tracing.ipynb
```

---

## 9. Files That Would Need Modification

### Core Configuration

| File | Changes Required | Priority |
|------|-----------------|----------|
| `config.py` | Add ML model paths, feature flags, embedding config | High |
| `requirements.txt` | Add: scikit-learn extras, sentence-transformers, spaCy, pandas, scipy | High |
| `.env.example` | Add: embedding model config, ML flags | Medium |

### Database Models

| File | Changes Required | Priority |
|------|-----------------|----------|
| `models/__init__.py` | Import new V2 models (difficulty, knowledge_state, study_session, learning_path) | High |
| `models/quiz.py` | Add: `question_times`, `conceptual_score`, `procedural_score`, `estimated_ability` columns | High |
| `models/generated.py` | Add: `avg_difficulty`, `topic_tags`, `question_types` columns | Medium |
| `models/upload.py` | Add: `topic_vector`, `word_count`, `estimated_reading_time` columns | Medium |
| **NEW:** `models/difficulty.py` | Create `QuestionDifficulty` model | High |
| **NEW:** `models/knowledge_state.py` | Create `StudentKnowledgeState` model | High |
| **NEW:** `models/study_session.py` | Create `StudySession` model | Medium |
| **NEW:** `models/learning_path.py` | Create `LearningPath` + `LearningPathStep` models | Medium |

### ML Module (Extensive Rewrite)

| File | Changes Required | Priority |
|------|-----------------|----------|
| `ml/predict.py` | Refactor to use new model registry pattern; keep backward compat | High |
| `ml/train.py` | Refactor to support multiple training pipelines; add cross-validation | High |
| `ml/predict_pattern.py` | Replace with ML-based topic classifier or keep as fallback | Low |
| `ml/dataset.csv` | Expand significantly (target 500+ samples) or replace with real data | High |
| **NEW:** `ml/base.py` | Create base model class with save/load/versioning | High |
| **NEW:** `ml/training/train_difficulty.py` | Create difficulty prediction training pipeline | High |
| **NEW:** `ml/training/train_knowledge_tracing.py` | Create knowledge tracing training pipeline | High |
| **NEW:** `ml/prediction/predict_difficulty.py` | Difficulty prediction module | High |
| **NEW:** `ml/prediction/predict_knowledge.py` | Knowledge state prediction | High |
| **NEW:** `ml/features/quiz_features.py` | Feature extraction from quiz data | High |
| **NEW:** `ml/pipelines/importance_pipeline.py` | Scikit-learn Pipeline for importance | Medium |
| **NEW:** `ml/pipelines/difficulty_pipeline.py` | Scikit-learn Pipeline for difficulty | Medium |
| **NEW:** `ml/evaluation/cross_validate.py` | Cross-validation utilities | Medium |

### Routes

| File | Changes Required | Priority |
|------|-----------------|----------|
| `routes/__init__.py` | Register any new blueprints | Medium |
| `routes/ml.py` | Add V2 endpoints: difficulty prediction, knowledge state, adaptive learning | High |
| `routes/quiz.py` | Integrate difficulty-based question selection; store per-question timings | High |
| `routes/analytics.py` | Add V2 analytics: knowledge state visualization, growth metrics, learning path tracking | High |
| `routes/study_buddy.py` | Update to use embedding-based retrieval | Medium |
| `routes/dashboard.py` | Add V2 widgets: knowledge map, recommended next topics | Medium |

### Utilities

| File | Changes Required | Priority |
|------|-----------------|----------|
| `utils/gemini_ai.py` | Add: difficulty estimation during MCQ generation; question type tagging | Medium |
| `utils/study_buddy.py` | Complete rewrite: embed chunk → FAISS/vector store → semantic retrieval → Groq generation | High |
| `utils/mistake_classifier.py` | Option 1: Replace with ML classifier. Option 2: Enhance heuristics with pattern library | Medium |
| `utils/text_preprocessing.py` | Add spaCy integration for NER, POS tagging, dependency parsing | Medium |
| `utils/migrate.py` | Add migrations for new columns on existing tables | High |

### Templates

| File | Changes Required | Priority |
|------|-----------------|----------|
| `templates/ml_dashboard.html` | Redesign for V2: knowledge state visualization, model metrics, training controls | High |
| `templates/quiz.html` | Add: per-question timing tracking, difficulty display, adaptive mode enhancements | High |
| `templates/analytics.html` | Add: knowledge map, difficulty breakdown, learning path visualization | High |
| `templates/dashboard.html` | Add: recommended next steps, knowledge state summary, study efficiency | Medium |
| `templates/study_buddy.html` | Update to show confidence scores, source relevance indicators | Low |

### New Files Required

| File | Purpose | Priority |
|------|---------|----------|
| `ml/base.py` | Base model class with serialization, versioning, metrics logging | High |
| `ml/config.py` | ML-specific configuration (model paths, hyperparameters) | High |
| `ml/training/train_difficulty.py` | Difficulty model training pipeline | High |
| `ml/training/train_knowledge_tracing.py` | Knowledge tracing (e.g., BKT or DKT) training | High |
| `ml/prediction/predict_difficulty.py` | Question difficulty prediction | High |
| `ml/prediction/predict_knowledge.py` | Student knowledge state estimation | High |
| `ml/features/quiz_features.py` | Feature engineering from quiz data | High |
| `ml/evaluation/cross_validate.py` | Cross-validation, hyperparameter search | Medium |
| `ml/utils/serialization.py` | Model version management, registry | High |
| `models/difficulty.py` | QuestionDifficulty DB model | High |
| `models/knowledge_state.py` | StudentKnowledgeState DB model | High |
| `models/study_session.py` | StudySession DB model | Medium |
| `models/learning_path.py` | LearningPath + steps DB models | Medium |
| `tests/test_ml/test_importance.py` | Unit tests for importance model | Medium |
| `tests/test_ml/test_difficulty.py` | Unit tests for difficulty model | Medium |
| `notebooks/data_exploration.ipynb` | Exploratory data analysis | Medium |

---

## Appendix: Architecture Diagram (Current V1)

```
┌─────────────────────────────────────────────────────────────────────┐
│                        ExamMate AI V1                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────┐    ┌──────────────┐    ┌───────────────────────────┐  │
│  │ Uploads  │───▶│ Text         │───▶│ Groq API                  │  │
│  │ (PDF/TXT)│    │ Preprocessing│    │ (llama-3.3-70b)           │  │
│  └──────────┘    └──────────────┘    │ • Summary                 │  │
│                                       │ • MCQs                    │  │
│  ┌──────────┐                         │ • Questions               │  │
│  │ Quiz     │◀────────────────────────│ • Explanations            │  │
│  │ System   │                         └───────────────────────────┘  │
│  │ • MCQ    │                                                        │
│  │ • Timed  │    ┌──────────────────┐    ┌───────────────────────┐  │
│  │ • Graded │───▶│ QuizResult DB    │───▶│ Analytics Engine      │  │
│  └──────────┘    └──────────────────┘    │ • Readiness Score     │  │
│                                           │ • Trend Analysis      │  │
│  ┌──────────┐    ┌──────────────────┐    │ • Recommendations     │  │
│  │ Study    │───▶│ Keyword Overlap  │───▶│ Mistake Classifier    │  │
│  │ Buddy    │    │ Retrieval (RAG)  │    │ (Rule-based)          │  │
│  └──────────┘    └──────────────────┘    └───────────────────────┘  │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  ML Module (ml/)                                              │   │
│  │  ┌─────────┐    ┌───────────────┐    ┌──────────────────┐    │   │
│  │  │dataset  │───▶│ NLTK → TF-IDF │───▶│ Logistic Reg.    │    │   │
│  │  │.csv (66)│    │ → Train       │    │ → Importance     │    │   │
│  │  └─────────┘    └───────────────┘    │ (H/M/L)          │    │   │
│  │                                      └──────────────────┘    │   │
│  │  ┌──────────────────────────────────────────────────────┐    │   │
│  │  │ predict_pattern.py (Keyword heuristic, 8 categories) │    │   │
│  │  └──────────────────────────────────────────────────────┘    │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  Exam Predictor (utils/exam_predictor.py)                     │   │
│  │  TF-IDF + Cosine Similarity + AI Question Generation         │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘

DATA FLOW:
  Upload → Preprocess → Groq AI → Store (GeneratedContent)
                                     ↓
  User → Quiz (GeneratedContent.mcqs) → Grade → Store (QuizResult)
                                                    ↓
  Analytics: QuizResult → Stats → Recommendations
  ML: QuizResult → Mistake Classifier (rule-based)
  ML: Upload text → Importance Predictor (TF-IDF + LR)
  ML: Upload text → Topic Pattern (keyword heuristic)
  Study Buddy: Upload chunks → Keyword retrieval → Groq Q&A
  Exam Predictor: Lectures + Past Papers → TF-IDF → Cosine Sim → AI Questions
```

---

**End of Phase M0 Analysis Report. Awaiting approval before proceeding to Phase M1 (Implementation).**