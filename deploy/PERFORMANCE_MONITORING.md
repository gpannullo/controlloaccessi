# Monitoraggio performance

Il progetto include `deploy/diagnostics/monitor-performance.sh`, che raccoglie
CPU/load, memoria, swap, disco, I/O, risposta Django, PostgreSQL, Gunicorn e
connessioni Nginx. I dati sono salvati in CSV compressi dopo la rotazione e
conservati per 14 giorni.

Installazione sul server:

```bash
sudo install -m 755 deploy/diagnostics/monitor-performance.sh \
  /var/www/controlloaccessi/app/deploy/diagnostics/monitor-performance.sh
sudo install -m 644 deploy/systemd/controlloaccessi-performance.service \
  /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now controlloaccessi-performance.service
```

Verifica:

```bash
sudo systemctl status controlloaccessi-performance.service
sudo tail -f /var/log/controlloaccessi/performance/performance-$(date +%F).csv
```

Per fermare la raccolta:

```bash
sudo systemctl disable --now controlloaccessi-performance.service
```
