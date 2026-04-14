from sirenspotter.models import Incident
from policepointer.proxies import get_url

from datetime import datetime
from pytz import timezone
from random import randint

import json
#import requests
import time


def cron_job():

    # this is to automate the cronjob for the 24-hr map scrape (process_spd_update(get_spd_update()))
    time.sleep(randint(1, 7200))
    process_spd_update(get_spd_update())
    exit


def get_spd_update():

    url = "https://utility.arcgis.com/usrsvcs/servers/53ebf34ed0c740c0b3216ab1723fa51e/rest/services/SPD_SECURE/911IncidentResponses_20220217/MapServer/0/query"

    params = {'f': 'json',
    # 'geometry': '{"xmin":-13619243.951738995,"ymin":6026906.806230988,"xmax":-13540972.434774995,"ymax":6105178.32319499}',
     'orderByFields': 'caseID',
     'outFields': '*',
    # 'outSR': '102100',
    # 'quantizationParameters': '{"extent":{"spatialReference":{"latestWkid":3857,"wkid":102100},"xmin":-13619243.951738995,"ymin":6026906.806230988,"xmax":-13540972.434774995,"ymax":6105178.32319499},"mode":"view","originPosition":"upperLeft","tolerance":152.87405657031263}',
     'resultType': 'standard',
     'returnExceededLimitFeatures': 'true',
     'returnGeometry': 'false',
     'spatialRel': 'esriSpatialRelIntersects',
     'where': "(mapcategory IS NOT NULL)",
    # 'where': "(beat <> '99') AND (mapcategory IS NOT NULL)",
     'geometryType': 'esriGeometryEnvelope',
    # 'inSR': '102100'}
    }

    headers = {'Host': 'utility.arcgis.com',
    # 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:101.0) Gecko/20100101 Firefox/101.0',
     'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/103.0.5060.66 Safari/537.36',
     'Accept': '*/*',
     'Accept-Language': 'en-US,en;q=0.7,zh-CN;q=0.3',
     'Accept-Encoding': 'gzip, deflate, br',
     'Referer': 'https://seattlecitygis.maps.arcgis.com/apps/dashboards/5704e8eb4b3942c7bdcb0cca67914519',
     'Origin': 'https://seattlecitygis.maps.arcgis.com',
     'DNT': '1',
     'Connection': 'keep-alive',
     'Sec-Fetch-Dest': 'empty',
     'Sec-Fetch-Mode': 'cors',
     'Sec-Fetch-Site': 'same-site',
     'Sec-GPC': '1',
     'TE': 'trailers'}
    
    response = get_url(url, headers=headers, params=params)
    if response.status_code != 200:
        print(f"Status Code {response.status_code}")
    else:
        return response


def process_spd_update(response):

    try:
        data = json.loads(response.content)
        incidents = []
        for _i in data["features"]:
            _incident = _i["attributes"]
            incident = Incident(_id=_incident["caseID"], 
                                 incident_number=_incident["caseID"],
                                 address=_incident["addressblock"],
                                 cadeventnum=_incident["cadeventnum"], 
                                 orig_time_queued=timezone("UTC").localize(
                                     datetime.fromtimestamp(_incident["ORIG_TIME_QUEUED"]/1000)),
                                 datetime=timezone("UTC").localize(
                                     datetime.fromtimestamp(_incident["calldatetime"]/1000)),
                                 _type=_incident["calltype"],
                                 mir_code=_incident["MIR_Code"],
                                 call_category=_incident["callcategory"],
                                 precinct=_incident["precinct"],
                                 beat=_incident["beat"],
                                 latitude=_incident["X"],
                                 longitude=_incident["Y"]
                                )
            incidents.append(incident)

        Incident.objects.bulk_create(incidents, ignore_conflicts=True)
    except:
        print("ERROR WITH process_spd_update(response). Writing to policepointer/errors.txt")
        with open("policepointer/errors.txt", "a") as f:
            try:
                f.write(response.json())
            except:
                f.write(response)
            f.write("\n")