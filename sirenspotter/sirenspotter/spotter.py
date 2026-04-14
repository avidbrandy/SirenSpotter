from sirenspotter.models import Alert, Incident, Location, Message, Station, Unit, User
from sirenspotter.settings import bot_token, map_api

from policepointer import pscraper

from datetime import datetime
from math import sqrt
from pytz import timezone

import asyncio
import json
import logging
import os
import requests
import telegram
import time

os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"


async def activate_user_alert(incident, alert):


    # this function uses the sirenbot logs. maybe should move the whole function over
    logging.basicConfig(filename='logs/sirenbot.log', filemode='a', level=logging.DEBUG, 
                    format="%(asctime)s %(levelname)-2s %(message)s")
    logger = logging.getLogger("activate_user_alert")

    logger.info(f"Activating Alert {incident['incident_number']} for User {alert.user._id}")

    try:
        # Unit ETAs
        unit_ids = [_unit.strip("*") for _unit in incident['unit_status'].keys()]
        units_text = ''


        for unit_id in unit_ids:

            # requests directions for ETA from google maps
            unit = Unit.objects.get(_id=unit_id)
            params = {"origin": f"{unit.station.latitude}, {unit.station.longitude}",
                      "destination": f"{incident['latitude']}, {incident['longitude']}",
                      "key": map_api}
            url = "https://maps.googleapis.com/maps/api/directions/json?"
            response = requests.get(url, params=params)

            if response.status_code != 200:
                print(f"Status Code {response.status_code}")
            else:
                data = json.loads(response.content)
                eta = data["routes"][0]["legs"][0]["duration"]["text"]
                incident_unit_id = [u for u in incident['unit_status'].keys() if unit_id in u][0]
                units_text += f"{incident_unit_id}:\ndispatched: {incident['unit_status'][incident_unit_id]['dispatched']}\nETA: {eta}\n\n"

        # notifies Users if Siren is nearby their location
        asyncio.run(bot.send_message(text=f"Siren Spotted:\n{incident['address']}\n\nThis is near your alert at:\n{alert.location.address}\n\nIncident Type:\n{incident['type']}\n\nVehicles Dispatched: {incident['total_units_dispatched']}\n\n{units_text}https://sfdlive.com/?id={incident['incident_number']}", chat_id=alert.user._id))

        asyncio.run(bot.send_location(latitude=incident['latitude'], longitude=incident['longitude'], chat_id=alert.user._id))
        logger.debug (f" Alert {alert._id} sent to User {alert.user._id}")
    except:
        logger.error(f"Failure to send Alert {alert._id} to User {alert.user._id}")


def check_alert(incident, reported):

    if type(incident) != dict:
        print(incident)
        return
    elif 'incident_number' not in incident.keys():
        print(incident)
        return

    for alert in alerts: # Alerts are held in global and updated every 15 min

#        if incident['incident_number'] not in reported and incident['incident_number'][0] == 'F':
        if incident['incident_number']:
            if incident['incident_number'][0] == 'F':
                # if latitude and longitude are both within about 1 street of the alert's location
                if abs(incident['latitude'] - alert.location.latitude) < 0.0013 \
                  and abs(incident['longitude'] - alert.location.longitude) < 0.002:

                    asyncio.run(activate_user_alert(incident, alert))

    # if the truck is going to pass the tavern, and someone has an alert set up that would also go off from
    # the same incident, then the function run_siren() will report the incident, not check_alert()
#   truck_passes_tavern = check_if_truck_passes_tavern(incident)
#    if not truck_passes_tavern:
#        reported.append(incident['incident_number'])
    reported.append(incident['incident_number'])

    return reported


def get_update(length=16):

    # using 'length' we can pull as many as we want. Without the modifier the default is 50
    url = f'https://sfdlive.com/api/data?length={length}'
    try:
        response = requests.get(url)
    except:
        time.sleep(30)
        data = get_update(length)
        return data
    if response.status_code == 200:
        data = json.loads(response.content)['data']

    else:
        # Never been used so far
        print(f'Received status code {response.status_code} at {str(datetime.now())}')
        time.sleep(60)
        data = get_update(length)
    return data


