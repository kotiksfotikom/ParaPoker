from rest_framework import serializers
from shop.models import ShopItem, UserInventory


class ShopItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShopItem
        fields = ("id", "name", "description", "category", "effect_code", "price")
        read_only_fields = fields


class InventorySerializer(serializers.ModelSerializer):
    item = ShopItemSerializer(read_only=True)

    class Meta:
        model = UserInventory
        fields = ("id", "item", "is_used", "purchased_at")
        read_only_fields = fields
