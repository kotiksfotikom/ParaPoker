from django.contrib import admin

from .models import ShopItem, UserInventory

admin.site.register(ShopItem)
admin.site.register(UserInventory)
