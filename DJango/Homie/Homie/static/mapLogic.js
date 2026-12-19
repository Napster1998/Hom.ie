const Mymap = L.map('Mymap').setView([53.350140, -6.266155], 11);

L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; <a href="http://www.openstreetmap.org/copyright">OpenStreetMap</a>'
}).addTo(Mymap);

// Listings are embedded by Django's json_script; the element only exists after a search.
const listingsElement = document.getElementById('listings');
const listingsArr = listingsElement ? JSON.parse(listingsElement.textContent) : [];

// Build the popup with DOM nodes and textContent so listing fields (typed in by
// whoever created the listing) are always shown as text and never run as HTML.
function buildPopup(listing) {
    const container = document.createElement('div');
    const rows = [
        ['EIR CODE', listing.eir],
        ['Available Beds', listing.noOfBeds],
        ['Rent Per Month', listing.rent],
        ['Contact', listing.contact],
    ];
    rows.forEach(([label, value]) => {
        const heading = document.createElement('b');
        heading.textContent = label;
        const body = document.createElement('p');
        body.textContent = value;
        container.append(heading, body);
    });
    return container;
}

listingsArr.forEach(listing => {
    const lat = parseFloat(listing.lat);
    const lng = parseFloat(listing.lng);
    if (Number.isNaN(lat) || Number.isNaN(lng)) {
        return;
    }
    L.marker([lat, lng]).bindPopup(buildPopup(listing)).addTo(Mymap);
});
