from datetime import datetime
from pytz import timezone
import json
import os
import requests


def record_incident(_incident):

    # takes incidents from API calls and converts them into database Incidents
    record = Incident()
    
    table = {'id':'_id',
        'address':'address',
        'type':'_type',
        'datetime':'datetime',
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

    for _incident_attribute in [a for a in table.keys()]:

        if _incident[_incident_attribute] and not record.__getattribute__(str(table[_incident_attribute])):
            record.__setattr__(table[_incident_attribute],_incident[_incident_attribute])

    record._id = int(_incident['id'])
    record.datetime = timezone('US/Pacific').localize(datetime.fromisoformat(_incident['datetime']))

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
    record.primary_unit = Unit(_id=_incident['primary_unit'])
    for _unit in _incident['units_dispatched'].split(', '):
        _u = _unit.replace('*','')
        try:
            record.units_dispatched.add(_u)
        except:  # ForeignKeyViolation vehicle not exist
            unit = Unit(_id=_u)
            unit.save()
            record.units_dispatched.add(unit)
            print(f'Identified new Unit: {unit._id}')

    if record.total_units_dispatched > 10:
        print(f'Incident {record._id}: {record.total_units_dispatched} units dispatched')

