# Conciliador de pagos

API REST para registrar cobros, recibir los avisos (webhooks) de un procesador de pagos y **conciliar** los cobros pagados contra el reporte diario del procesador.

Hecha con **Python, FastAPI, PostgreSQL, SQLAlchemy, Alembic, Pytest y Docker**.

## El problema

En retail, lo que se cobra en caja o en el e-commerce tiene que calzar con lo que informa el procesador de pagos. Cuando no calza aparecen los problemas: cobros duplicados por reintentos, pagos que el procesador informa y el sistema no tiene, o montos distintos. Este proyecto resuelve tres partes de ese flujo:

1. **Cobrar sin duplicar.** Si el mismo pedido llega dos veces (doble clic o reintento por falla de red), se registra un solo cobro.
2. **Recibir avisos del procesador de forma segura.** Se verifica que cada aviso sea auténtico y se toleran los repetidos.
3. **Conciliar.** Se sube el reporte CSV del procesador y la API devuelve qué cuadra y qué no.

## Decisiones de diseño

| Problema | Solución |
|---|---|
| Cobros duplicados | Header `Idempotency-Key` con restricción `UNIQUE` en la base. Si llega la misma clave, se devuelve el mismo cobro (`200` + `Idempotent-Replayed: true`). Si llega la misma clave con otros datos, se rechaza (`422`). |
| Pedidos idénticos en paralelo | La restricción `UNIQUE` deja pasar solo uno; el resto captura el `IntegrityError` y devuelve el cobro ganador. Se puede comprobar con `ejemplos/prueba_concurrencia.py` (ver la prueba rápida). |
| Avisos falsos | Firma HMAC-SHA256 del cuerpo en el header `X-Firma`, comparada con `hmac.compare_digest`. |
| Avisos repetidos | Se guarda el `id` de cada evento; un evento ya visto se ignora (`duplicado: true`). |
| Eventos contradictorios al mismo tiempo | `SELECT ... FOR UPDATE` bloquea la fila del cobro: el segundo evento espera y ve el estado actualizado. |
| Estados imposibles | Máquina de estados explícita: `pendiente → pagado / rechazado`, `pagado → reembolsado`. Una transición inválida responde `409`. |
| Dinero | Montos enteros en pesos chilenos (CLP), nunca `float`. Restricción `CHECK (monto > 0)` en la base. |
| Lógica testeable | La conciliación, los estados y la firma viven en `app/logica/`, sin depender de FastAPI ni de la base. Se testean en milisegundos. |

## Cómo levantarlo

### Con Docker (recomendado)

```bash
docker compose up --build
```

La API queda en http://localhost:8000 y la documentación interactiva en http://localhost:8000/docs. Las migraciones se aplican solas al arrancar.

### Sin Docker

Necesitas Python 3.12+ y PostgreSQL corriendo.

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                 # ajusta DATABASE_URL
export $(grep -v '^#' .env | xargs)  # Windows: define las variables a mano
alembic upgrade head
uvicorn app.main:app --reload
```

## Prueba rápida

```bash
# 1. Crear tres cobros
curl -X POST localhost:8000/cobros -H "Content-Type: application/json" \
     -H "Idempotency-Key: demo-1001" -d '{"referencia": "ORD-1001", "monto": 5990}'
curl -X POST localhost:8000/cobros -H "Content-Type: application/json" \
     -H "Idempotency-Key: demo-1002" -d '{"referencia": "ORD-1002", "monto": 12500}'
curl -X POST localhost:8000/cobros -H "Content-Type: application/json" \
     -H "Idempotency-Key: demo-1003" -d '{"referencia": "ORD-1003", "monto": 3200}'

# 2. Repetir el primero: devuelve el mismo cobro, no crea otro
curl -i -X POST localhost:8000/cobros -H "Content-Type: application/json" \
     -H "Idempotency-Key: demo-1001" -d '{"referencia": "ORD-1001", "monto": 5990}'

# 3. Simular que el procesador aprueba los pagos (webhooks firmados)
python ejemplos/firmar_webhook.py evt_1 pago.aprobado ORD-1001
python ejemplos/firmar_webhook.py evt_2 pago.aprobado ORD-1002
python ejemplos/firmar_webhook.py evt_3 pago.aprobado ORD-1003

# 4. Conciliar contra el reporte del procesador
curl -X POST localhost:8000/conciliaciones -F "archivo=@ejemplos/reporte_procesador.csv"
```

La conciliación del paso 4 devuelve:

- `ORD-1001`: cuadra.
- `ORD-1002`: `monto_distinto` (12.500 interno, 12.000 según el procesador).
- `ORD-1003`: `falta_en_procesador`.
- `ORD-1004`: `falta_en_interno`.

```bash
# 5. Enviar 40 pedidos idénticos al mismo tiempo: debe quedar un solo cobro
python ejemplos/prueba_concurrencia.py
```

## Endpoints

| Método | Ruta | Qué hace |
|---|---|---|
| `POST` | `/cobros` | Crea un cobro. Requiere el header `Idempotency-Key`. |
| `GET` | `/cobros` | Lista cobros. Filtros: `estado`, `limite`, `desde`. |
| `GET` | `/cobros/{referencia}` | Obtiene un cobro. |
| `POST` | `/webhooks/procesador` | Recibe eventos `pago.aprobado`, `pago.rechazado` y `pago.reembolsado`. Requiere `X-Firma`. |
| `POST` | `/conciliaciones` | Concilia los cobros pagados contra un CSV `referencia,monto`. |
| `GET` | `/salud` | Estado de la API. |

## Tests

```bash
pytest
```

41 tests: lógica pura (estados, conciliación, lectura de CSV, firma) y API (idempotencia, webhooks, conciliación). Los tests de API usan una base SQLite en memoria. La integración continua de GitHub Actions además aplica las migraciones sobre PostgreSQL real y verifica que calcen con los modelos.

## Estructura

```
app/
├── main.py              # crea la app y une los routers
├── config.py            # configuración desde variables de entorno
├── db.py                # conexión y sesión por request
├── models.py            # tablas (SQLAlchemy)
├── schemas.py           # entrada y salida de la API (Pydantic)
├── logica/              # reglas de negocio, sin framework
│   ├── conciliacion.py
│   ├── estados.py
│   └── firma.py
└── routers/             # endpoints
    ├── cobros.py
    ├── webhooks.py
    └── conciliacion.py
migrations/              # Alembic
tests/                   # Pytest
ejemplos/                # CSV de ejemplo, simulador de webhooks y prueba de concurrencia
```

## Próximos pasos

- Frontend en Vue + TypeScript para revisar las diferencias de conciliación.
- Guardar el historial de conciliaciones.
- Autenticación con JWT para los endpoints internos.
