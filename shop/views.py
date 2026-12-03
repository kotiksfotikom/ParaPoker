from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers

from game.models import Transaction
from users.permissions import IsNotBanned

from shop.models import ShopItem, UserInventory
from shop.serializers import InventorySerializer, ShopItemSerializer


@extend_schema(
    tags=["shop"],
    summary="Список доступних товарів магазину",
    parameters=[
        OpenApiParameter(
            name="category",
            type=str,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Фільтр за категорією товару (наприклад: title, frame, name_color, bonus)",
        ),
    ],
)
class ItemListView(generics.ListAPIView):
    # GET /api/shop/items/?category=frame - доступні товари з фільтром за категорією

    serializer_class = ShopItemSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = ShopItem.objects.filter(is_available=True).order_by("price", "id")
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category=category)
        return queryset


@extend_schema(
    tags=["shop"],
    summary="Купити товар за жетони",
    request=None,
    responses={
        201: inline_serializer(
            name="BuyItemResponse",
            fields={
                "inventory": InventorySerializer(),
                "balance": serializers.IntegerField(),
            },
        ),
    },
)
class BuyItemView(APIView):
    # POST /api/shop/items/{id}/buy/ - купівля товару за жетони

    permission_classes = [IsAuthenticated, IsNotBanned]

    def post(self, request, pk):
        item = get_object_or_404(ShopItem, pk=pk, is_available=True)
        user = request.user

        # атомік транзакція для того щоб виконувалось тільки все разом
        with transaction.atomic():
            if user.balance < item.price:
                return Response(
                    {"detail": "Недостатньо жетонів."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # косметичні айтемки тільки 1 раз можна купити, а бонуски багато разів
            if item.category != "bonus" and UserInventory.objects.filter(user=user, item=item).exists():
                return Response(
                    {"detail": "Ви вже купили цей предмет."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user.balance -= item.price
            user.save(update_fields=["balance"])

            inventory = UserInventory.objects.create(user=user, item=item)

            Transaction.objects.create(
                user=user,
                amount=-item.price,
                type="shop_purchase",
                reference_id=inventory.id,
                description=f"Купівля: {item.name}",
            )

        return Response(
            {"inventory": InventorySerializer(inventory).data, "balance": user.balance},
            status=status.HTTP_201_CREATED,
        )


@extend_schema(
    tags=["shop"],
    summary="Інвентар гравця (косметика та невикористані бонуси)",
)
class InventoryView(generics.ListAPIView):   # куплені предмети без використаних

    serializer_class = InventorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            UserInventory.objects.filter(user=self.request.user)
            .exclude(item__category="bonus", is_used=True)
            .select_related("item")
            .order_by("-purchased_at", "-id")
        )
