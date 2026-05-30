from fastapi import FastAPI
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware

import traceback
import contextlib
import io
import os
import json

from openai import OpenAI

app = FastAPI()

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

client = OpenAI(
    api_key=os.getenv("AIPIPE_TOKEN"),
    base_url="https://aipipe.org/openrouter/v1",
)

class CodeRequest(BaseModel):
    code: str

class CodeResponse(BaseModel):
    error: list[int]
    result: str


def execute_python_code(code: str):

    stdout_buffer = io.StringIO()
    stderr_buffer = io.StringIO()

    try:
        with contextlib.redirect_stdout(stdout_buffer):
            with contextlib.redirect_stderr(stderr_buffer):
                exec(code, {})

        output = stdout_buffer.getvalue()

        return {
            "success": True,
            "output": output
        }

    except Exception:
        tb = traceback.format_exc()

        return {
            "success": False,
            "output": tb
        }


def analyze_error_with_ai(code: str, traceback_text: str):

    prompt = f"""
Analyze the following Python code and traceback.

Identify the exact line number(s) in the USER CODE where the error occurred.

Return ONLY valid JSON in this format:

{{
  "error_lines": [3]
}}

CODE:
{code}

TRACEBACK:
{traceback_text}
"""

    response = client.chat.completions.create(
        model="google/gemini-2.0-flash-lite-001",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        response_format={"type": "json_object"},
    )

    content = response.choices[0].message.content

    try:
        parsed = json.loads(content)
        return parsed.get("error_lines", [])
    except:
        return []


@app.post("/code-interpreter", response_model=CodeResponse)
def code_interpreter(request: CodeRequest):

    execution = execute_python_code(request.code)

    if execution["success"]:
        return CodeResponse(
            error=[],
            result=execution["output"]
        )

    error_lines = analyze_error_with_ai(
        request.code,
        execution["output"]
    )

    return CodeResponse(
        error=error_lines,
        result=execution["output"]
    )


@app.get("/")
def home():
    return {"message": "Code Interpreter API Running"}