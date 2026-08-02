"""Download NLTK resources needed by ExamMate AI."""
import nltk
import ssl

try:
    _create_unverified_https_context = ssl._create_unverified_context
except AttributeError:
    pass
else:
    ssl._create_default_https_context = _create_unverified_https_context

print(f"NLTK version: {nltk.__version__}")

resources = [
    ("tokenizers/punkt", "punkt"),
    ("corpora/stopwords", "stopwords"),
]

for resource_path, resource_id in resources:
    try:
        nltk.data.find(resource_path)
        print(f"  ✓ {resource_id} already downloaded")
    except LookupError:
        print(f"  → Downloading {resource_id}...")
        nltk.download(resource_id, quiet=False)
        # Verify
        try:
            nltk.data.find(resource_path)
            print(f"  ✓ {resource_id} downloaded successfully")
        except LookupError:
            print(f"  ✗ {resource_id} download failed")