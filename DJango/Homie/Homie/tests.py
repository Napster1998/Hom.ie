from datetime import date
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings

from .forms import ListingForm
from .models import listingRaw, loginDetails, propertyCostingDetails, listing
from .validators import normaliseEir, tilldate

DUBLIN_2 = ('53.3389714', '-6.2526791')


def listingPost(**overrides):
    data = {
        'firstName': 'Test Landlord',
        'contact': '+353 1 234 5678',
        'email': 'landlord@example.com',
        'EIR': 'D02 X285',
        'availableFromDate': '2030-02-01',
        'availableTillDate': '2030-05-31',
        'fullAddress': '1 Test Street, Dublin 2',
        'expectedRent': '950',
        'expectedDeposite': '950',
        'numberOfBedrooms': '2',
        'numberofBathrooms': '1',
        'ensuiteNumber': '1',
        'additionalInfo': '',
    }
    data.update(overrides)
    return data


def makeListing(eir='D02 X285', available_from=date(2030, 2, 1), available_to=date(2030, 5, 31), contact='0123456'):
    return listingRaw.objects.create(
        listing_eir=eir, listing_latitude=DUBLIN_2[0], listing_longitude=DUBLIN_2[1],
        listing_available_from=available_from, listing_available_to=available_to,
        listing_contact=contact, listing_no_of_bedrooms=1, listing_rent=800,
    )


class NormaliseEirTests(TestCase):
    def test_full_code_without_space_gets_one(self):
        self.assertEqual(normaliseEir('d15ab34'), 'D15 AB34')

    def test_routing_key_has_no_leading_space(self):
        self.assertEqual(normaliseEir('d15'), 'D15')

    def test_extra_whitespace_is_removed(self):
        self.assertEqual(normaliseEir('  D15   AB34 '), 'D15 AB34')

    def test_none_is_empty(self):
        self.assertEqual(normaliseEir(None), '')


class ListingFormTests(TestCase):
    def test_blank_till_date_means_open_ended(self):
        form = ListingForm(listingPost(availableTillDate=''))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['availableTillDate'], tilldate())

    def test_till_before_from_is_rejected(self):
        form = ListingForm(listingPost(availableFromDate='2030-05-01', availableTillDate='2030-04-01'))
        self.assertIn('availableTillDate', form.errors)

    def test_markup_in_contact_is_rejected(self):
        form = ListingForm(listingPost(contact='<img src=x onerror=alert(1)>'))
        self.assertIn('contact', form.errors)

    def test_invalid_eircode_is_rejected(self):
        form = ListingForm(listingPost(EIR='<b>hi</b>'))
        self.assertIn('EIR', form.errors)

    def test_non_numeric_rent_is_rejected(self):
        form = ListingForm(listingPost(expectedRent='lots'))
        self.assertIn('expectedRent', form.errors)

    def test_more_ensuites_than_bathrooms_is_rejected(self):
        form = ListingForm(listingPost(numberofBathrooms='1', ensuiteNumber='2'))
        self.assertIn('ensuiteNumber', form.errors)


