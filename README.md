# Merge Builder Backend

## Setup

1. Create virtual environment and install dependencies:
```bash
python -m venv venv
source venv/bin/activate   # or venv\Scripts\activate on Windows
pip install -r requirements.txt
```

2. Run backend:
```bash
uvicorn main:app --reload --port 8000
```

3. Make sure [Ollama](https://ollama.ai) is installed and running locally:
```bash
ollama pull sqlcoder
ollama run sqlcoder
```

The backend will call Ollama at `http://localhost:11434` by default.
