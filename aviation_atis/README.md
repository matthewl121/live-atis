# Django Aviation ATIS Dashboard

Displays current digital ATIS for configured airports (default KBOI), records report history,
and logs changes. ATIS data is provided by ATIS Relay.

## Setup

```bash
python -m venv venv
source venv/bin/activate              # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Add your ATIS Relay API key to .env
python manage.py migrate
python manage.py poll_atis            # initial fetch
python manage.py runserver
```

Open http://127.0.0.1:8000/

## Airport list

Edit `WATCH_AIRPORTS` in `.env` as comma-separated ICAO codes, e.g.
`KBOI,KSEA,KPDX`.

## Automatic polling

Run a poll every minute using cron (Linux/macOS):

```cron
* * * * * cd /path/to/aviation_atis && /path/to/aviation_atis/venv/bin/python manage.py poll_atis >> /path/to/aviation_atis/poller.log 2>&1
```

Or use a scheduler on Windows to run `python manage.py poll_atis` every minute.

The dashboard itself refreshes its display every 60 seconds. The poller updates the database
and only logs a new report when its content/code changes.

**Important:** This data is unofficial and not for operational use. Confirm ATIS on the
appropriate frequency before flight. Provide visible attribution to ATIS Relay as required
by its API terms.


## Continuous automatic polling (no cron needed)

Run this in a dedicated terminal or as a service:

```bash
python manage.py atis_daemon
```

It polls every 5 minutes by default, continues running, and logs changed/unchanged
reports. Stop it with Ctrl+C.

Custom interval (minimum 60 seconds):

```bash
python manage.py atis_daemon --interval 120
python manage.py atis_daemon --airport KBOI --interval 300
```

For a production host, use systemd to keep it alive after logout/reboot. Example
`/etc/systemd/system/atis-poller.service` (adjust paths and user):

```ini
[Unit]
Description=Django ATIS Poller
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=/path/to/aviation_atis
ExecStart=/path/to/aviation_atis/venv/bin/python manage.py atis_daemon --interval 300
Restart=always
RestartSec=10
User=YOUR_USERNAME

[Install]
WantedBy=multi-user.target
```

Then:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now atis-poller
sudo systemctl status atis-poller
journalctl -u atis-poller -f
```
