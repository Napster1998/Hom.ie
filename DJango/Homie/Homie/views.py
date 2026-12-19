import uuid

from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.db import transaction
from django.shortcuts import redirect, render

from .forms import ListingForm
from .models import (listingRaw, loginDetails, listing, mappings, propertyDetails, propertyCostingDetails,
                     propertyAvailabilityDetails, propertyRoom, propertyBedroomInfo, preferenceInfo,
                     aminitiesInfo, extraInfo)
from .validators import fromWhenSetter, geocodeEir, normaliseEir, tillWhenSetter


def _clientIp(request):
    return request.META.get('REMOTE_ADDR', 'unknown')


def _listingLimitReached(request):
    """Simple per-IP limit on new listings, so the form cannot be used to flood the map
    (each listing also costs geocoding calls)."""
    key = 'listing-count:' + _clientIp(request)
    count = cache.get(key, 0)
    if count >= settings.LISTINGS_PER_IP_PER_HOUR:
        return True
    cache.set(key, count + 1, timeout=60 * 60)
    return False


#Listing Page Triggered

def goToListingPage(request):

    if request.method != "POST":
        return render(request, 'listingPage.html', {'form': ListingForm()})

    form = ListingForm(request.POST)
    if not form.is_valid():
        return render(request, 'listingPage.html', {'form': form}, status=400)

    if _listingLimitReached(request):
        form.add_error(None, 'Too many listings from your connection in the last hour. Please try again later.')
        return render(request, 'listingPage.html', {'form': form}, status=429)

    data = form.cleaned_data
    eir = data['EIR']
    coordinates, geocodeResponse = geocodeEir(eir)
    if coordinates is False:
        form.add_error('EIR', 'We could not find that Eircode on the map. Please check it and try again.')
        return render(request, 'listingPage.html', {'form': form}, status=400)
    latitude, longitude = coordinates

    listing_id_generated = str(uuid.uuid4())
    property_id_generated = str(uuid.uuid4())
    property_cost_id_generated = str(uuid.uuid4())
    property_availability_id_generated = str(uuid.uuid4())
    property_rooms_id_generated = str(uuid.uuid4())
    property_preference_id_generated = str(uuid.uuid4())
    property_amenities_id_generated = str(uuid.uuid4())
    property_info_id_generated = str(uuid.uuid4())
    property_bedroom_id = str(uuid.uuid4())

    # All rows for one listing are written together, or not at all.
    with transaction.atomic():
        listingRaw.objects.create(
            listing_name=data['firstName'],
            listing_contact=data['contact'],
            listing_email=data['email'],
            listing_eir=eir,
            listing_latitude=latitude,
            listing_longitude=longitude,
            listing_available_from=data['availableFromDate'],
            listing_available_to=data['availableTillDate'],
            listing_address=data['fullAddress'],
            listing_rent=data['expectedRent'],
            listing_deposite=data['expectedDeposite'],
            listing_is_bill_included=data['billcheck'],
            listing_no_of_bedrooms=data['numberOfBedrooms'],
            listing_no_of_bathrooms=data['numberofBathrooms'],
            listing_ensuite_no=data['ensuiteNumber'],
            listing_single_bed=data['singleBed'],
            listing_twin_share=data['twinShare'],
            listing_single_room=data['singleRoom'],
            listing_male_preferred=data['malePref'],
            listing_female_preferred=data['femalePref'],
            listing_couple_preferred=data['couplePref'],
            listing_student_preferred=data['studentPref'],
            listing_working_preferred=data['workingPref'],
            listing_tv_available=data['tvAvailable'],
            listing_wifi_available=data['wifiAvailable'],
            listing_washing_available=data['washingAvailable'],
            listing_table_available=data['tableAvailable'],
            listing_wardrobe_available=data['wardrobeAvailable'],
            listing_additional_text=data['additionalInfo'],
            listing_id=listing_id_generated,
        )
        loginDetails.objects.create(
            agent_id=str(uuid.uuid4()),
            agent_name=data['firstName'],
            agent_contact=data['contact'],
            agent_email=data['email'],
        )
        listing.objects.create(
            listing_id=listing_id_generated,
            property_id=property_id_generated,
            eir_code=eir,
            rent=data['expectedRent'],
            address=data['fullAddress'],
            no_of_bedroom=data['numberOfBedrooms'],
        )
        mappings.objects.create(
            eir_code=eir,
            latitude=latitude,
            longitude=longitude,
            responseJSON=str(geocodeResponse)[:1000],
        )
        propertyDetails.objects.create(
            property_id=property_id_generated,
            property_cost_id=property_cost_id_generated,
            property_availability_id=property_availability_id_generated,
            property_rooms_id=property_rooms_id_generated,
            property_preference_id=property_preference_id_generated,
            property_amenities_id=property_amenities_id_generated,
            property_info_id=property_info_id_generated,
        )
        propertyCostingDetails.objects.create(
            property_cost_id=property_cost_id_generated,
            rent=data['expectedRent'],
            deposite=data['expectedDeposite'],
            billsIncluded=data['billcheck'],
        )
        propertyAvailabilityDetails.objects.create(
            property_availability_id=property_availability_id_generated,
            availableFrom=data['availableFromDate'],
            availableTill=data['availableTillDate'],
        )
        propertyRoom.objects.create(
            property_rooms_id=property_rooms_id_generated,
            bedroom_id=property_bedroom_id,
            no_of_bathrooms=data['numberofBathrooms'],
            ensuite_no=data['ensuiteNumber'],
        )
        propertyBedroomInfo.objects.create(
            bedroom_id=property_bedroom_id,
            no_of_bedrooms=data['numberOfBedrooms'],
            single_bed=data['singleBed'],
            #Double Bed doesn't exist on the form
            double_bed=data['singleRoom'],
            twin_share=data['twinShare'],
        )
        preferenceInfo.objects.create(
            property_preference_id=property_preference_id_generated,
            male_pref=data['malePref'],
            female_pref=data['femalePref'],
            couple_pref=data['couplePref'],
            student_pref=data['studentPref'],
            working_pref=data['workingPref'],
        )
        aminitiesInfo.objects.create(
            property_amenities_id=property_amenities_id_generated,
            tv_available=data['tvAvailable'],
            table_available=data['tableAvailable'],
            wardrobe_available=data['wardrobeAvailable'],
            washing_available=data['washingAvailable'],
        )
        extraInfo.objects.create(
            property_info_id=property_info_id_generated,
            address=data['fullAddress'],
            additional_info=data['additionalInfo'],
        )

    messages.success(request, 'Your listing for ' + eir + ' is live. Search for it below.')
    return redirect('homePage')


