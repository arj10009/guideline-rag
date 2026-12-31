"""Which guidelines are searchable, and how the app is configured."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
PDF_DIR = ROOT / "data" / "pdfs"
INDEX_DIR = ROOT / "data" / "index"

load_dotenv(ROOT / ".env")

ANSWER_MODEL = os.getenv("ANSWER_MODEL", "gpt-6.2-sol")
EMBED_MODEL = "text-embedding-3-small"
EMBED_DIMS = 512

# USD per million tokens (input, cached input, output), from OpenAI's pricing page, December 2026.
# Only used to show an estimated cost under each answer.
PRICES = {
    "gpt-6.3-astra": (8.00, 0.40, 40.00),
    "gpt-6.2-sol": (2.00, 0.10, 10.00),
    "gpt-6.1-terra": (1.00, 0.05, 5.00),
    "gpt-6-luna": (0.10, 0.01, 0.50),
}

_VA = "https://www.healthquality.va.gov"
_VAH = _VA + "/HEALTHQUALITY"

# sha256 pins the exact edition, so highlights can never drift onto a changed document.
GUIDELINES = {
    "diabetes": {
        "short": "Type 2 diabetes",
        "title": "Management of Type 2 Diabetes Mellitus",
        "date": "May 2023",
        "url": _VA + "/guidelines/CD/diabetes/VADoD-Diabetes-CPG_Final_508.pdf",
        "sha256": "cc5f24ac1b38560d00a2e85e5361d4f741ea2b7be9f7df354c6104b385836a5d",
    },
    "ckd": {
        "short": "Kidney disease",
        "title": "Primary Care Management of Chronic Kidney Disease",
        "date": "April 2025",
        "url": _VAH + "/guidelines/CD/ckd/CKD-CPG_2025-Guideline_final_20250509.pdf",
        "sha256": "912be6f0e9c9b39ea53ca81c01a8042244111032e79ee9d3122c4a2c5f2340cf",
    },
    "lipids": {
        "short": "Lipids",
        "title": "Lipid Management for Cardiovascular Disease Risk Reduction",
        "date": "December 2025",
        "url": _VAH + "/guidelines/CD/lipids/Lipids-CPG_2025-Guideline_final_20260106.pdf",
        "sha256": "2cf05fab73dd52241d51624440597248d0fecc0d471a81eba02945f6bf0c585c",
    },
    "asthma": {
        "short": "Asthma",
        "title": "Primary Care Management of Asthma",
        "date": "March 2025",
        "url": _VAH + "/guidelines/CD/asthma/Asthma-CPG_2025-Guideline_final_20250528.pdf",
        "sha256": "f1f12280bf08350383dc7b3ff0b5cb08f8acc37a43f30339d064eaeb3d57d89a",
    },
    "copd": {
        "short": "COPD",
        "title": "Management of Chronic Obstructive Pulmonary Disease",
        "date": "September 2026",
        "url": _VAH + "/guidelines/CD/copd/COPD-CPG_2026-CPG_final_20261007.pdf",
        "sha256": "280bc71407185a2b7faf92b03d472c27813a06ae78c427988701c3397eec8b1e",
    },
}


def has_api_key() -> bool:
    return bool(os.getenv("OPENAI_API_KEY", "").strip())
