# SwachhaSetu ML workspace

Isolated from FastAPI (`backend/.venv`). Stage 5 vision data preparation only.

```text
python3 -m venv ml/.venv
ml/.venv/bin/pip install -r ml/requirements.txt
ml/.venv/bin/python ml/scripts/verify_environment.py
ml/.venv/bin/python ml/scripts/license_audit.py
ml/.venv/bin/python ml/scripts/download_images.py
ml/.venv/bin/python ml/scripts/prepare_dataset.py
```

Do not install Ultralytics unless AGPL is accepted in the decision log. Do not train until Stage 5.3 is approved.
