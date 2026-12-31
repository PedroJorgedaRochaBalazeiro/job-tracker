# job-tracker

API para gerir candidaturas a emprego (FastAPI, SQLAlchemy 2 síncrono, Alembic, PostgreSQL).

## Comandos
- Base de dados: `powershell -ExecutionPolicy Bypass -File scripts/dev-db.ps1 start|stop|status`
- Arrancar: `.venv/Scripts/uvicorn job_tracker.main:app --reload`
- Migrações: `.venv/Scripts/alembic revision --autogenerate -m "resumo"` e `alembic upgrade head`
- Antes de cada commit: `ruff check .`, `ruff format --check .`, `python -m mypy` e `pytest` (em `.venv/Scripts`)

## Convenções
- Código em inglês; mensagens ao utilizador e documentação em português.
- Endpoints síncronos, com a sessão injetada por `SessionDep`.
- Cada alteração ao modelo traz uma migração revista à mão.
- As mudanças de estado permitidas estão em `TRANSITIONS` (`models.py`) e passam sempre por `POST /applications/{id}/status`, que grava o histórico.

## Cuidados
- Repositório público: sem segredos nem candidaturas reais em testes ou exemplos.
- O Smart App Control do Windows pode bloquear o `mypy`; não o contornar, o CI também o corre.
- Os testes apagam o esquema da `TEST_DATABASE_URL`; só pode apontar para uma base de dados `_test`.
