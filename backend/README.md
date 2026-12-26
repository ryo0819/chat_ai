# Gemini Console Backend

This is the FastAPI backend for the Gemini Console-like Chat Web Application, managed natively by `uv`.

## Setup & Running

To sync dependencies and run the server, use:

```bash
uv sync
uv run uvicorn main:app --reload --port 8000
```

## Configuration

| 環境変数 | 既定値 | 説明 |
| --- | --- | --- |
| `CORS_ALLOW_ORIGINS` | `http://localhost:3000` | アクセスを許可するフロントエンドのオリジン（カンマ区切りで複数指定可） |
| `DATABASE_URL` | `sqlite:///./chat.db` | SQLAlchemy の接続先 URL |

## Tests

```bash
uv run python -m unittest discover -s tests -v
```
