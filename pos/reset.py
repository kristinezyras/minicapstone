"""Reset sales to zero (used by the Dashboard button and by `manage.py reset_sales`)."""
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.db import connection, transaction

# The database refuses to delete paid orders. These 3 rules are switched off only for the
# few moments of the reset and are put back exactly as they were.
LOCKS = "('keep_paid_orders', 'item_locked_delete', 'addon_locked_delete')"


def count_orders():
    with connection.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM orders")
        return cur.fetchone()[0]


def make_backup(label="before-reset"):
    """Copy the whole database to the 'backups' folder. Returns the backup file's path."""
    folder = Path(settings.BASE_DIR) / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / f"tapcup-{label}-{datetime.now():%Y%m%d-%H%M%S}.db"
    import sqlite3
    connection.ensure_connection()
    dest = sqlite3.connect(target)
    try:
        connection.connection.backup(dest)
    finally:
        dest.close()
    return target


def reset_all_sales(backup_before=True, backup_after=False):
    """Delete ALL orders (menu, photos, categories, add-ons and the PIN are kept).
    Returns (number_of_orders_deleted, backup_path); backup_path is the backup made before the
    reset (or after it, when backup_before is False and backup_after is True), else None."""
    deleted = count_orders()
    backup = make_backup("before-reset") if backup_before else None
    with transaction.atomic(), connection.cursor() as cur:
        cur.execute(f"SELECT name, sql FROM sqlite_master WHERE type = 'trigger' AND name IN {LOCKS}")
        saved = cur.fetchall()
        if len(saved) != 3:
            raise RuntimeError("The database does not look as expected. Nothing was changed.")
        for name, _ in saved:
            cur.execute(f"DROP TRIGGER {name}")
        cur.execute("DELETE FROM order_item_addons")
        cur.execute("DELETE FROM order_items")
        cur.execute("DELETE FROM orders")
        cur.execute("DELETE FROM sqlite_sequence WHERE name = 'orders'")   # next order is #1 again
        for _, sql in saved:
            cur.execute(sql)
    if backup_after:
        backup = make_backup("after-reset")
    return deleted, backup
