# Open Clueless

A recreation of [Lessgames Clueless](https://lessgames.com/clueless) — a semantic word-guessing game where you find a secret word using distance scores. Unlike the original daily puzzle, **you can play as many rounds as you want** with random or custom secret words.

## How to play

1. Click **Play Random Word** or enter your own secret word.
2. Type any word and submit a guess.
3. Each guess shows a **distance** — lower means semantically closer. **1** means you found it.
4. Use **Hint** to reveal a nearby word, or **Give up** to see the answer.
5. When you're done, click **Play Another Word** to start a new round.

Distance is computed by ranking every word in the vocabulary by cosine similarity to the secret word (same approach as Contexto-style semantic games, using [GloVe](https://nlp.stanford.edu/projects/glove/) embeddings).

## Setup

Requires Python 3.10+. Use a virtual environment:

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS/Linux
pip install -r requirements.txt
uvicorn server.main:app --reload --host 127.0.0.1 --port 8000
```

On first run, GloVe embeddings (~862 MB zip, extracts to `glove.6B.50d.txt`) are downloaded from Hugging Face into `data/`.

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser.

## Project structure

```
openClueless/
├── server/
│   ├── main.py        # FastAPI routes + static file serving
│   ├── embeddings.py  # GloVe loading and rank calculation
│   └── game.py        # Game session state
├── static/
│   ├── index.html
│   ├── css/style.css
│   └── js/app.js
├── data/              # GloVe vectors (auto-downloaded)
└── requirements.txt
```

## API

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/game/new` | Start a game (`{ "word": "optional" }`) |
| `POST` | `/api/game/{id}/guess` | Submit a guess |
| `POST` | `/api/game/{id}/hint` | Request a hint |
| `POST` | `/api/game/{id}/giveup` | Give up and reveal the word |
| `GET` | `/api/game/{id}` | Get current game state |

## License

MIT — inspired by Lessgames Clueless, not affiliated with Lessgames.
