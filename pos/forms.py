"""Form for adding a new menu item (name, category, price, picture)."""
from decimal import Decimal, InvalidOperation

from django import forms

from .models import Category, MenuItem

MAX_PHOTO_BYTES = 5 * 1024 * 1024


def image_type(data):
    """Return 'png', 'jpg' or 'webp' from the file's first bytes, or None if it is not a picture."""
    if data.startswith(b"\x89PNG"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def menu_categories():
    """Categories a menu item can belong to ("Add ons" is only for add-ons, not menu items)."""
    return Category.objects.exclude(name__iexact="Add ons").order_by("pk")


def clean_category_name(raw, exclude_pk=None):
    name = " ".join((raw or "").split())
    if not name:
        raise forms.ValidationError("Please type the category name.")
    if len(name) > 40:
        raise forms.ValidationError("That name is too long (40 letters at most).")
    others = Category.objects.filter(name__iexact=name)
    if exclude_pk:
        others = others.exclude(pk=exclude_pk)
    if others.exists():
        raise forms.ValidationError(f"There is already a category called “{name}”.")
    return name


class NewMenuItemForm(forms.Form):
    name = forms.CharField(
        label="Menu name", max_length=60,
        widget=forms.TextInput(attrs={"placeholder": "e.g. Caramel Macchiato", "autofocus": True}),
        error_messages={"required": "Please type the name of the drink."})
    category = forms.ModelChoiceField(
        label="Category", queryset=Category.objects.none(), empty_label="Choose a category…",
        error_messages={"required": "Please choose a category."})
    price = forms.CharField(
        label="Price (₱)", max_length=10,
        widget=forms.TextInput(attrs={"placeholder": "e.g. 180", "inputmode": "decimal"}),
        error_messages={"required": "Please type the price."})
    photo = forms.FileField(
        label="Picture", allow_empty_file=False,
        widget=forms.ClearableFileInput(attrs={"accept": ".jpg,.jpeg,.png,.webp,image/*"}),
        error_messages={"required": "Please choose a picture.", "empty": "That file is empty."})

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = menu_categories()

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if not name:
            raise forms.ValidationError("Please type the name of the drink.")
        if MenuItem.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError(f"“{name}” is already on the menu. Please use a different name.")
        return name

    def clean_price(self):
        raw = self.cleaned_data["price"].replace("₱", "").replace(",", "").strip()
        try:
            pesos = Decimal(raw)
        except InvalidOperation:
            raise forms.ValidationError("Type the price as a number, like 180 or 185.50.")
        if not pesos.is_finite() or pesos <= 0:
            raise forms.ValidationError("The price must be more than 0.")
        if pesos > 100000:
            raise forms.ValidationError("That price looks too high. Please check it.")
        centavos = pesos * 100
        if centavos != centavos.to_integral_value():
            raise forms.ValidationError("Use at most 2 decimal places, like 185.50.")
        return int(centavos)

    def clean_photo(self):
        upload = self.cleaned_data["photo"]
        if upload.size > MAX_PHOTO_BYTES:
            raise forms.ValidationError("That picture is too big. Please use one that is 5 MB or smaller.")
        data = upload.read()
        ext = image_type(data)
        if not ext:
            raise forms.ValidationError("That file is not a picture. Please choose a JPG, PNG or WEBP file.")
        self.photo_data, self.photo_ext = data, ext
        return upload
