

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, List
import json
import os
import requests

app = FastAPI()

SCHEMA_FILE = "schemas.json"
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL = "llama3"  # using your Ollama model

# Initialize schema store if not exists
if not os.path.exists(SCHEMA_FILE):
    with open(SCHEMA_FILE, "w") as f:
        json.dump({}, f)

# -------------------------
# Models
# -------------------------
class TableDefinition(BaseModel):
    name: str
    columns: Dict[str, str]

class MergeRequest(BaseModel):
    db_type: str
    sources: List[str]
    fact: str
    mappings: Dict[str, str]
    match_keys: List[str]

# -------------------------
# Helpers
# -------------------------
def load_schemas():
    with open(SCHEMA_FILE, "r") as f:
        return json.load(f)

def save_schemas(schemas):
    with open(SCHEMA_FILE, "w") as f:
        json.dump(schemas, f, indent=2)

def build_prompt(req: MergeRequest, schemas: dict) -> str:
    """Builds the natural language prompt for the LLM based on schemas and user mappings."""
    source_defs = "\n".join(
        [f"{t}({', '.join([f'{c} {typ}' for c, typ in schemas[t]['columns'].items()])})"
         for t in req.sources]
    )
    fact_def = f"{req.fact}({', '.join([f'{c} {typ}' for c, typ in schemas[req.fact]['columns'].items()])})"
    mapping_defs = "\n".join([f"{fact_col} = {expr}" for fact_col, expr in req.mappings.items()])
    match_keys = ", ".join(req.match_keys)

    return f"""
You are a SQL assistant.

Database dialect: {req.db_type}

Source tables:
{source_defs}

Target (fact) table:
{fact_def}

Column mappings (user-provided):
{mapping_defs}

Match key(s): {match_keys}

Task:
- Write a MERGE (upsert) SQL statement.
- Use the provided match keys for joining source to fact table.
- If a match exists in fact → update mapped columns.
- If no match → insert a new row.
- Only output SQL (no explanations).
"""

def call_ollama(prompt: str) -> str:
    """Calls Ollama locally to generate SQL from prompt."""
    try:
        response = requests.post(
            OLLAMA_URL,
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False}
        )
        response.raise_for_status()
        data = response.json()
        return data.get("response", "").strip()
    except Exception as e:
        raise HTTPException(500, f"Ollama error: {str(e)}")

# -------------------------
# Endpoints
# -------------------------
@app.get("/schemas")
def get_schemas():
    return load_schemas()

@app.post("/schemas")
def add_schema(table: TableDefinition):
    schemas = load_schemas()
    schemas[table.name] = {"columns": table.columns}
    save_schemas(schemas)
    return {"message": f"Table {table.name} added."}

@app.post("/generate-merge")
def generate_merge(req: MergeRequest):
    schemas = load_schemas()
    for t in req.sources + [req.fact]:
        if t not in schemas:
            raise HTTPException(400, f"Table {t} not found in schemas.json")

    prompt = build_prompt(req, schemas)
    sql = call_ollama(prompt)
    return {"prompt": prompt, "sql": sql}
