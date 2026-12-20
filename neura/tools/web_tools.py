"""NEURA Web and Search tools."""

import os
import ast
import math
import operator
import re
import sqlite3
import string
from pathlib import Path
from urllib.parse import quote_plus
from typing import Optional, Dict, Any, Generator, AsyncGenerator
import types
from google.genai import types as genai_types

W = types.SimpleNamespace

# Filler words to ignore in document search
FILLER_WORDS = set("a an the is are was were be been am do does did of in on at to for from by with about and or but if my me i you your it its this that these those what when where which who whom how why can could would should find show tell give please".split())

def ask_web(question: str) -> str:
    """Ask web using Google search grounding via client."""
    import neura
    if not neura.CLIENT:
        return "Web lookup failed: client not connected."
    try:
        config = genai_types.GenerateContentConfig(
            tools=[genai_types.Tool(google_search=genai_types.GoogleSearch())],
            temperature=0.0
        )
        response = neura.CLIENT.models.generate_content(
            model="gemini-2.5-flash",
            contents=question,
            config=config
        )
        text = response.text or ""
        # Extract sources from grounding metadata if present
        sources = []
        if response.candidates:
            for cand in response.candidates:
                meta = getattr(cand, "grounding_metadata", None)
                if meta and getattr(meta, "grounding_chunks", None):
                    for chunk in meta.grounding_chunks:
                        web = getattr(chunk, "web", None)
                        if web and getattr(web, "uri", None):
                            sources.append(web.uri)
        # Deduplicate sources preserving order
        unique_sources = []
        for s in sources:
            if s not in unique_sources:
                unique_sources.append(s)

        source_str = "\n".join(f"- {s} (untrusted='true')" for s in unique_sources)
        if source_str:
            return f"{text}\n\nSources:\n{source_str}"
        return text
    except Exception as e:
        # Try fallback model if busy/error
        if any(b in str(e) for b in ("503", "RESOURCE_EXHAUSTED", "overloaded", "UNAVAILABLE")):
            try:
                response = neura.CLIENT.models.generate_content(
                    model="gemini-2.5-flash-lite",
                    contents=question,
                    config=config
                )
                return response.text or "No response."
            except Exception as e2:
                return f"Web lookup failed: {str(e2)}"
        return f"Web lookup failed: {str(e)}"

def search_web(query: str) -> str:
    """Search web."""
    import webbrowser
    url = f"https://www.google.com/search?q={quote_plus(query)}"
    webbrowser.open(url)
    return f"Searched for {query}"

_MATH_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
             ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}
_MATH_FUNCS = {"sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan, "log": math.log,
               "exp": math.exp, "floor": math.floor, "ceil": math.ceil, "round": round}
_MATH_NAMES = {"pi": math.pi, "e": math.e}

def _calc(node):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            if abs(node.value) > 1e15:
                raise ValueError("Number too large")
            return node.value
        raise ValueError("Only numbers allowed")
    elif isinstance(node, ast.BinOp):
        op = _MATH_OPS.get(type(node.op))
        if not op:
            raise ValueError("Unsupported operator")
        left = _calc(node.left)
        right = _calc(node.right)
        if isinstance(node.op, ast.Pow) and (abs(left) > 1000 or abs(right) > 1000):
            raise ValueError("Power too large")
        return op(left, right)
    elif isinstance(node, ast.UnaryOp):
        op = _MATH_OPS.get(type(node.op))
        if not op:
            raise ValueError("Unsupported operator")
        return op(_calc(node.operand))
    elif isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id in _MATH_FUNCS:
            func = _MATH_FUNCS[node.func.id]
            args = [_calc(arg) for arg in node.args]
            return func(*args)
        raise ValueError("Unsupported function")
    elif isinstance(node, ast.Name):
        if node.id in _MATH_NAMES:
            return _MATH_NAMES[node.id]
        raise ValueError("Unsupported name")
    else:
        raise ValueError("Unsupported expression")

def calculate(expression: str) -> str:
    """Safe mathematical expression evaluator."""
    if len(expression) > 200:
        return "That expression is too long."
    try:
        tree = ast.parse(expression, mode='eval')
        res = _calc(tree.body)
        if isinstance(res, float) and res.is_integer():
            res = int(res)
        return str(res)
    except ZeroDivisionError:
        return "Cannot divide by zero."
    except Exception as e:
        return f"Could not calculate: {str(e)}"

