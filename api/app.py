import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import mysql.connector
from mysql.connector import Error

app = FastAPI(title="Glide-Ninja Leaderboard API")


def get_connection():
    return mysql.connector.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ.get("DB_PORT", 3306)),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ.get("DB_NAME", "glide_ninja"),
        connection_timeout=5,
    )


def ensure_table():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS high_scores (
                id INT AUTO_INCREMENT PRIMARY KEY,
                player_name VARCHAR(64) NOT NULL,
                score INT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()
        cursor.close()
    finally:
        if conn.is_connected():
            conn.close()


@app.on_event("startup")
def startup_event():
    try:
        ensure_table()
    except Error as err:
        print(f"[API] Startup DB check failed: {err}")


class ScoreIn(BaseModel):
    player_name: str
    score: int


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/scores")
def add_score(payload: ScoreIn, limit: int = 5):
    clean_name = (payload.player_name or "").strip()[:64] or "Anonymous"
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO high_scores (player_name, score) VALUES (%s, %s)",
            (clean_name, int(payload.score)),
        )
        conn.commit()
        cursor.execute(
            "SELECT player_name, score FROM high_scores ORDER BY score DESC, created_at ASC LIMIT %s",
            (max(1, min(int(limit), 50)),),
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return {"ok": True, "scores": [{"player_name": str(n), "score": int(s)} for n, s in rows]}
    except Error as err:
        raise HTTPException(status_code=500, detail=str(err))


@app.get("/scores")
def top_scores(limit: int = 5):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT player_name, score FROM high_scores ORDER BY score DESC, created_at ASC LIMIT %s",
            (max(1, min(int(limit), 50)),),
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return {"scores": [{"player_name": str(n), "score": int(s)} for n, s in rows]}
    except Error as err:
        raise HTTPException(status_code=500, detail=str(err))

