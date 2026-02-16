import os
import json
import subprocess
import re
from typing import Dict, Any

# Path to log last scoring session (uses existing environment variable or default)
LOG_PATH = os.environ.get("SCORING_LOG_PATH", "sessions/last_scoring_log.json")


def build_prompt(text: str, criteria: Dict[str, float]) -> str:
    """
    Build English prompt instructing model to return JSON.
    Includes strict instructions to ensure pure JSON output.
    """
    # Format criteria weights for the model to understand their importance
    criteria_list = "\n".join([f"- {k}: weight={v:.3f}" for k, v in criteria.items()])
    prompt = f"""
You are an AI expert for startup screening.
Please analyze the following startup text:

{text}

Screening criteria with weights:
{criteria_list}

Instructions:
1. Provide an overall score between 0 and 100 for this startup based on the criteria.
2. List up to 5 main strengths of the startup (in Persian).
3. List up to 5 main weaknesses of the startup (in Persian).

Return a valid JSON ONLY, with the following schema:
{{
  "score": <number 0-100>,
  "strengths": [<string>, ...],
  "weaknesses": [<string>, ...]
}}

STRICT INSTRUCTION: Output JSON content ONLY. Do NOT include any descriptive text, explanations, or code fences (e.g., ```json) before or after the JSON object.
"""
    return prompt.strip()


def extract_json_from_text(text: str) -> Dict[str, Any]:
    """
    Attempt to extract JSON object from model output text.
    Handles common LLM formatting issues (code fences, surrounding text, bad quotes).
    """
    text = text.strip()

    # 1. First, attempt to strip common code fences (```json / ```)
    match = re.search(r"```(?:json)?\s*(\{[\s\S]*?})\s*```", text, re.IGNORECASE)
    if match:
        text = match.group(1).strip()
    
    # 2. If still not pure JSON, try to find the innermost JSON object
    if not text.startswith('{'):
        # Find the first potential JSON block starting with { and ending with }
        match = re.search(r"(\{[\s\S]*\})", text)
        if match:
            text = match.group(1).strip()
    
    # Check if we have a pure JSON candidate
    if text.startswith('{') and text.endswith('}'):
        candidate = text
        try:
            # Try direct load
            return json.loads(candidate)
        except Exception:
            # Try fixing common JSON errors (single quotes, trailing commas)
            fixed = candidate.replace("'", '"')
            try:
                return json.loads(fixed)
            except Exception:
                # Remove trailing commas that break standard JSON parsers
                cleaned = re.sub(r",\s*}", "}", fixed)
                cleaned = re.sub(r",\s*\]", "]", cleaned)
                try:
                    return json.loads(cleaned)
                except Exception as e:
                    # If all fixes fail, raise an error
                    raise ValueError(f"Failed to parse JSON: {e}")
                    
    raise ValueError("No valid or fixable JSON object found in model output")


def call_ollama_cli(prompt: str, model: str) -> str:
    """
    Call Ollama CLI using the 'run' command for text generation.
    Uses UTF-8 encoding for input/output.
    """
    # We rely only on 'run' as it's the most compatible base command.
    cmd = ["ollama", "run", model]
    
    try:
        proc = subprocess.run(
            cmd,
            input=prompt.encode("utf-8"),
            capture_output=True,
            text=False
        )
        stdout = proc.stdout.decode("utf-8", errors="ignore").strip()
        stderr = proc.stderr.decode("utf-8", errors="ignore").strip()
        
        if proc.returncode != 0:
            # Log and raise specific error if ollama call failed
            error_message = f"Ollama run failed for model {model} (Code {proc.returncode}): {stderr}"
            raise RuntimeError(error_message)
        
        return stdout
        
    except FileNotFoundError:
        raise RuntimeError("ollama CLI not found in PATH. Ensure Ollama is installed and in your system's PATH.")
    except Exception as e:
        raise RuntimeError(f"Error calling Ollama CLI: {e}")


def run_model_once(text: str, criteria: Dict[str, float], model: str) -> Dict[str, Any]:
    """
    Call the specified model via CLI and parse output JSON.
    Returns dict with keys: score, strengths, weaknesses, raw_output.
    """
    prompt = build_prompt(text, criteria)
    raw_out = call_ollama_cli(prompt, model)
    parsed = extract_json_from_text(raw_out)

    score = float(parsed.get("score", 0))
    strengths = parsed.get("strengths", []) or []
    weaknesses = parsed.get("weaknesses", []) or []

    return {
        "score": score,
        "strengths": strengths[:5],
        "weaknesses": weaknesses[:5],
        "raw_output": raw_out
    }


def run_model_qwen3(text: str, criteria: Dict[str, float]) -> Dict[str, Any]:
    """Wrapper to call Qwen3 model."""
    return run_model_once(text, criteria, "qwen3:latest")


def calculate_scores(startups_dict: Dict[str, str], normalized_criteria: Dict[str, float]) -> Dict[str, Dict[str, Any]]:
    """
    For each startup text, call Qwen3, parse JSON output, and return results.
    """
    results = {}
    debug = {"entries": []}

    for name, text in startups_dict.items():
        entry = {"startup": name}
        try:
            # 1. Run only Qwen3
            qwen = run_model_qwen3(text, normalized_criteria)

            # 2. Results are based solely on Qwen3's output
            final_score = round(qwen["score"], 2)
            final_strengths = qwen["strengths"][:5]
            final_weaknesses = qwen["weaknesses"][:5]

            results[name] = {
                "score": final_score,
                "strengths": final_strengths,
                "weaknesses": final_weaknesses
            }

            entry.update({
                "qwen_score": qwen["score"],
                "final_score": final_score,
                "status": "ok"
            })

        except Exception as e:
            # Log error and provide a zero score/error message
            entry.update({"status": "error", "error": str(e)})
            results[name] = {
                "score": 0,
                "strengths": [],
                "weaknesses": [f"خطا در حین امتیازدهی: {e}"]
            }

        debug["entries"].append(entry)

    # Save debug log
    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        with open(LOG_PATH, "w", encoding="utf-8") as f:
            json.dump(debug, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

    return results