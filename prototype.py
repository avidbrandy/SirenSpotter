from datetime import datetime
from pytz import timezone

import json
import requests
import telegram
import time


def get_update(length=10):

    # using 'length' we can pull as many as we want. Without the modifier the default is 50
    url = f'https://sfdlive.com/api/data?length={length}'
    response = requests.get(url)

    if response.status_code == 200:
        data = json.loads(response.content)['data']
        return data

    else:
        # Never been used so far
        print(f'Received status code {response.status_code} at {str(datetime.now())}')
        time.sleep(60)
        get_update(length)


def run_siren(reported):

    token = 'YOUR_BOT_TOKEN'  # get from @BotFather on Telegram
    bot = telegram.Bot(token=token)
    chat_id = YOUR_CHAT_ID  # your Telegram chat ID

    # pulls data from website api, then discards the Code Yellows.
    # Code Yellow means no lights/sirens, generally investigations and non-emergencies.
    data = [incident for incident in get_update() if incident['response_mode'] == 'Code Red']
    
    sodo_station = {'latitude' : 47.57458720, 
                    'longitude' : -122.32855150}

    for incident in data:

        units = incident['units_dispatched'].split(', ')
        for i, u in enumerate(units):
            units[i] = u.replace('*','')

        # R1 should be most common engine near the Siren Tavern
        # R1 assigned to station 14, SoDo District. latitude: 47.57458720, longitude: -122.32855150
        # check if R1 assigned to incident and incident is south of the station or west enough (North Admiral)
        if 'R1' in units and (float(incident['latitude']) < float(sodo_station['latitude']) 
                              or float(incident['longitude']) < -122.361496): # longitude set manually for North Admiral 

            if incident['active'] == 1:
                
                # if not already in reported list and incident starts with the letter F
                if incident['incident_number'] not in reported and incident['incident_number'][0] == 'F':
                    reported.append(incident['incident_number'])
                    bot.send_message(text=f"Siren Spotted at The Siren Tavern!\n\
https://sfdlive.com/?id={incident['incident_number']}", chat_id=chat_id)
                else:
                    pass

            # if incident is resolved and no longer active, remove it from our list (incident # and then address)
            elif incident['active'] == None:
                for i, r in enumerate(reported):
                    if incident['incident_number'] == r:
                        reported.pop(i)
    time.sleep(15) # this is just to pace the API calls


reported = [] # used to track which incidents have been broadcast by the TG bot
while True:
    
    now = datetime.now(timezone('US/Pacific'))
    if now.hour > 1 and now.hour < 11:
        time.sleep(60)
    else:
        run_siren(reported)
