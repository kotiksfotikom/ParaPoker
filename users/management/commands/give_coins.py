from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

User = get_user_model()


class Command(BaseCommand):
    help = "Додає жетони гравцеві: python manage.py give_coins <username> <amount>"

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("amount", type=int)

    def handle(self, *args, **options):
        user = User.objects.filter(username=options["username"]).first()

        user.balance += options["amount"]
        user.save(update_fields=["balance"])
        self.stdout.write(self.style.SUCCESS(f"{user.username}: тепер {user.balance} жетонів."))