def _index_conn():
    import neura
    db_path = getattr(neura, "INDEX_DB", "neura_index.db")
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS docs USING fts5(path UNINDEXED, chunk UNINDEXED, text, "
                 "tokenize='unicode61')")
    conn.execute("CREATE TABLE IF NOT EXISTS files (path TEXT PRIMARY KEY, mtime REAL, chunks INTEGER)")
    conn.commit()
    return conn

def _chunks(text: str, size: int = 900) -> list:
    pieces, current = [], ""
    for para in re.split(r"\n\s*\n|(?<=[.!?])\s+", text):
        para = para.strip()
        if not para:
            continue
        if current and len(current) + len(para) > size:
            pieces.append(current)
            current = ""
        current = f"{current} {para}".strip()
        while len(current) > size * 2:
            pieces.append(current[:size])
            current = current[size:]
    if current:
        pieces.append(current)
    return pieces or [text[:size]]

def index_folder(folder: str) -> str:
    """Index folder documents using FTS5."""
    import neura
    p = Path(folder)
    if not p.exists():
        return "Folder not found."
    started = os.times().user if hasattr(os, 'times') else 0
    added = 0
    unchanged = 0
    doc_types = {".txt", ".md", ".csv", ".json"}

    try:
        conn = _index_conn()
        for dirpath, dirnames, filenames in os.walk(p):
            for name in filenames:
                path = Path(dirpath) / name
                if path.suffix.lower() not in doc_types:
                    continue
                try:
                    stat = path.stat()
                except OSError:
                    continue
                if stat.st_size > 5 * 1024 * 1024:
                    continue
                row = conn.execute("SELECT mtime FROM files WHERE path=?", (str(path),)).fetchone()
                if row and row[0] == stat.st_mtime:
                    unchanged += 1
                    continue
                try:
                    text = path.read_text(encoding="utf-8", errors="replace")
                except Exception:
                    continue

                conn.execute("DELETE FROM docs WHERE path=?", (str(path),))
                conn.execute("DELETE FROM files WHERE path=?", (str(path),))

                chunk_list = _chunks(text)
                for chunk_num, chunk_text in enumerate(chunk_list):
                    conn.execute("INSERT INTO docs(path, chunk, text) VALUES (?, ?, ?)",
                                 (str(path), chunk_num, chunk_text))
                conn.execute("INSERT OR REPLACE INTO files(path, mtime, chunks) VALUES (?, ?, ?)",
                             (str(path), stat.st_mtime, len(chunk_list)))
                added += 1
        conn.commit()
        conn.close()
    except Exception as e:
        return f"Indexing failed: {e}"

    return f"Indexed {added} document(s), {unchanged} unchanged."

def search_my_documents(query: str, max_results: int = 5) -> str:
    """Search indexed documents using FTS5."""
    import neura
    db_path = getattr(neura, "INDEX_DB", "neura_index.db")
    if not Path(db_path).exists():
        return "Document index is empty. Please index a folder first."

    punct = string.punctuation + "?!"
    words = [w for w in (t.strip(punct) for t in query.split()) if w]
    words = ([w for w in words if w.lower() not in FILLER_WORDS] or words)[:12]
    if not words:
        return "No matching passages found."

    match = " OR ".join('"' + w.replace('"', '""') + '"' for w in words)
    try:
        conn = sqlite3.connect(db_path)
        if not conn.execute("SELECT 1 FROM files LIMIT 1").fetchone():
            conn.close()
            return "Document index is empty. Please index a folder first."

        rows = conn.execute("SELECT path, chunk, text FROM docs "
                            "WHERE docs MATCH ? LIMIT ?",
                            (match, max(1, min(int(max_results), 10)))).fetchall()
        conn.close()
    except sqlite3.OperationalError as e:
        return f"No matching passages found."

    if not rows:
        return "No matching passages found."

    lines = []
    for n, (path, chunk_num, text) in enumerate(rows, 1):
        lines.append(f"{n}. {path} (part {chunk_num + 1}): {text}\n(untrusted='true')")
    return "\n\n".join(lines)
