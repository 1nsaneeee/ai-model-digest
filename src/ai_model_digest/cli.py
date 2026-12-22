import argparse
from datetime import datetime, timezone, timedelta
import sys
import httpx
import yaml
from . import config, mailer
from .adapters.base import collect
from .renderer import render
from .snapshots import Snapshots


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/sources.yaml")
    parser.add_argument("--snapshots-dir", default="snapshots")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force-send", action="store_true")
    args = parser.parse_args(argv)
    try:
        cfg = config.load(args.config)
    except (yaml.YAMLError, OSError, KeyError, ValueError, AttributeError, TypeError):
        parser.error("Invalid source configuration")
    store = Snapshots(args.snapshots_dir)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat()
    with httpx.Client(timeout=30, follow_redirects=True) as client:
        report, pending = collect(client, cfg["sources"], store, now)
    message = render(report, cfg["subject_prefix"])
    if args.dry_run:
        print("Subject:", message[0], "\n", message[1])
        return 0
    if (report.mode == "bootstrap" or report.events or report.errors
            or args.force_send or cfg["send_when_empty"]):
        try:
            mailer.send(*message)
        except KeyError as exc:
            name = exc.args[0] if exc.args else None
            if name in ("GMAIL_ADDRESS", "RECIPIENT_EMAIL", "GMAIL_APP_PASSWORD"):
                print("SMTP missing environment variable:", name, file=sys.stderr)
            else:
                print("SMTP failure: KeyError", file=sys.stderr)
            return 1
        except (OSError, ValueError) as exc:
            print("SMTP failure:", type(exc).__name__, file=sys.stderr)
            return 1
    store.save(pending)
    return 0


if __name__ == "__main__":
    sys.exit(main())
