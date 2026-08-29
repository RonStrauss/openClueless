"""GloVe word embeddings and semantic distance (rank) calculation."""

from __future__ import annotations

import re
import urllib.request
from pathlib import Path

import numpy as np

from server.difficulty import DIFFICULTY_META, Difficulty

GLOVE_URL = "https://huggingface.co/stanfordnlp/glove/resolve/main/glove.6B.zip"
GLOVE_DIR = Path(__file__).resolve().parent.parent / "data"
GLOVE_FILE = GLOVE_DIR / "glove.6B.50d.txt"
GLOVE_ZIP = GLOVE_DIR / "glove.6B.zip"
COMMON_WORDS_FILE = GLOVE_DIR / "common_words_source.txt"

WORD_PATTERN = re.compile(r"^[a-z]{3,20}$")
# Skip odd tokens that slip into embedding vocabularies.
ODD_WORD_PATTERN = re.compile(r"(.)\1{2,}|[^a-z]")


class EmbeddingEngine:
    """Loads GloVe vectors and computes semantic rank distances."""

    def __init__(self) -> None:
        self._words: list[str] = []
        self._vectors: np.ndarray | None = None
        self._word_to_idx: dict[str, int] = {}
        self._common_words: list[str] = []
        self._secret_pools: dict[Difficulty, list[str]] = {}
        self._loaded = False

    @property
    def loaded(self) -> bool:
        return self._loaded

    @property
    def vocab_size(self) -> int:
        return len(self._words)

    def ensure_glove(self) -> None:
        if GLOVE_FILE.exists():
            return

        GLOVE_DIR.mkdir(parents=True, exist_ok=True)
        print(f"Downloading GloVe embeddings to {GLOVE_ZIP} (~65 MB)...")
        urllib.request.urlretrieve(GLOVE_URL, GLOVE_ZIP)

        import zipfile

        with zipfile.ZipFile(GLOVE_ZIP, "r") as archive:
            archive.extract("glove.6B.50d.txt", GLOVE_DIR)
        GLOVE_ZIP.unlink(missing_ok=True)
        print("GloVe download complete.")

    def load(self) -> None:
        if self._loaded:
            return

        self.ensure_glove()

        words: list[str] = []
        vectors: list[list[float]] = []

        with GLOVE_FILE.open(encoding="utf-8") as handle:
            for line in handle:
                parts = line.rstrip().split(" ")
                word = parts[0].lower()
                if not WORD_PATTERN.match(word):
                    continue
                words.append(word)
                vectors.append([float(v) for v in parts[1:]])

        matrix = np.array(vectors, dtype=np.float32)
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        matrix = matrix / norms

        self._words = words
        self._vectors = matrix
        self._word_to_idx = {word: idx for idx, word in enumerate(words)}
        self._load_common_words()
        self._build_secret_pools()
        self._loaded = True
        print(f"Loaded {len(words):,} word embeddings.")
        for difficulty, pool in self._secret_pools.items():
            print(f"  {difficulty.value}: {len(pool):,} secret words")

    def _load_common_words(self) -> None:
        if not COMMON_WORDS_FILE.exists():
            print("Downloading common-word frequency list...")
            urllib.request.urlretrieve(
                "https://raw.githubusercontent.com/first20hours/google-10000-english/"
                "master/google-10000-english-no-swears.txt",
                COMMON_WORDS_FILE,
            )

        ranked = [
            line.strip().lower()
            for line in COMMON_WORDS_FILE.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self._common_words = [word for word in ranked if word in self._word_to_idx]

    def _is_playable_word(self, word: str, min_len: int, max_len: int) -> bool:
        if not (min_len <= len(word) <= max_len):
            return False
        if ODD_WORD_PATTERN.search(word):
            return False
        return True

    def _build_secret_pools(self) -> None:
        for difficulty, config in DIFFICULTY_META.items():
            if config["common_limit"] is None:
                pool = [
                    word
                    for word in self._words
                    if self._is_playable_word(
                        word, config["min_len"], config["max_len"]
                    )
                ]
            else:
                common = self._common_words[: config["common_limit"]]
                pool = [
                    word
                    for word in common
                    if self._is_playable_word(
                        word, config["min_len"], config["max_len"]
                    )
                ]
            self._secret_pools[difficulty] = pool

    def secret_pool(self, difficulty: Difficulty) -> list[str]:
        return self._secret_pools[difficulty]

    def is_valid_secret(self, word: str, difficulty: Difficulty) -> bool:
        normalized = self.normalize_word(word)
        if normalized is None:
            return False
        return normalized in self._secret_pools[difficulty]

    def is_common_word(self, word: str, difficulty: Difficulty) -> bool:
        config = DIFFICULTY_META[difficulty]
        limit = config["common_limit"]
        if limit is None:
            return True
        try:
            return self._common_words.index(word) < limit
        except ValueError:
            return False

    def has_word(self, word: str) -> bool:
        return word.lower() in self._word_to_idx

    def normalize_word(self, word: str) -> str | None:
        cleaned = word.strip().lower()
        if not WORD_PATTERN.match(cleaned):
            return None
        if cleaned not in self._word_to_idx:
            return None
        return cleaned

    def random_secret(self, difficulty: Difficulty) -> str:
        pool = self._secret_pools[difficulty]
        if not pool:
            raise ValueError("No words available for this difficulty")
        rng = np.random.default_rng()
        return pool[int(rng.integers(len(pool)))]

    def random_words(self, count: int, exclude: set[str] | None = None) -> list[str]:
        exclude = exclude or set()
        candidates = [w for w in self._words if w not in exclude]
        rng = np.random.default_rng()
        indices = rng.choice(len(candidates), size=min(count, len(candidates)), replace=False)
        return [candidates[i] for i in indices]

    def build_rank_map(self, secret_word: str) -> dict[str, int]:
        """Return word -> distance (1 = secret word, 2 = next closest, etc.)."""
        secret = self.normalize_word(secret_word)
        if secret is None:
            raise ValueError(f"Unknown word: {secret_word}")

        idx = self._word_to_idx[secret]
        secret_vec = self._vectors[idx]
        similarities = self._vectors @ secret_vec

        # Higher similarity = lower distance rank.
        order = np.argsort(-similarities)
        ranks = np.empty(len(order), dtype=np.int32)
        ranks[order] = np.arange(1, len(order) + 1, dtype=np.int32)

        return {self._words[i]: int(ranks[i]) for i in range(len(self._words))}

    def closest_words(self, secret_word: str, limit: int = 10) -> list[tuple[str, int]]:
        rank_map = self.build_rank_map(secret_word)
        ranked = sorted(rank_map.items(), key=lambda item: item[1])
        return ranked[:limit]
