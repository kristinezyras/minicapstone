import json
from datetime import datetime, timedelta
from functools import wraps

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import DatabaseError, connection, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import reset
from .forms import NewMenuItemForm, clean_category_name, image_type, menu_categories
from .models import Addon, Category, MenuItem, User
from .pins import check_pin

MAX_TRIES, LOCK_SECONDS = 5, 60


def rows(sql, params=()):
    with connection.cursor() as cur:
        cur.execute(sql, params)
        names = [c[0] for c in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]


def home_for(user):
    return "dashboard" if user.role == "admin" else "order"


def daily_number(order_id):
    """Order number shown to people: starts again at 1 every day."""
    return rows(
        "SELECT COUNT(*) AS n FROM orders a JOIN orders b ON date(a.paid_at) = date(b.paid_at) "
        "AND a.order_id <= b.order_id WHERE b.order_id = %s", [order_id])[0]["n"]


def login_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            user = User.objects.filter(pk=request.session.get("user_id"), is_active=True).first()
            if not user:
                return redirect("welcome")
            if roles and user.role not in roles:
                return redirect(home_for(user))
            request.pos_user = user
            return view(request, *args, **kwargs)
        return wrapper
    return decorator


def sign_in(request, user):
    request.session.flush()
    request.session["user_id"] = user.pk
    return redirect(home_for(user))


def welcome(request):
    return render(request, "pos/welcome.html")


@require_POST
def staff_login(request):
    return sign_in(request, User.objects.filter(role="staff", is_active=True).first())


def admin_pin(request):
    error = ""
    if request.method == "POST":
        user = User.objects.filter(role="admin", is_active=True).first()
        now = datetime.now()
        if user.locked_until and user.locked_until > now:
            error = "Too many wrong tries. Wait a minute."
        elif check_pin(request.POST.get("pin", ""), user.pin_salt, user.pin_hash):
            User.objects.filter(pk=user.pk).update(failed_attempts=0, locked_until=None)
            return sign_in(request, user)
        else:
            tries = user.failed_attempts + 1
            locked = now + timedelta(seconds=LOCK_SECONDS) if tries >= MAX_TRIES else None
            User.objects.filter(pk=user.pk).update(
                failed_attempts=0 if locked else tries, locked_until=locked)
            error = "Too many wrong tries. Wait a minute." if locked else "Wrong PIN. Try again."
    return render(request, "pos/pin.html", {"error": error})


def forgot(request):
    return render(request, "pos/forgot.html")


@require_POST
def logout(request):
    request.session.flush()
    return redirect("welcome")


def save_order(user, lines, order_type):
    """Create and pay an order. Prices always come from the database, not the browser."""
    with transaction.atomic(), connection.cursor() as cur:
        cur.execute("INSERT INTO orders (cashier_id, order_type) VALUES (%s, %s)",
                    [user.pk, order_type])
        order_id = cur.lastrowid
        for line in lines:
            item = MenuItem.objects.select_related("category").get(pk=line["item"])
            drink = item.category.is_drink
            cur.execute(
                "INSERT INTO order_items (order_id, item_id, size, sugar_level, ice_level, "
                "unit_price_centavos) VALUES (%s, %s, %s, %s, %s, %s)",
                [order_id, item.pk,
                 line["size"] if drink else None,
                 int(line["sugar"]) if drink else None,
                 line["ice"] if drink else None,
                 item.price_centavos])
            line_id = cur.lastrowid
            for addon in Addon.objects.filter(pk__in=line["addons"] if drink else []):
                cur.execute("INSERT INTO order_item_addons VALUES (%s, %s, %s)",
                            [line_id, addon.pk, addon.price_centavos])
        cur.execute("UPDATE orders SET status = 'preparing' WHERE order_id = %s", [order_id])
    return order_id


@login_required("staff")
def order(request):
    if request.method == "POST":
        try:
            lines = json.loads(request.POST.get("cart", "[]"))
            if not lines:
                raise ValueError("empty cart")
            order_type = "take_out" if request.POST.get("take_out") == "1" else "dine_in"
            order_id = save_order(request.pos_user, lines, order_type)
            messages.success(request, f"Order #{daily_number(order_id)} paid and sent to the queue.")
        except (ValueError, KeyError, TypeError, MenuItem.DoesNotExist, DatabaseError):
            messages.error(request, "The order was not saved. Please try again.")
        return redirect("order")

    items = list(MenuItem.objects.filter(is_active=True).select_related("category").order_by("pk"))
    for item in items:
        item.price = item.price_centavos / 100
    addons = Addon.objects.filter(name__in=["Pearls", "Pudding"],
                                  is_available=True).order_by("pk")
    return render(request, "pos/order.html", {
        "user": request.pos_user, "items": items, "addons": addons,
        "categories": Category.objects.filter(
            Q(pk__lte=4) | Q(is_drink=True) | Q(menuitem__is_active=True)).distinct().order_by("pk"),
    })


