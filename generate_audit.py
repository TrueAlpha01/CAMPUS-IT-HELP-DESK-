import os
import re
import sys
import json
import shutil
import zipfile
import hashlib
import platform
import subprocess
from pathlib import Path
from datetime import datetime

ROOT = Path.cwd().resolve()
STAMP = datetime.now().strftime("%Y%m%d-%H%M%S")
OUTPUT = ROOT.parent / f"campus-it-helpdesk-audit-{STAMP}.zip"
TEMP = ROOT.parent / f"campus-it-helpdesk-audit-{STAMP}"

EXCLUDED_DIRS = {
    "rasa-env", ".venv", "venv", ".git", "__pycache__",
    ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".rasa", "node_modules", ".idea", ".vscode"
}

EXCLUDED_EXTENSIONS = {
    ".pyc", ".pyo", ".so", ".dll", ".exe",
    ".tar", ".gz"
}

EXCLUDED_FILES = {
    ".env", ".env.local", ".env.production",
    "id_rsa", "id_ed25519"
}

SENSITIVE_PATTERN = re.compile(
    r'(?im)^(\s*(?:password|passwd|secret|api[_-]?key|'
    r'access[_-]?token|refresh[_-]?token|client[_-]?secret|'
    r'authorization)\s*[:=]\s*).+$'
)

def run_command(command):
    try:
        result = subprocess.run(
            command, capture_output=True, text=True,
            timeout=30, cwd=ROOT
        )
        return (result.stdout + result.stderr).strip()
    except Exception as exc:
        return f"Unavailable: {exc}"

def sanitize(content):
    content = SENSITIVE_PATTERN.sub(
        r'\1[REDACTED]', content
    )
    content = re.sub(
        r'(?i)(Bearer\s+)[A-Za-z0-9._~-]+',
        r'\1[REDACTED]', content
    )
    return content

def write_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", errors="replace")

def collect_files():
    copied = []
    skipped = []

    for current, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(
            d for d in dirs
            if d not in EXCLUDED_DIRS
        )

        current_path = Path(current)

        for filename in sorted(files):
            source = current_path / filename
            relative = source.relative_to(ROOT)

            if filename in EXCLUDED_FILES:
                skipped.append(str(relative))
                continue

            if source.suffix.lower() in EXCLUDED_EXTENSIONS:
                skipped.append(str(relative))
                continue

            if source == OUTPUT or source == TEMP:
                continue

            if filename.endswith(".zip"):
                skipped.append(str(relative))
                continue

            try:
                if source.stat().st_size > 20 * 1024 * 1024:
                    skipped.append(
                        f"{relative} (over 20 MB)"
                    )
                    continue

                destination = TEMP / "project" / relative
                destination.parent.mkdir(
                    parents=True, exist_ok=True
                )

                if source.suffix.lower() in {
                    ".yml", ".yaml", ".json", ".txt",
                    ".md", ".py", ".js", ".html",
                    ".css", ".log", ".ini", ".cfg",
                    ".sh", ".toml"
                }:
                    content = source.read_text(
                        encoding="utf-8", errors="replace"
                    )
                    write_text(destination, sanitize(content))
                else:
                    shutil.copy2(source, destination)

                copied.append(str(relative))

            except Exception as exc:
                skipped.append(f"{relative} (error: {exc})")

    return copied, skipped