def record_incident(_incident):

    # takes incidents from API calls and converts them into database Incidents

    table = {'id':'_id',
        'address':'address',
        'type':'_type',
        'latitude':'latitude',
        'longitude':'longitude',
        'incident_number':'incident_number',
        'incident_id':'incident_id',
        'total_units_dispatched':'total_units_dispatched',
        'response_type_code':'response_type_code',
        'original_response_type_code':'original_response_type_code',
        'active':'active',
        'alarm':'alarm',
        'zoning':'zoning',
        'name':'name',
        'lotsqft':'lotsqft',
        'prop_units':'prop_units',
        'buildings':'buildings',
        'construction_class':'construction_class',
        'year_built':'year_built',
        'stories':'stories',
        'building_sqft':'building_sqft',
        'sprinklers':'sprinklers',
        'elevators':'elevators',
        'description':'description',
        'description_clean':'description_clean',
        'type_clean':'type_clean',
        'response_type':'response_type',
        'response_mode':'response_mode',
        'area':'area',
        'unit_status':'unit_status'}

    _id = int(_incident['id'])
    _dt = timezone('US/Pacific').localize(datetime.fromisoformat(_incident['datetime']))

    record = Incident.objects.filter(_id=_id)
    if record:
        #record = record[0]
        return
    else:
        record = Incident(_id=_id, datetime=_dt)
        new = True

    if 'new' in locals():
        for _incident_attribute in table.keys():

            if _incident[_incident_attribute]:
                record.__setattr__(table[_incident_attribute],_incident[_incident_attribute])

        record.latitude = float(_incident['latitude'])
        record.longitude = float(_incident['longitude'])
        record.total_units_dispatched = int(_incident['total_units_dispatched'])

        if _incident['sprinklers']:
            if _incident['sprinklers'].upper() == 'YES':
                record.sprinklers = True
            elif _incident['sprinklers'].upper() == 'NO':
                record.sprinklers = False
            else:
                record.sprinklers = None
        if _incident['elevators']:
            if _incident['elevators'].upper() == 'YES':
                record.elevators = True
            elif _incident['elevators'].upper() == 'NO':
                record.elevators = False
            else:
                record.elevators = None
        record.save()

        # adds the Units assigned to each task. If unit doesn't exist, it creates them in database
        if _incident["primary_unit"]:
            primary_unit = Unit.objects.get_or_create(_id=_incident['primary_unit'])[0]
            record.primary_unit = primary_unit
        for _unit in _incident['units_dispatched'].split(', '):
            _unit_id = _unit.replace('*','')
            unit, _new = Unit.objects.get_or_create(_id=_unit_id)
            record.units_dispatched.add(unit)
            if _new:
                print(f'Identified new Unit: {unit._id}')
        record.save()
        return
    


def report_incident_closed(incident):

    # sends a personal notification to Users who have an Alert set up for the location
    # to let them know the incident is no longer active
    for alert in alerts:
        if abs(incident['latitude'] - alert.location.latitude) < 0.0013 \
          and abs(incident['longitude'] - alert.location.longitude) < 0.002:
                bot.send_message(text=f"Incident {incident['incident_number']} is now closed:\n\n{incident['address']}", chat_id=alert.user._id)


def run_siren(reported: list):

    # pulls data from website api, then discards the Code Yellows.
    # Code Yellow means no lights/sirens, generally investigations and non-emergencies.

    # first add all incidents to database
    data = [incident for incident in get_update()]
    for incident in data:
        record_incident(incident)

    data = [incident for incident in data if incident['response_mode'] == 'Code Red']

    for incident in data:
        
        if incident['active'] == 1 and incident['incident_number'] not in reported:

            reported = check_alert(incident, reported) # checks against User Alerts and notifies if needed

#            truck_passes_tavern = check_if_truck_passes_tavern(incident)
#            if truck_passes_tavern:

#                activate_siren(incident)
#                reported.append(incident['incident_number'])

        # if incident is resolved and no longer active, remove it from our list (incident # and then address)
        elif incident['active'] == None:
            if incident['incident_number'] in reported:
                report_incident_closed(incident)
                reported.remove(incident['incident_number'])
        
    time.sleep(20) # this is just to pace the API calls
    return reported

"""
def check_if_truck_passes_tavern(incident):

    sodo_station = {'latitude' : 47.57458720, 'longitude' : -122.32855150}
    units = incident['units_dispatched'].split(', ')
    for i, u in enumerate(units):
        units[i] = u.replace('*','')
    # R1 should be most common engine near the Siren Tavern
    # R1 assigned to station 14, SoDo District. latitude: 47.57458720, longitude: -122.32855150
    # check if R1 assigned to incident and incident is south of the station or west enough (North Admiral)
    if 'R1' in units and (float(incident['latitude']) < float(sodo_station['latitude']) 
                          or (float(incident['longitude']) < -122.361496 and float(incident['latitude']) < 47.595969)):

        now = datetime.now(timezone('US/Pacific'))
        if incident['active'] == 1 and incident['address'] != '3224 4th Ave S' and (now.hour > 10 or now.hour < 2):

            if incident['incident_number'][0] == 'F':
                return True
    return False
"""

reported = [] # used to track which incidents have been broadcast by the TG bot
bot = telegram.Bot(token=bot_token)
cycles = 0
alerts = Alert.objects.filter(active=True)

while True:

    reported = run_siren(reported)
    cycles += 1
    if cycles % 50 == 0: # every 15-20 minutes, update the list of Alerts
        alerts = Alert.objects.filter(active=True)

        # run SPD scrape
#        pscraper.process_spd_update(pscraper.get_spd_update())
    
