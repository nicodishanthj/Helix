# Atlas API

The Atlas API mock service models the public gateway that powers Helix's customer
dashboard. It is implemented as a tiny HTTP server that serves JSON over a
REST-style interface.

## Running the service

```bash
python app.py
```

By default the service listens on `http://127.0.0.1:8080`. Once started you can
query it with tools such as `curl`:

```bash
curl http://127.0.0.1:8080/accounts
```

## Available endpoints

| Method | Path            | Description                                  |
| ------ | --------------- | -------------------------------------------- |
| GET    | `/accounts`     | List customer accounts stored in memory.     |
| GET    | `/accounts?id=` | Retrieve a single account by numeric ID.     |
| POST   | `/accounts`     | Create a new account with JSON payload.      |

The implementation is intentionally lightweight and dependency free so that it
is easy to run inside tutorials and regression suites.