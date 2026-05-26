# Deposito ART1 PDF Service

Servicio Python dedicado a la generacion de PDFs del sistema.

Primera capacidad extraida:

- `POST /v1/tallas/pdf`

## Requisitos

- Python 3.10+

## Instalacion

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Desarrollo

```bash
.venv/bin/python -m uvicorn main:app --reload --host 0.0.0.0 --port 8001
```

## Tests

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
```

## Salud

```bash
curl http://127.0.0.1:8001/health
```