def generate_report(copied, skipped):
    report = []
    report.append("CAMPUS IT HELPDESK - PROJECT AUDIT")
    report.append("=" * 65)
    report.append(f"Generated: {datetime.now().isoformat()}")
    report.append(f"Project: {ROOT}")
    report.append(f"Operating system: {platform.platform()}")
    report.append(f"Python: {sys.version}")
    report.append("")

    report.append("1. INSTALLED VERSIONS")
    report.append("-" * 65)
    report.append(run_command(["python", "--version"]))
    report.append(run_command(["rasa", "--version"]))
    report.append("")

    report.append("2. PROJECT STRUCTURE")
    report.append("-" * 65)
    report.extend(copied)
    report.append("")

    report.append("3. NLU AUDIT")
    report.append("-" * 65)

    nlu_file = ROOT / "data/nlu.yml"

    if nlu_file.exists():
        try:
            import yaml
            data = yaml.safe_load(
                nlu_file.read_text(encoding="utf-8")
            ) or {}

            intents = data.get("nlu", [])
            total = 0

            for item in intents:
                if "intent" in item:
                    examples = item.get("examples", "")
                    count = len([
                        line for line in examples.splitlines()
                        if line.strip().startswith("- ")
                    ])
                    total += count
                    report.append(
                        f"{item['intent']}: {count} examples"
                    )

            report.append(f"Total intents: {len(intents)}")
            report.append(f"Total examples: {total}")

        except Exception as exc:
            report.append(f"NLU parsing error: {exc}")
    else:
        report.append("data/nlu.yml not found")

    report.append("")
    report.append("4. KNOWLEDGE BASE AUDIT")
    report.append("-" * 65)

    kb_file = ROOT / "data/knowledge_base.json"

    if kb_file.exists():
        try:
            kb = json.loads(kb_file.read_text(encoding="utf-8"))
            articles = (
                kb if isinstance(kb, list)
                else kb.get("articles", [])
            )
            report.append(f"Total articles: {len(articles)}")

            for article in articles:
                report.append(
                    f"Article: {article.get('id', 'N/A')} | "
                    f"{article.get('title', 'Untitled')} | "
                    f"Category: {article.get('category', 'N/A')} | "
                    f"Steps: {len(article.get('steps', []))}"
                )
        except Exception as exc:
            report.append(f"Knowledge base error: {exc}")

    report.append("")
    report.append("5. TEST FILES AND RESULTS")
    report.append("-" * 65)

    for item in [
        "tests/nlu_test.yml",
        "tests/test_actions.py",
        "tests/test_stories.yml",
        "results/intent_report.json",
        "results/story_report.json",
        "results/DIETClassifier_report.json",
        "results/TEDPolicy_report.json"
    ]:
        path = ROOT / item
        report.append(
            f"{item}: {'PRESENT' if path.exists() else 'MISSING'}"
        )

    report.append("")
    report.append("6. GIT STATUS")
    report.append("-" * 65)
    report.append(run_command(["git", "status", "--short"]))
    report.append("")

    report.append("7. DEPENDENCIES")
    report.append("-" * 65)
    report.append(run_command(["pip", "freeze"]))
    report.append("")

    report.append("8. EXCLUDED FILES")
    report.append("-" * 65)
    report.extend(skipped)
    report.append("")

    report.append("9. AUDIT NOTES")
    report.append("-" * 65)
    report.append(
        "This is a source and configuration audit snapshot."
    )
    report.append(
        "Model archives and virtual environments are excluded."
    )
    report.append(
        "Credentials and common secret fields are redacted."
    )
    report.append(
        "No claim of passing tests is made by this report."
    )

    write_text(
        TEMP / "AUDIT_REPORT.txt",
        "\n".join(report)
    )

def main():
    TEMP.mkdir(parents=True, exist_ok=True)

    print("Collecting project files...")
    copied, skipped = collect_files()

    print("Generating audit report...")
    generate_report(copied, skipped)

    print("Creating ZIP archive...")

    with zipfile.ZipFile(
        OUTPUT, "w", compression=zipfile.ZIP_DEFLATED,
        compresslevel=6
    ) as archive:
        for path in TEMP.rglob("*"):
            if path.is_file():
                archive.write(
                    path,
                    path.relative_to(TEMP.parent)
                )

    shutil.rmtree(TEMP, ignore_errors=True)

    print("\n" + "=" * 55)
    print("PROJECT AUDIT COMPLETED")
    print("=" * 55)
    print(f"Files included: {len(copied)}")
    print(f"Files excluded: {len(skipped)}")
    print(f"ZIP location: {OUTPUT}")
    print(f"ZIP size: {OUTPUT.stat().st_size / (1024*1024):.2f} MB")
    print("\nUpload this ZIP file in ChatGPT for review.")

if __name__ == "__main__":
    main()
