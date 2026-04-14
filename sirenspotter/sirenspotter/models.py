from django.db import models
from django.utils import timezone

#from simple_history.models import HistoricalRecords


class Alert(models.Model):

    # used to set up custom alerts for Incidents
    _id = models.CharField(primary_key=True, max_length=165, help_text='{Alert.user._id}-{Alert.location.address}')
    location = models.ForeignKey('Location', related_name='alerts', on_delete=models.CASCADE)
    user = models.ForeignKey('User', related_name='alerts', on_delete=models.CASCADE)
    active = models.BooleanField(default=True)


class Incident(models.Model):


    # Used in both SFD and SPD
    _id = models.IntegerField(primary_key=True, help_text="(caseID) field for SPD. ")
    address = models.CharField(max_length=150, help_text="(addressblock) for SPD incidents")
    _type = models.CharField(max_length=100, help_text="calltype for SPD")
    datetime = models.DateTimeField(help_text="for SPD, this is the time the call came in, calldatetime")
    latitude = models.FloatField(help_text="\'X\' for a SPD event. Not actually Latitude, but ESRI coordinates. Figure it out later")
    longitude = models.FloatField(help_text="\'Y\' for a SPD event. Not actually Latitude, but ESRI coordinates. Figure it out later")
    
    # Only used in SFD Incidents
    incident_number = models.CharField(blank=True, null=True, max_length=10, help_text="Starts with an F if SFD.")
    incident_id = models.CharField(blank=True, null=True, max_length=10)
    total_units_dispatched = models.IntegerField(null=True)
    response_type_code = models.CharField(blank=True, null=True, max_length=20)
    original_response_type_code = models.CharField(blank=True, null=True, max_length=20)
    units_dispatched = models.ManyToManyField('Unit', related_name='incidents')
    primary_unit = models.ForeignKey('Unit', null=True, related_name='incidents_as_primary', on_delete=models.PROTECT)
    active = models.BooleanField(null=True)
    alarm = models.CharField(blank=True, max_length=20)
    zoning = models.CharField(blank=True, max_length=100)
    name = models.TextField(blank=True)
    lotsqft = models.CharField(blank=True, max_length=20)
    prop_units = models.CharField(blank=True, max_length=10)
    buildings = models.CharField(blank=True, max_length=10)
    construction_class = models.CharField(blank=True, max_length=50)
    year_built = models.CharField(blank=True, max_length=10)
    stories = models.CharField(blank=True, max_length=10)
    building_sqft = models.CharField(blank=True, max_length=20)
    sprinklers = models.BooleanField(null=True)
    elevators = models.BooleanField(null=True)
    description = models.CharField(blank=True, max_length=100)
    description_clean = models.CharField(blank=True, max_length=100)
    type_clean = models.CharField(blank=True, max_length=40)
    response_type = models.CharField(blank=True, max_length=20)
    response_mode = models.CharField(blank=True, max_length=20)
    area = models.CharField(blank=True, max_length=50)
    unit_status = models.TextField(blank=True)

    # Only used in SPD Incidents
    cadeventnum = models.CharField(blank=True, null=True, max_length=20)
    orig_time_queued = models.DateTimeField(null=True)
    call_category = models.CharField(blank=True, null=True, max_length=100)
    mir_code = models.CharField(blank=True, null=True, max_length=16)
    precinct = models.CharField(blank=True, null=True, max_length=16)
    beat = models.CharField(blank=True, null=True, max_length=8)
    
    

class Location(models.Model):

    address = models.CharField(primary_key=True, max_length=200)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    place_id = models.TextField(blank=True, help_text='place_id from google maps api')
    global_code = models.CharField(blank=True, max_length=150, help_text='global_code from google maps api')
    street_number = models.IntegerField(null=True, blank=True)
    street_name = models.CharField(blank=True, max_length=100)
    city = models.CharField(blank=True, max_length=50)
    county = models.CharField(blank=True, max_length=50)
    country = models.CharField(blank=True, max_length=60)
    postal_code = models.CharField(blank=True, max_length=10)
    
    
class Message(models.Model):

    update_id = models.BigIntegerField(primary_key=True, help_text='used for bots to track most recent events')
    message_id = models.BigIntegerField(null=True)
    chat_id = models.BigIntegerField(help_text='for private chats, this is the same as the User._id of the receiver')
    receiver = models.ForeignKey('User', null=True, related_name='messages_received', on_delete=models.PROTECT)
    sender = models.ForeignKey('User', related_name='messages_sent', on_delete=models.PROTECT)
    text = models.TextField(blank=True)
    timestamp = models.DateTimeField()



class Station(models.Model):

    station = models.CharField(max_length=3, help_text='usually the number of the Station, though a few have letter designations')
    name = models.CharField(max_length=40, help_text='usually the neighborhood served by the Station')
    address = models.CharField(max_length=40)
    battalion = models.IntegerField()
    latitude = models.FloatField()
    longitude = models.FloatField()
    is_fire = models.BooleanField(null=True, help_text="True if part of SFD")
    is_police = models.BooleanField(null=True, help_text="True if part of SPD")


class Unit(models.Model):

    # Vehicles
    _id = models.CharField(primary_key=True, max_length=30)
    station = models.ForeignKey(Station, null=True, related_name='units', on_delete=models.CASCADE)
    reserve = models.BooleanField(default=0, help_text='in station metadata, unit will be listed under \'reserver\' instead')
    is_fire = models.BooleanField(null=True, help_text="True if part of SFD")
    is_police = models.BooleanField(null=True, help_text="True if part of SPD")


class User(models.Model):
    
    # TG User Accounts
    _id = models.BigIntegerField(primary_key=True, help_text='This is the chat_id of personal chat')
    username = models.CharField(blank=True, max_length=64)
    first_name = models.CharField(blank=True, max_length=64)
    last_name = models.CharField(blank=True, max_length=64)
    is_bot = models.BooleanField(default=0)
    map_requests = models.IntegerField(default=0, help_text='how many times the user has cost us google map requests')
    
    
