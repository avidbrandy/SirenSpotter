from django.contrib import admin

from sirenspotter.models import Alert, Incident, Message, Station, Unit, User


admin.site.register(Alert)
admin.site.register(Incident)
admin.site.register(Message)
admin.site.register(Station)
admin.site.register(Unit)
admin.site.register(User)
