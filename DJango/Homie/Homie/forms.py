import re

from django import forms

from .validators import normaliseEir, tilldate

# Irish phone numbers: digits, spaces, +, -, ( and ) only.
PHONE_RE = re.compile(r'^\+?[0-9 ()\-]{6,20}$')
# Full Eircode (D15 AB34) or just the routing key (D15).
EIR_RE = re.compile(r'^[A-Z][0-9][0-9W]( ?[0-9A-Z]{4})?$')


class ListingForm(forms.Form):
    """Server-side validation for the Create a listing page.

    Field names match the input names in listingPage.html.
    """

    firstName = forms.CharField(label='Name', max_length=30)
    contact = forms.CharField(label='Contact', max_length=20)
    email = forms.EmailField(label='Email-Address', max_length=254)
    EIR = forms.CharField(label='EIR code', max_length=8)
    availableFromDate = forms.DateField(label='Available from date')
    availableTillDate = forms.DateField(label='Available till date', required=False)
    fullAddress = forms.CharField(label='Address', max_length=200, required=False)
    expectedRent = forms.IntegerField(label='Expected rent', min_value=0, max_value=100000)
    expectedDeposite = forms.IntegerField(label='Expected deposit', min_value=0, max_value=100000)
    numberOfBedrooms = forms.IntegerField(label='Number of bedrooms', min_value=1, max_value=6, initial=1)
    numberofBathrooms = forms.IntegerField(label='Number of bathrooms', min_value=1, max_value=6, initial=1)
    ensuiteNumber = forms.IntegerField(label='Ensuite bathrooms', min_value=0, max_value=6)
    additionalInfo = forms.CharField(label='Additional info', max_length=300, required=False)

    # Checkboxes: present in POST means ticked.
    billcheck = forms.BooleanField(required=False)
    singleBed = forms.BooleanField(required=False)
    twinShare = forms.BooleanField(required=False)
    singleRoom = forms.BooleanField(required=False)
    malePref = forms.BooleanField(required=False)
    femalePref = forms.BooleanField(required=False)
    couplePref = forms.BooleanField(required=False)
    studentPref = forms.BooleanField(required=False)
    workingPref = forms.BooleanField(required=False)
    tvAvailable = forms.BooleanField(required=False)
    wifiAvailable = forms.BooleanField(required=False)
    washingAvailable = forms.BooleanField(required=False)
    tableAvailable = forms.BooleanField(required=False)
    wardrobeAvailable = forms.BooleanField(required=False)

    def clean_contact(self):
        contact = self.cleaned_data['contact'].strip()
        if not PHONE_RE.match(contact):
            raise forms.ValidationError('Enter a phone number using digits, spaces and an optional leading +.')
        return contact

    def clean_EIR(self):
        eir = normaliseEir(self.cleaned_data['EIR'])
        if not EIR_RE.match(eir):
            raise forms.ValidationError('Enter a valid Eircode, for example D15 AB34 or D15.')
        return eir

    def clean(self):
        cleaned = super().clean()
        available_from = cleaned.get('availableFromDate')
        available_till = cleaned.get('availableTillDate')
        if available_from and not available_till:
            # No end date given: treat the property as available indefinitely.
            cleaned['availableTillDate'] = tilldate()
        elif available_from and available_till and available_till < available_from:
            self.add_error('availableTillDate', 'The end date must be on or after the start date.')
        bedrooms = cleaned.get('numberOfBedrooms')
        bathrooms = cleaned.get('numberofBathrooms')
        ensuites = cleaned.get('ensuiteNumber')
        if ensuites is not None and bathrooms is not None and ensuites > bathrooms:
            self.add_error('ensuiteNumber', 'There cannot be more ensuites than bathrooms.')
        if ensuites is not None and bedrooms is not None and ensuites > bedrooms:
            self.add_error('ensuiteNumber', 'There cannot be more ensuites than bedrooms.')
        return cleaned
