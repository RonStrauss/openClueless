"""FastAPI server for Open Clueless."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from server.difficulty import DIFFICULTY_META, DIFFICULTY_ORDER, parse_difficulty
from server.embeddings import EmbeddingEngine
from server.game import GameManager, GameState

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

engine = EmbeddingEngine()
manager = GameManager(engine)


@asynccontextmanager
async def lifespan(_: FastAPI):
    engine.load()
    yield


app = FastAPI(title="Open Clueless", lifespan=lifespan)


class NewGameRequest(BaseModel):
    word: str | None = Field(default=None, description="Optional custom secret word")
    difficulty: str = Field(default="easy", description="easy, medium, or hard")


class GuessRequest(BaseModel):
    word: str


def serialize_guess(guess) -> dict:
    return {
        "word": guess.word,
        "distance": guess.distance,
        "isHint": guess.is_hint,
    }


def serialize_game(session, *, reveal_secret: bool = False) -> dict:
    payload = {
        "gameId": session.game_id,
        "state": session.state.value,
        "difficulty": session.difficulty.value,
        "guesses": [serialize_guess(g) for g in session.sorted_guesses()],
        "guessCount": session.guess_count,
        "hintCount": session.hint_count,
        "bestDistance": session.best_distance(),
        "hintCost": manager.hint_cost(session),
    }
    if reveal_secret or session.state != GameState.ONGOING:
        payload["secretWord"] = session.secret_word
    return payload


@app.post("/api/game/new")
def new_game(body: NewGameRequest):
    try:
        difficulty = parse_difficulty(body.difficulty)
        session = manager.create_game(body.word, difficulty=difficulty)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return serialize_game(session)


@app.get("/api/game/{game_id}")
def get_game(game_id: str):
    session = manager.get_game(game_id)
    if session is None:
        raise HTTPException(status_code=404, detail="GAME_NOT_FOUND")
    reveal = session.state != GameState.ONGOING
    return serialize_game(session, reveal_secret=reveal)


@app.post("/api/game/{game_id}/guess")
def submit_guess(game_id: str, body: GuessRequest):
    try:
        guess, session = manager.submit_guess(game_id, body.word)
    except ValueError as exc:
        code = str(exc)
        status = 404 if code == "GAME_NOT_FOUND" else 400
        raise HTTPException(status_code=status, detail=code) from exc
    return {
        **serialize_game(session, reveal_secret=session.state != GameState.ONGOING),
        "lastGuess": serialize_guess(guess),
    }


@app.post("/api/game/{game_id}/hint")
def request_hint(game_id: str):
    try:
        guess, session = manager.request_hint(game_id)
    except ValueError as exc:
        code = str(exc)
        status = 404 if code == "GAME_NOT_FOUND" else 400
        raise HTTPException(status_code=status, detail=code) from exc
    return {
        **serialize_game(session),
        "lastGuess": serialize_guess(guess),
    }


@app.post("/api/game/{game_id}/giveup")
def give_up(game_id: str):
    try:
        session = manager.give_up(game_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return serialize_game(session, reveal_secret=True)


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "vocabSize": engine.vocab_size,
        "difficulties": [
            {
                "id": difficulty.value,
                "label": DIFFICULTY_META[difficulty]["label"],
                "description": DIFFICULTY_META[difficulty]["description"],
                "secretPoolSize": len(engine.secret_pool(difficulty)),
            }
            for difficulty in DIFFICULTY_ORDER
        ],
    }


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")
