"""In-memory game sessions for Clueless."""

from __future__ import annotations

import secrets
import time
from dataclasses import dataclass, field
from enum import Enum

from server.difficulty import DIFFICULTY_META, Difficulty
from server.embeddings import EmbeddingEngine


class GameState(str, Enum):
    ONGOING = "ongoing"
    WON = "won"
    LOST = "lost"


@dataclass
class Guess:
    word: str
    distance: int
    is_hint: bool = False


@dataclass
class GameSession:
    game_id: str
    secret_word: str
    difficulty: Difficulty
    rank_map: dict[str, int]
    ranked_words: list[tuple[str, int]]
    guesses: list[Guess] = field(default_factory=list)
    state: GameState = GameState.ONGOING
    hints_used: int = 0
    created_at: float = field(default_factory=time.time)

    @property
    def guess_count(self) -> int:
        return sum(1 for g in self.guesses if not g.is_hint)

    @property
    def hint_count(self) -> int:
        return sum(1 for g in self.guesses if g.is_hint)

    @property
    def guessed_words(self) -> set[str]:
        return {g.word for g in self.guesses}

    def best_distance(self) -> int | None:
        if not self.guesses:
            return None
        return min(g.distance for g in self.guesses)

    def sorted_guesses(self) -> list[Guess]:
        return sorted(self.guesses, key=lambda g: g.distance)


class GameManager:
    def __init__(self, engine: EmbeddingEngine) -> None:
        self.engine = engine
        self.sessions: dict[str, GameSession] = {}

    def create_game(
        self,
        secret_word: str | None = None,
        difficulty: Difficulty = Difficulty.EASY,
    ) -> GameSession:
        if secret_word is None:
            secret_word = self.engine.random_secret(difficulty)
        else:
            normalized = self.engine.normalize_word(secret_word)
            if normalized is None:
                raise ValueError("Word not in vocabulary")
            if not self.engine.is_valid_secret(normalized, difficulty):
                raise ValueError("WORD_NOT_ALLOWED_FOR_DIFFICULTY")
            secret_word = normalized

        rank_map = self.engine.build_rank_map(secret_word)
        ranked_words = sorted(rank_map.items(), key=lambda item: item[1])
        game_id = secrets.token_urlsafe(12)
        session = GameSession(
            game_id=game_id,
            secret_word=secret_word,
            difficulty=difficulty,
            rank_map=rank_map,
            ranked_words=ranked_words,
        )
        self.sessions[game_id] = session
        return session

    def get_game(self, game_id: str) -> GameSession | None:
        return self.sessions.get(game_id)

    def submit_guess(self, game_id: str, word: str) -> tuple[Guess, GameSession]:
        session = self._require_ongoing(game_id)
        normalized = self.engine.normalize_word(word)
        if normalized is None:
            raise ValueError("WORD_NOT_FOUND")
        if normalized in session.guessed_words:
            raise ValueError("DUPLICATE")

        distance = session.rank_map[normalized]
        guess = Guess(word=normalized, distance=distance)
        session.guesses.append(guess)

        if distance == 1:
            session.state = GameState.WON
        return guess, session

    def request_hint(self, game_id: str) -> tuple[Guess, GameSession]:
        session = self._require_ongoing(game_id)
        revealed = session.guessed_words
        config = DIFFICULTY_META[session.difficulty]
        hint_word: str | None = None
        hint_distance: int | None = None
        for word, rank in session.ranked_words:
            if rank == 1 or word in revealed:
                continue
            if config["common_hints_only"] and not self.engine.is_common_word(
                word, session.difficulty
            ):
                continue
            hint_word = word
            hint_distance = rank
            break

        if hint_word is None and config["common_hints_only"]:
            for word, rank in session.ranked_words:
                if rank == 1 or word in revealed:
                    continue
                hint_word = word
                hint_distance = rank
                break

        if hint_word is None:
            raise ValueError("NO_HINTS_LEFT")

        guess = Guess(word=hint_word, distance=hint_distance, is_hint=True)
        session.guesses.append(guess)
        session.hints_used += 1
        return guess, session

    def give_up(self, game_id: str) -> GameSession:
        session = self._require_ongoing(game_id)
        session.state = GameState.LOST
        return session

    def hint_cost(self, session: GameSession) -> int:
        """First hint is free; later hints add penalty guesses."""
        if session.hints_used == 0:
            return 0
        return session.hints_used + 1

    def _require_ongoing(self, game_id: str) -> GameSession:
        session = self.sessions.get(game_id)
        if session is None:
            raise ValueError("GAME_NOT_FOUND")
        if session.state != GameState.ONGOING:
            raise ValueError("GAME_FINISHED")
        return session
