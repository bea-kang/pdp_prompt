import json
import os
from datetime import datetime
from pathlib import Path

# PostgreSQL 사용 여부 (Railway 환경변수)
DATABASE_URL = os.getenv("DATABASE_URL")

if DATABASE_URL:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    USE_POSTGRES = True
else:
    import sqlite3
    USE_POSTGRES = False
    DB_PATH = Path(__file__).parent / "prompt_tester.db"


def get_connection():
    if USE_POSTGRES:
        conn = psycopg2.connect(DATABASE_URL)
        return conn
    else:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn


def init_db():
    conn = get_connection()

    if USE_POSTGRES:
        cursor = conn.cursor()
        # 프롬프트 버전 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS prompt_versions (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # 실행 히스토리 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS run_history (
                id SERIAL PRIMARY KEY,
                session_id TEXT NOT NULL,
                prompt_text TEXT NOT NULL,
                result TEXT NOT NULL,
                rating TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
    else:
        cursor = conn.cursor()
        # 프롬프트 버전 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS prompt_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # 실행 히스토리 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS run_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                prompt_text TEXT NOT NULL,
                result TEXT NOT NULL,
                rating TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

    conn.commit()

    # PostgreSQL 환경에서 seed 데이터 삽입 (데이터가 없을 경우만)
    if USE_POSTGRES:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM prompt_versions")
        count = cursor.fetchone()[0]

        if count == 0:
            # seed_data.json 파일에서 데이터 로드
            seed_file = Path(__file__).parent / "seed_data.json"
            if seed_file.exists():
                with open(seed_file, "r", encoding="utf-8") as f:
                    seed_data = json.load(f)

                for item in seed_data:
                    cursor.execute(
                        "INSERT INTO prompt_versions (name, content) VALUES (%s, %s)",
                        (item["name"], item["content"])
                    )
                conn.commit()

    conn.close()


# 프롬프트 버전 관리
def save_prompt_version(name: str, step1_prompt: str, step2_en_prompt: str = "", step3_fr_prompt: str = "", step4_html_prompt: str = "") -> int:
    """Step 1, 2 (EN), 3 (FR), 4 (HTML) 프롬프트를 JSON으로 저장"""
    content = json.dumps({
        "step1": step1_prompt,
        "step2_en": step2_en_prompt,
        "step3_fr": step3_fr_prompt,
        "step4_html": step4_html_prompt
    }, ensure_ascii=False)
    conn = get_connection()
    cursor = conn.cursor()

    if USE_POSTGRES:
        cursor.execute(
            "INSERT INTO prompt_versions (name, content) VALUES (%s, %s) RETURNING id",
            (name, content)
        )
        version_id = cursor.fetchone()[0]
    else:
        cursor.execute(
            "INSERT INTO prompt_versions (name, content) VALUES (?, ?)",
            (name, content)
        )
        version_id = cursor.lastrowid

    conn.commit()
    conn.close()
    return version_id


def get_all_prompt_versions():
    conn = get_connection()

    if USE_POSTGRES:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT * FROM prompt_versions ORDER BY created_at DESC")
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    else:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM prompt_versions ORDER BY created_at DESC")
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]


def get_prompt_version(version_id: int):
    """버전 조회 - JSON 파싱하여 step1, step2, step3 반환"""
    conn = get_connection()

    if USE_POSTGRES:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT * FROM prompt_versions WHERE id = %s", (version_id,))
        row = cursor.fetchone()
    else:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM prompt_versions WHERE id = ?", (version_id,))
        row = cursor.fetchone()

    conn.close()

    if not row:
        return None

    result = dict(row)
    # JSON 파싱 시도 (기존 단일 문자열도 호환)
    try:
        parsed = json.loads(result["content"])
        if isinstance(parsed, dict) and "step1" in parsed:
            result["step1"] = parsed["step1"]
            # 새 형식 (step2_en, step3_fr, step4_html)
            result["step2_en"] = parsed.get("step2_en", parsed.get("step2", ""))
            result["step3_fr"] = parsed.get("step3_fr", parsed.get("step3", ""))
            result["step4_html"] = parsed.get("step4_html", "")
        else:
            # 기존 형식 (단일 문자열)
            result["step1"] = result["content"]
            result["step2_en"] = ""
            result["step3_fr"] = ""
            result["step4_html"] = ""
    except json.JSONDecodeError:
        # JSON이 아닌 경우 기존 형식
        result["step1"] = result["content"]
        result["step2_en"] = ""
        result["step3_fr"] = ""
        result["step4_html"] = ""

    return result


def delete_prompt_version(version_id: int):
    conn = get_connection()
    cursor = conn.cursor()

    if USE_POSTGRES:
        cursor.execute("DELETE FROM prompt_versions WHERE id = %s", (version_id,))
    else:
        cursor.execute("DELETE FROM prompt_versions WHERE id = ?", (version_id,))

    conn.commit()
    conn.close()


# 실행 히스토리 관리
def save_run_history(session_id: str, prompt_text: str, result: str) -> int:
    conn = get_connection()
    cursor = conn.cursor()

    if USE_POSTGRES:
        cursor.execute(
            "INSERT INTO run_history (session_id, prompt_text, result) VALUES (%s, %s, %s) RETURNING id",
            (session_id, prompt_text, result)
        )
        run_id = cursor.fetchone()[0]
    else:
        cursor.execute(
            "INSERT INTO run_history (session_id, prompt_text, result) VALUES (?, ?, ?)",
            (session_id, prompt_text, result)
        )
        run_id = cursor.lastrowid

    conn.commit()
    conn.close()
    return run_id


def get_session_history(session_id: str):
    conn = get_connection()

    if USE_POSTGRES:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute(
            "SELECT * FROM run_history WHERE session_id = %s ORDER BY created_at DESC",
            (session_id,)
        )
        rows = cursor.fetchall()
    else:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM run_history WHERE session_id = ? ORDER BY created_at DESC",
            (session_id,)
        )
        rows = cursor.fetchall()

    conn.close()
    return [dict(row) for row in rows]


def update_run_rating(run_id: int, rating: str):
    conn = get_connection()
    cursor = conn.cursor()

    if USE_POSTGRES:
        cursor.execute(
            "UPDATE run_history SET rating = %s WHERE id = %s",
            (rating, run_id)
        )
    else:
        cursor.execute(
            "UPDATE run_history SET rating = ? WHERE id = ?",
            (rating, run_id)
        )

    conn.commit()
    conn.close()


def get_all_history():
    conn = get_connection()

    if USE_POSTGRES:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT * FROM run_history ORDER BY created_at DESC LIMIT 100")
        rows = cursor.fetchall()
    else:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM run_history ORDER BY created_at DESC LIMIT 100")
        rows = cursor.fetchall()

    conn.close()
    return [dict(row) for row in rows]


# 초기화
init_db()
