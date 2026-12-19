import os
from datetime import date, datetime

import requests


def normaliseEir(eir):
    """Upper-case an Eircode and put the space in the right place.

    "d15ab34" -> "D15 AB34", "d15" -> "D15", " D15  AB34 " -> "D15 AB34".
    """
    compact = ''.join((eir or '').split()).upper()
    if len(compact) == 7:
        return compact[:3] + ' ' + compact[3:]
    return compact


# Kept under its old name for anything still importing it.
spaceEir = normaliseEir


# Geocoding: returns ((lat, lng), raw_response) with lat/lng as strings, or (False, raw_response).
# Uses Google Maps if GOOGLE_MAPS_API_KEY is set, otherwise OpenStreetMap Nominatim (free, for local dev).

GOOGLE_MAPS_API_KEY = os.environ.get('GOOGLE_MAPS_API_KEY', '')
NOMINATIM_URL = 'https://nominatim.openstreetmap.org/search'
NOMINATIM_HEADERS = {'User-Agent': 'homie-local-dev'}
GEOCODE_TIMEOUT_SECONDS = 10


def geocodeEir(eir):
    try:
        if GOOGLE_MAPS_API_KEY:
            return _geocodeGoogle(eir)
        return _geocodeNominatim(eir)
    except (requests.RequestException, ValueError) as error:
        return False, {'error': str(error)}


def _geocodeGoogle(eir):
    response = requests.get('https://maps.googleapis.com/maps/api/geocode/json',
                            params={'address': eir + ', Ireland', 'key': GOOGLE_MAPS_API_KEY},
                            timeout=GEOCODE_TIMEOUT_SECONDS)
    data = response.json()
    try:
        location = data['results'][0]['geometry']['location']
    except (KeyError, IndexError):
        return False, data
    return (str(location['lat']), str(location['lng'])), data


def _geocodeNominatim(eir):
    # Try the full Eircode, then fall back to the Dublin postal district (D15 -> "Dublin 15").
    attempts = [{'postalcode': eir, 'countrycodes': 'ie'}]
    routing = eir[:3]
    if routing.startswith('D') and routing[1:].isdigit():
        attempts.append({'q': 'Dublin ' + str(int(routing[1:])) + ', Ireland', 'countrycodes': 'ie'})
    elif routing == 'D6W':
        attempts.append({'q': 'Dublin 6W, Ireland', 'countrycodes': 'ie'})
    data = []
    for params in attempts:
        params.update({'format': 'json', 'limit': 1})
        response = requests.get(NOMINATIM_URL, params=params, headers=NOMINATIM_HEADERS,
                                timeout=GEOCODE_TIMEOUT_SECONDS)
        data = response.json()
        if data:
            return (data[0]['lat'], data[0]['lon']), data
    return False, data


def validateEir(eir):
    return geocodeEir(eir)[0]


# Search date bounds on the Home Page.

def tilldate():
    return date(2100, 12, 31)


def parseSearchDate(value, default):
    """Parse a yyyy-mm-dd date from the search form; blank or invalid gives the default."""
    if not value:
        return default
    try:
        return datetime.strptime(value, '%Y-%m-%d').date()
    except ValueError:
        return default


def fromWhenSetter(fromWhen):
    # Blank "from" means "from today": expired listings are not shown.
    return parseSearchDate(fromWhen, date.today())


def tillWhenSetter(tillWhen):
    return parseSearchDate(tillWhen, tilldate())