@login_required("staff")
def queue(request):
    orders = {}
    for r in rows("SELECT * FROM v_queue"):
        o = orders.setdefault(r["order_id"], {
            "id": r["order_id"], "number": daily_number(r["order_id"]), "status": r["status"], "type": r["order_type"],
            "paid": datetime.fromisoformat(str(r["paid_at"])), "lines": [], "count": 0})
        r["addon_list"] = r["addons"].split(", ") if r["addons"] else []
        o["old"] = o["paid"].date() < datetime.now().date()
        o["lines"].append(r)
        o["count"] += r["quantity"]
    columns = [
        {"title": "Preparing", "icon": "⏱", "orders": [o for o in orders.values() if o["status"] == "preparing"]},
        {"title": "Ready", "icon": "✓", "orders": [o for o in orders.values() if o["status"] == "ready"]},
    ]
    return render(request, "pos/queue.html", {"user": request.pos_user, "columns": columns})


@require_POST
@login_required("staff")
def queue_action(request, order_id, action):
    with transaction.atomic(), connection.cursor() as cur:
        if action == "ready":
            cur.execute("UPDATE order_items SET is_made = 1 WHERE order_id = %s AND EXISTS "
                        "(SELECT 1 FROM orders WHERE order_id = %s AND status = 'preparing')",
                        [order_id, order_id])
            cur.execute("UPDATE orders SET status = 'ready' WHERE order_id = %s AND status = 'preparing'",
                        [order_id])
        elif action == "done":
            cur.execute("UPDATE orders SET status = 'completed' WHERE order_id = %s AND status = 'ready'",
                        [order_id])
    return redirect("queue")


@login_required("admin")
def photos(request):
    if request.method == "POST":
        item = get_object_or_404(MenuItem, pk=request.POST.get("item"))
        upload = request.FILES.get("photo")
        data = upload.read() if upload and upload.size <= 5 * 1024 * 1024 else b""
        ext = image_type(data)
        if ext:
            path = f"menu/{item.pk}-{int(datetime.now().timestamp())}.{ext}"
            default_storage.save(path, ContentFile(data))
            if item.image_path:
                default_storage.delete(item.image_path)
            MenuItem.objects.filter(pk=item.pk).update(image_path=path)
            messages.success(request, f"Photo saved for {item.name}.")
        else:
            messages.error(request, "Use a JPG, PNG or WEBP picture, 5 MB or smaller.")
        return redirect("photos")
    return render(request, "pos/photos.html", {
        "user": request.pos_user, "items": MenuItem.objects.filter(is_active=True).order_by("pk")})


@login_required("admin")
def add_item(request):
    """Admin: add a new menu item with its picture. It shows on the order screen right away."""
    form = NewMenuItemForm(request.POST or None, request.FILES or None)
    if request.method == "POST":
        if form.is_valid():
            data = form.cleaned_data
            saved_path = None
            try:
                with transaction.atomic():
                    item = MenuItem.objects.create(
                        category=data["category"], name=data["name"],
                        price_centavos=data["price"], is_available=True, is_active=True)
                    saved_path = default_storage.save(
                        f"menu/{item.pk}-{int(datetime.now().timestamp())}.{form.photo_ext}",
                        ContentFile(form.photo_data))
                    MenuItem.objects.filter(pk=item.pk).update(image_path=saved_path)
            except (DatabaseError, OSError):
                if saved_path:
                    default_storage.delete(saved_path)
                messages.error(request, "Sorry, the new menu could not be saved. Please try again.")
            else:
                messages.success(request, f"“{item.name}” was added to the menu. You can add another one below.")
                return redirect("add_item")
        else:
            messages.error(request, "Please fix the highlighted items and try again.")
    recent = list(MenuItem.objects.filter(is_active=True).order_by("-pk")[:6])
    for i in recent:
        i.price = i.price_centavos / 100
    return render(request, "pos/add_item.html", {
        "user": request.pos_user, "form": form, "recent": recent, "categories": menu_categories()})


