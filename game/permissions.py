from rest_framework import permissions


class IsRoundCreator(permissions.BasePermission):
    message = "Лише ведучий (автор) раунду може виконувати цю дію."

    def has_object_permission(self, request, view, obj):
        return obj.creator == request.user
