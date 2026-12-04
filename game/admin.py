from django.contrib import admin

from .models import Bet, Event, Round, Transaction

admin.site.register(Round)
admin.site.register(Event)
admin.site.register(Bet)
admin.site.register(Transaction)
