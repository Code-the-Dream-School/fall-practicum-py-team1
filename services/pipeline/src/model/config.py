from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

PROJECT_ROOT = next(
    (
        parent
        for parent in BASE_DIR.parents
        if (parent / "README.md").is_file()
    ),
    None,
)
MODELS_DIR = PROJECT_ROOT / "services/pipeline/src/model"
METADATA_FILE = MODELS_DIR / "metadata.json"