@require_POST
@login_required("admin")
def category_add(request):
    try:
        name = clean_category_name(request.POST.get("name"))
    except ValidationError as e:
        messages.error(request, e.messages[0])
    else:
        is_drink = request.POST.get("kind") != "food"
        Category.objects.create(name=name, is_drink=is_drink)
        messages.success(request, f"Category “{name}” was added. You can now choose it when adding a menu.")
    return redirect("add_item")


@require_POST
@login_required("admin")
def category_rename(request, category_id):
    cat = get_object_or_404(Category, pk=category_id)
    try:
        name = clean_category_name(request.POST.get("name"), exclude_pk=cat.pk)
    except ValidationError as e:
        messages.error(request, e.messages[0])
    else:
        Category.objects.filter(pk=cat.pk).update(name=name)
        messages.success(request, f"Category renamed to “{name}”.")
    return redirect("add_item")


@login_required("admin")
def reset_sales(request):
    """Admin: delete all sales history after typing RESET. A backup is saved first."""
    if request.method == "POST":
        if request.POST.get("confirm", "").strip() != "RESET":
            messages.error(request, "Nothing was deleted. You must type RESET (in capital letters) to confirm.")
            return redirect("reset_sales")
        try:
            deleted, backup = reset.reset_all_sales()
        except (RuntimeError, DatabaseError, OSError):
            messages.error(request, "The reset did not work, so nothing was deleted.")
            return redirect("reset_sales")
        messages.success(request, f"Sales reset to 0 ({deleted} order{'s' if deleted != 1 else ''} deleted). "
                                  f"A backup was saved in the “backups” folder: {backup.name}")
        return redirect("dashboard")
    return render(request, "pos/reset_sales.html", {"user": request.pos_user, "orders": reset.count_orders()})


# Paid drinks only (cancelled and voided orders are left out)
DRINKS = (
    "FROM v_sales s JOIN order_items i USING (order_id) JOIN menu_items m USING (item_id) "
    "JOIN categories c USING (category_id) WHERE c.is_drink = 1 "
)
THIS_WEEK = ("AND date(s.paid_at) BETWEEN date('now','localtime','weekday 0','-6 days') "
             "AND date('now','localtime','weekday 0') ")
TODAY = "AND date(s.paid_at) = date('now','localtime') "

@login_required("admin")
def dashboard(request):
    period = "daily" if request.GET.get("period") == "daily" else "weekly"
    totals = rows(f"SELECT * FROM v_dashboard_{period}")[0]
    in_period = THIS_WEEK if period == "weekly" else TODAY
    totals["drinks"] = rows("SELECT IFNULL(SUM(i.quantity), 0) AS n " + DRINKS + in_period)[0]["n"]
    per_day = {r["day"]: r["n"] for r in rows(
        "SELECT date(s.paid_at) AS day, SUM(i.quantity) AS n " + DRINKS + THIS_WEEK + "GROUP BY 1")}
    days = rows("SELECT * FROM v_orders_per_day")   # gives Monday to Sunday of this week
    for d in days:
        d["drinks"] = per_day.get(str(d["day"]), 0)
    busiest = max(days, key=lambda d: d["drinks"])
    # y-axis: 5 equal steps, rounded up to a tidy number
    top = 10
    while top < busiest["drinks"]:
        top = top * 5 // 2 if str(top).startswith("2") else top * 2
    for d in days:
        d["height"] = round(d["drinks"] * 100 / top, 2)
        d["busiest"] = d["drinks"] > 0 and d["drinks"] == busiest["drinks"]
    if period == "weekly":
        best = rows("SELECT * FROM v_best_sellers_weekly")
    else:
        best = rows(
            "SELECT m.name AS name, SUM(i.quantity) AS sold FROM v_sales s "
            "JOIN order_items i USING (order_id) JOIN menu_items m USING (item_id) "
            "WHERE date(s.paid_at) = date('now','localtime') "
            "GROUP BY m.item_id ORDER BY sold DESC, m.name LIMIT 5")
    full = dict(zip("Mon Tue Wed Thu Fri Sat Sun".split(),
                    "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()))
    return render(request, "pos/dashboard.html", {
        "user": request.pos_user, "period": period, "totals": totals, "days": days,
        "ticks": [top * i // 5 for i in range(5, -1, -1)], "best": best,
        "busiest": busiest, "busiest_name": full[busiest["day_name"]],
    })
