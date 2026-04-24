# TUI (Textual) Build Recipe

## Step 1: Scaffold
```bash
cp -r ~/builds/templates/tui/* ~/builds/<NAME>/
cd ~/builds/<NAME>
# Replace {{NAME}}, {{DESCRIPTION}}, {{CLASS_NAME}} in pyproject.toml, src/NAME/app.py, tests/test_app.py
```

## Step 2: Core Module
- Implement screens in `src/{{NAME}}/screens/`
- Keep widgets in `src/{{NAME}}/widgets/`
- Wire bindings and actions in `{{CLASS_NAME}}App`

## Step 3: Tests
- Use Textual's `Pilot` for integration tests
- Unit-test business logic outside the App class
- `pytest tests/` runs all tests
- Aim for 10+ tests

## Step 4: Build & Verify
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest tests/ -q
python3 -m queueussy.app  # smoke test
```

## Step 5: README + .gitignore
- Write README.md with `pip install`, `python -m` usage
- Ensure .gitignore ignores `__pycache__`, `.venv`