def goToHomePage(request):

    if request.method != "POST":
        return render(request, 'homePage.html', {'listings': []})

    #Basic Filters
    mapSearch = normaliseEir(request.POST.get('mapSearch'))
    dateFromWhen = fromWhenSetter(request.POST.get('fromWhen'))
    dateTillWhen = tillWhenSetter(request.POST.get('tillWhen'))

    # A listing matches when its availability overlaps the searched window.
    query_set = listingRaw.objects.filter(
        listing_available_from__lte=dateTillWhen,
        listing_available_to__gte=dateFromWhen,
    )
    if mapSearch:
        query_set = query_set.filter(listing_eir__istartswith=mapSearch)

    resultList = [
        {
            'lat': row['listing_latitude'],
            'lng': row['listing_longitude'],
            'noOfBeds': row['listing_no_of_bedrooms'],
            'eir': row['listing_eir'],
            'contact': row['listing_contact'],
            'rent': row['listing_rent'],
        }
        for row in query_set.values()
    ]
    context = {
        'listings': resultList,
        'searched': True,
        'search': {
            'mapSearch': request.POST.get('mapSearch', ''),
            'fromWhen': request.POST.get('fromWhen', ''),
            'tillWhen': request.POST.get('tillWhen', ''),
        },
    }
    return render(request, 'homePage.html', context)
