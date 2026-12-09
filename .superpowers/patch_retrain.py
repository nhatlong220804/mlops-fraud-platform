from pathlib import Path

p = Path("scripts/retrain.py")
s = p.read_text(encoding="utf-8")

s = s.replace(
    '''    result = subprocess.run(
        [sys.executable, "scripts/train_artifact.py"],''',
    '''    python = MODEL_REPO / ".venv" / "Scripts" / "python.exe"
    interpreter = str(python) if python.exists() else sys.executable
    result = subprocess.run(
        [interpreter, "scripts/train_artifact.py"],''',
)

s = s.replace(
    '''        lines.append(
            f"| {metric} | {value:.4f} | {previous:.4f} |"
            if previous is not None
            else f"| {metric} | {value:.4f} | - |"
        )''',
    '''        left = f"{value:.4f}"
        right = f"{previous:.4f}" if previous is not None else "-"
        lines.append(f"| {metric} | {left} | {right} |")''',
)

p.write_text(s, encoding="utf-8")
print("patched retrain")
