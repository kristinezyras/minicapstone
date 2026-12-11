"""Models for the existing tapcup.db tables (managed=False: Django never alters them)."""
from django.db import models


class User(models.Model):
    user_id = models.AutoField(primary_key=True)
    name = models.TextField()
    role = models.TextField()
    pin_salt = models.TextField(null=True)
    pin_hash = models.TextField(null=True)
    failed_attempts = models.IntegerField(default=0)
    locked_until = models.DateTimeField(null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        managed = False
        db_table = "users"


class Category(models.Model):
    category_id = models.AutoField(primary_key=True)
    name = models.TextField()
    is_drink = models.BooleanField()

    def __str__(self):
        return self.name

    class Meta:
        managed = False
        db_table = "categories"


class MenuItem(models.Model):
    item_id = models.AutoField(primary_key=True)
    category = models.ForeignKey(Category, models.DO_NOTHING)
    name = models.TextField()
    price_centavos = models.IntegerField()
    image_path = models.TextField(null=True)
    is_available = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    class Meta:
        managed = False
        db_table = "menu_items"


class Addon(models.Model):
    addon_id = models.AutoField(primary_key=True)
    name = models.TextField()
    price_centavos = models.IntegerField()
    is_available = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    class Meta:
        managed = False
        db_table = "addons"
