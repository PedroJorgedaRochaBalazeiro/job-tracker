# job-tracker

[![CI](https://github.com/PedroJorgedaRochaBalazeiro/job-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/PedroJorgedaRochaBalazeiro/job-tracker/actions/workflows/ci.yml)

API para gerir candidaturas a emprego, com FastAPI, SQLAlchemy e PostgreSQL.

## Arrancar em Windows

Requisitos: Python 3.14 e PostgreSQL instalado. Não precisa de administrador.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
powershell -ExecutionPolicy Bypass -File scripts\dev-db.ps1 start
.venv\Scripts\alembic upgrade head
.venv\Scripts\uvicorn job_tracker.main:app --reload
```

A documentação interativa fica em <http://127.0.0.1:8000/docs>.

O `dev-db.ps1` cria uma base de dados só para este projeto, na porta 5433, com uma password aleatória guardada em `.env`. Para a parar: `scripts\dev-db.ps1 stop`. Noutro sistema, usa um PostgreSQL à tua escolha e cria o `.env` a partir de `.env.example`.

## Verificar

```powershell
.venv\Scripts\ruff check .
.venv\Scripts\ruff format --check .
.venv\Scripts\python -m mypy
.venv\Scripts\pytest
```

As mesmas verificações correm em cada PR. Os testes usam um PostgreSQL real e apagam a base de dados de testes, por isso recusam qualquer nome que não termine em `_test`.
