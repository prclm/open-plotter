# Hardware setup (HELO HSP-720)

| Setting | Value |
|---|---|
| Adapter | USB-serial, CH341 (`ch341` kernel module, appears as `/dev/ttyUSB0`) |
| Baud rate | 9600 |
| Data bits / parity / stop bits | 8 / none / 1 |
| Flow control | none |
| Language | HPGL ([subset](hpgl-reference.md)) |

## Linux permissions

Add your user (or the container user) to the `dialout` group:

```
sudo usermod -aG dialout $USER
```

Verify the adapter with `dmesg | grep ch341` and `ls /dev/ttyUSB*`.

## Smoke test

1. Start the backend: `uvicorn kutraker.main:app` (from `backend/`).
2. `POST /api/v1/serial/connect` with your port.
3. `POST /api/v1/console/send` with `IN;` and a short `PU`/`PD` sequence at low force.