@mock.patch('Homie.views.geocodeEir', return_value=(DUBLIN_2, {'mock': True}))
class CreateListingTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_ticked_checkboxes_are_saved_as_true(self, _geocode):
        response = self.client.post('/listingPage/', listingPost(billcheck='1', wifiAvailable='1'))
        self.assertRedirects(response, '/homePage/')
        row = listingRaw.objects.get()
        self.assertIs(row.listing_is_bill_included, True)
        self.assertIs(row.listing_wifi_available, True)
        self.assertIs(row.listing_tv_available, False)
        self.assertIs(propertyCostingDetails.objects.get().billsIncluded, True)

    def test_blank_till_date_does_not_crash(self, _geocode):
        response = self.client.post('/listingPage/', listingPost(availableTillDate=''))
        self.assertRedirects(response, '/homePage/')
        self.assertEqual(listingRaw.objects.get().listing_available_to, tilldate())

    def test_eircode_is_normalised_before_saving(self, _geocode):
        self.client.post('/listingPage/', listingPost(EIR='d02x285'))
        self.assertEqual(listingRaw.objects.get().listing_eir, 'D02 X285')

    def test_geocoder_is_called_once(self, geocode):
        self.client.post('/listingPage/', listingPost())
        self.assertEqual(geocode.call_count, 1)

    def test_invalid_form_saves_nothing_and_shows_errors(self, geocode):
        response = self.client.post('/listingPage/', listingPost(expectedRent='lots'))
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'Please fix the following', status_code=400)
        self.assertContains(response, 'value="Test Landlord"', status_code=400)
        self.assertEqual(listingRaw.objects.count(), 0)
        geocode.assert_not_called()

    def test_unknown_eircode_saves_nothing(self, geocode):
        geocode.return_value = (False, {})
        response = self.client.post('/listingPage/', listingPost())
        self.assertContains(response, 'could not find that Eircode', status_code=400)
        self.assertEqual(listingRaw.objects.count(), 0)

    def test_failed_save_leaves_no_partial_rows(self, _geocode):
        with mock.patch('Homie.views.extraInfo.objects.create', side_effect=RuntimeError('boom')):
            with self.assertRaises(RuntimeError):
                self.client.post('/listingPage/', listingPost())
        self.assertEqual(listingRaw.objects.count(), 0)
        self.assertEqual(listing.objects.count(), 0)
        self.assertEqual(loginDetails.objects.count(), 0)

    @override_settings(LISTINGS_PER_IP_PER_HOUR=2)
    def test_listings_are_rate_limited_per_ip(self, _geocode):
        self.client.post('/listingPage/', listingPost())
        self.client.post('/listingPage/', listingPost())
        response = self.client.post('/listingPage/', listingPost())
        self.assertEqual(response.status_code, 429)
        self.assertEqual(listingRaw.objects.count(), 2)


class SearchTests(TestCase):
    def search(self, **data):
        response = self.client.post('/homePage/', {'mapSearch': '', 'fromWhen': '', 'tillWhen': '', **data})
        self.assertEqual(response.status_code, 200)
        return response.context['listings']

    def test_search_is_case_insensitive(self):
        makeListing(eir='D15 AB34')
        self.assertEqual(len(self.search(mapSearch='d15')), 1)

    def test_search_matches_area_prefix_only(self):
        makeListing(eir='D15 AB34')
        makeListing(eir='D01 AB15')
        results = self.search(mapSearch='D15')
        self.assertEqual([r['eir'] for r in results], ['D15 AB34'])

    def test_listing_overlapping_the_window_is_found(self):
        # Available Feb-May; searching from 1 March should find it.
        makeListing(available_from=date(2030, 2, 1), available_to=date(2030, 5, 31))
        self.assertEqual(len(self.search(fromWhen='2030-03-01')), 1)
        self.assertEqual(len(self.search(fromWhen='2030-03-01', tillWhen='2030-03-31')), 1)

    def test_listing_outside_the_window_is_not_found(self):
        makeListing(available_from=date(2030, 2, 1), available_to=date(2030, 5, 31))
        self.assertEqual(len(self.search(fromWhen='2030-06-01')), 0)
        self.assertEqual(len(self.search(fromWhen='2029-01-01', tillWhen='2029-12-31')), 0)

    def test_expired_listings_are_hidden_by_default(self):
        makeListing(available_from=date(2020, 1, 1), available_to=date(2020, 6, 30))
        self.assertEqual(len(self.search()), 0)

    def test_bad_dates_fall_back_to_defaults(self):
        makeListing()
        self.assertEqual(len(self.search(fromWhen='not-a-date', tillWhen='31/12/2099')), 1)

    def test_listing_data_is_embedded_as_json_not_html(self):
        makeListing(contact='<script>alert(1)</script>')
        response = self.client.post('/homePage/', {'mapSearch': ''})
        self.assertNotContains(response, '<script>alert(1)</script>')
        self.assertContains(response, '\\u003Cscript\\u003E')


class PagesTests(TestCase):
    def test_root_redirects_to_home(self):
        self.assertRedirects(self.client.get('/'), '/homePage/')

    def test_listing_page_renders(self):
        self.assertContains(self.client.get('/listingPage/'), 'Create a listing')
