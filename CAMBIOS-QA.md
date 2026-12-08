# Correcciones encontradas por conciliador-qa

| # | Error | Antes | Ahora | Archivo |
|---|---|---|---|---|
| 1 | `GET /cobros?desde=` con un número gigante | 500 | 422 (`desde` máximo 1.000.000) | app/routers/cobros.py |
| 2 | Referencia o ID de evento con `\u0000` | 500 | 422 (patrón `^[\w.:/#-]+$`) | app/schemas.py |
| 3 | `"monto": true` o `"monto": "5990"` | 201, cobro de $1 | 422 (validación estricta) | app/schemas.py |
| 4 | CSV con retorno de carro suelto | 500 | 422 "CSV mal formado" | app/logica/conciliacion.py |
| 5 | Códigos de respuesta sin documentar en OpenAPI | 200, 400, 401, 404, 409, 413 faltaban | Documentados con el esquema `ErrorOut` | app/schemas.py y routers |

Prueba de regresión nueva en tests/test_logica.py para el punto 4.
