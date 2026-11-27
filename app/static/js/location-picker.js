"use strict";

document.addEventListener("DOMContentLoaded", () => {

    // ==========================================
    // 1. DOM ELEMENTS
    // ==========================================

    const searchInput = document.getElementById("address-search");
    const suggestionsBox = document.getElementById("address-suggestions");

    const currentLocationBtn =
        document.getElementById("current-location-btn");

    const confirmLocationBtn =
        document.getElementById("confirm-location-btn");

    const selectedAddress =
        document.getElementById("selected-address");

    const locationMessage =
        document.getElementById("location-message");

    const addressField =
        document.getElementById("delivery-address");

    const latitudeField =
        document.getElementById("delivery-latitude");

    const longitudeField =
        document.getElementById("delivery-longitude");

    const houseNumber =
        document.getElementById("house-number");

    const landmark =
        document.getElementById("landmark");


    // ==========================================
    // 2. CHECK REQUIRED ELEMENTS
    // ==========================================

    const requiredElements = [
        searchInput,
        suggestionsBox,
        currentLocationBtn,
        confirmLocationBtn,
        selectedAddress,
        locationMessage,
        addressField,
        latitudeField,
        longitudeField,
        houseNumber,
        landmark,
        document.getElementById("location-map")
    ];

    if (!requiredElements.every(Boolean)) {
        console.error(
            "PharmAgent: Required delivery page elements are missing."
        );
        return;
    }


    // ==========================================
    // 3. STATUS MESSAGES
    // ==========================================

    function showMessage(message, type = "info") {

        locationMessage.textContent = message;

        const colors = {
            info: "#64756e",
            success: "#16866b",
            warning: "#b45309",
            error: "#dc3545"
        };

        locationMessage.style.color =
            colors[type] || colors.info;
    }


    // ==========================================
    // 4. CHECK LEAFLET
    // ==========================================

    if (typeof window.L === "undefined") {

        showMessage(
            "Map could not be loaded. Please refresh the page.",
            "error"
        );

        confirmLocationBtn.disabled = true;
        return;
    }


    // ==========================================
    // 5. CART ID
    // ==========================================

    const params = new URLSearchParams(
        window.location.search
    );

    const cartId = Number(params.get("cart_id"));


    // ==========================================
    // 6. STATE
    // ==========================================

    let selectedLocation = null;

    let searchTimeout = null;

    let searchRequest = null;

    let selectionVersion = 0;

    let saving = false;


    // ==========================================
    // 7. INITIALIZE LEAFLET MAP
    // ==========================================

    const map = L.map("location-map").setView(
        [20.5937, 78.9629],
        5
    );

    L.tileLayer(
        "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        {
            attribution: "&copy; OpenStreetMap contributors",
            maxZoom: 19
        }
    ).addTo(map);

    let marker = null;


    // ==========================================
    // 8. FORMAT ADDRESS
    // ==========================================

    function formatAddress(parts) {

        return [
            ...new Set(
                parts
                    .filter(Boolean)
                    .map(String)
            )
        ].join(", ");
    }


    // ==========================================
    // 9. REVERSE GEOCODING
    // ==========================================

    async function reverseGeocode(lat, lon) {

        // First attempt: Photon

        try {

            const response = await fetch(
                `https://photon.komoot.io/reverse?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}`
            );

            if (response.ok) {

                const data = await response.json();

                const properties =
                    data.features?.[0]?.properties;

                if (properties) {

                    return formatAddress([
                        properties.name,
                        properties.street,
                        properties.district,
                        properties.city ||
                            properties.town ||
                            properties.village,
                        properties.state,
                        properties.postcode,
                        properties.country
                    ]);
                }
            }

        } catch (error) {

            console.warn(
                "Photon reverse geocoding failed:",
                error
            );
        }


        // Second attempt: OpenStreetMap Nominatim

        try {

            const response = await fetch(
                `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}&zoom=18&addressdetails=1`
            );

            if (!response.ok) {
                throw new Error(
                    "Reverse geocoding unavailable."
                );
            }

            const data = await response.json();

            return data.display_name || "";

        } catch (error) {

            console.warn(
                "Nominatim reverse geocoding failed:",
                error
            );
        }

        return "";
    }


    // ==========================================
    // 10. SET SELECTED LOCATION
    // ==========================================

    async function setLocation(lat, lon, address = "") {

        const version = ++selectionVersion;

        const latitude = Number(lat);
        const longitude = Number(lon);

        if (
            !Number.isFinite(latitude) ||
            !Number.isFinite(longitude) ||
            Math.abs(latitude) > 90 ||
            Math.abs(longitude) > 180
        ) {

            showMessage(
                "Invalid map coordinates.",
                "error"
            );

            return;
        }


        // Reset previous location

        selectedLocation = null;

        addressField.value = "";

        latitudeField.value = String(latitude);

        longitudeField.value = String(longitude);

        selectedAddress.textContent =
            "Finding address...";

        showMessage(
            "Finding address for selected location..."
        );


        // Move map

        map.setView(
            [latitude, longitude],
            16
        );


        // Create or update marker

        if (marker) {

            marker.setLatLng([
                latitude,
                longitude
            ]);

        } else {

            marker = L.marker(
                [latitude, longitude],
                {
                    draggable: true
                }
            ).addTo(map);

            marker.on("dragend", event => {

                const position =
                    event.target.getLatLng();

                setLocation(
                    position.lat,
                    position.lng
                );
            });
        }


        // Resolve address

        const resolvedAddress =
            address ||
            await reverseGeocode(
                latitude,
                longitude
            );


        // Ignore outdated requests

        if (version !== selectionVersion) {
            return;
        }


        selectedLocation = {
            latitude: latitude,
            longitude: longitude,
            address: resolvedAddress.trim()
        };


        addressField.value =
            selectedLocation.address;

        selectedAddress.textContent =
            selectedLocation.address ||
            "Address not found.";

        searchInput.value =
            selectedLocation.address;


        if (selectedLocation.address) {

            showMessage(
                "Location selected. Complete your address to continue.",
                "success"
            );

        } else {

            showMessage(
                "Address lookup failed. Search for an address and select a result.",
                "warning"
            );
        }
    }

        // ==========================================
    // 11. ADDRESS SEARCH
    // ==========================================

    searchInput.addEventListener("input", () => {

        clearTimeout(searchTimeout);

        if (searchRequest) {
            searchRequest.abort();
        }

        suggestionsBox.replaceChildren();

        // A typed address is not yet a selected location.
        ++selectionVersion;
        selectedLocation = null;
        addressField.value = "";

        selectedAddress.textContent =
            "Choose an address from the suggestions.";

        const query = searchInput.value.trim();

        if (query.length < 3) {
            return;
        }


        searchTimeout = setTimeout(async () => {

            searchRequest = new AbortController();

            try {

                const response = await fetch(
                    `https://photon.komoot.io/api/?q=${encodeURIComponent(query)}&limit=5&lang=en`,
                    {
                        signal: searchRequest.signal
                    }
                );

                if (!response.ok) {
                    throw new Error(
                        "Address search failed."
                    );
                }

                const data = await response.json();

                suggestionsBox.replaceChildren();


                for (const feature of data.features || []) {

                    const properties =
                        feature.properties || {};

                    const coordinates =
                        feature.geometry?.coordinates;

                    if (
                        !Array.isArray(coordinates) ||
                        coordinates.length < 2
                    ) {
                        continue;
                    }


                    const address = formatAddress([
                        properties.name,
                        properties.street,
                        properties.city ||
                            properties.town ||
                            properties.village,
                        properties.state,
                        properties.postcode,
                        properties.country
                    ]);

                    if (!address) {
                        continue;
                    }


                    // Create suggestion

                    const option =
                        document.createElement("button");

                    option.type = "button";

                    option.className =
                        "address-suggestion";

                    option.textContent = address;


                    // Suggestion styling

                    option.style.display = "block";

                    option.style.width = "100%";

                    option.style.padding = "12px";

                    option.style.textAlign = "left";

                    option.style.border = "none";

                    option.style.background = "white";

                    option.style.cursor = "pointer";


                    // Select suggestion

                    option.addEventListener(
                        "click",
                        () => {

                            suggestionsBox.replaceChildren();

                            setLocation(
                                coordinates[1],
                                coordinates[0],
                                address
                            );
                        }
                    );


                    suggestionsBox.appendChild(option);
                }


                if (!suggestionsBox.children.length) {

                    showMessage(
                        "No matching addresses found.",
                        "warning"
                    );
                }

            } catch (error) {

                if (error.name !== "AbortError") {

                    console.warn(error);

                    showMessage(
                        "Unable to search addresses. Please try again.",
                        "error"
                    );
                }
            }

        }, 450);
    });


    // ==========================================
    // 12. CURRENT LOCATION
    // ==========================================

    currentLocationBtn.addEventListener(
        "click",
        () => {

            if (!navigator.geolocation) {

                showMessage(
                    "Your browser does not support geolocation.",
                    "error"
                );

                return;
            }


            currentLocationBtn.disabled = true;

            currentLocationBtn.textContent =
                "Detecting location...";

            showMessage(
                "Requesting location permission..."
            );


            navigator.geolocation.getCurrentPosition(

                // Success

                position => {

                    currentLocationBtn.disabled = false;

                    currentLocationBtn.textContent =
                        "✓ Location Detected";

                    setLocation(
                        position.coords.latitude,
                        position.coords.longitude
                    );
                },


                // Error

                error => {

                    currentLocationBtn.disabled = false;

                    currentLocationBtn.textContent =
                        "◎ Use My Current Location";

                    if (error.code === 1) {

                        showMessage(
                            "Location permission denied. Search for your address instead.",
                            "warning"
                        );

                    } else {

                        showMessage(
                            "Unable to detect your location. Search for your address instead.",
                            "warning"
                        );
                    }
                },


                // GPS settings

                {
                    enableHighAccuracy: true,
                    timeout: 15000,
                    maximumAge: 0
                }
            );
        }
    );


    // ==========================================
    // 13. MAP CLICK
    // ==========================================

    map.on("click", event => {

        setLocation(
            event.latlng.lat,
            event.latlng.lng
        );
    });

        // ==========================================
    // 14. CONFIRM DELIVERY LOCATION
    // ==========================================

    confirmLocationBtn.addEventListener(
        "click",
        async () => {

            // Prevent duplicate submissions

            if (saving) {
                return;
            }


            // Check selected location

            if (
                !selectedLocation ||
                !selectedLocation.address
            ) {

                showMessage(
                    "Please select a valid delivery location first.",
                    "warning"
                );

                searchInput.focus();

                return;
            }


            // Get address details

            const house = houseNumber.value.trim();

            const landmarkValue =
                landmark.value.trim();


            // House number is required

            if (!house) {

                showMessage(
                    "Please enter your house or flat number.",
                    "warning"
                );

                houseNumber.focus();

                return;
            }


            // Build complete address

            const fullAddress = [
                house,
                selectedLocation.address,
                landmarkValue
            ]
                .filter(Boolean)
                .join(", ");


            // Backend schema validation

            if (
                fullAddress.length < 10 ||
                fullAddress.length > 500
            ) {

                showMessage(
                    "Delivery address must contain between 10 and 500 characters.",
                    "warning"
                );

                return;
            }


            // Validate cart ID

            if (
                !Number.isSafeInteger(cartId) ||
                cartId <= 0
            ) {

                showMessage(
                    "Invalid cart ID. Return to your cart and try again.",
                    "error"
                );

                return;
            }


            // ==========================================
            // 15. SAVE ADDRESS TO FASTAPI
            // ==========================================

            saving = true;

            confirmLocationBtn.disabled = true;

            confirmLocationBtn.textContent =
                "Saving delivery address...";

            showMessage(
                "Saving your delivery address..."
            );


            try {

                const response = await fetch(
                    "/customers/me/address",
                    {
                        method: "PUT",

                        credentials: "same-origin",

                        headers: {
                            "Content-Type": "application/json"
                        },

                        body: JSON.stringify({
                            address: fullAddress
                        })
                    }
                );


                const result = await response.json();


                // Handle backend errors

                if (!response.ok) {

                    const detail = result.detail;

                    throw new Error(
                        typeof detail === "string"
                            ? detail
                            : "Unable to save delivery address."
                    );
                }


                // ==========================================
                // 16. UPDATE LOCATION DATA
                // ==========================================

                addressField.value = fullAddress;

                latitudeField.value =
                    selectedLocation.latitude;

                longitudeField.value =
                    selectedLocation.longitude;

                selectedAddress.textContent =
                    fullAddress;


                // ==========================================
                // 17. SUCCESS MESSAGE
                // ==========================================

                showMessage(
                    "✓ Delivery address saved successfully. Redirecting...",
                    "success"
                );

                confirmLocationBtn.textContent =
                    "✓ Address Saved";


                // ==========================================
                // 18. REDIRECT TO PAYMENT PAGE
                // ==========================================

                const checkoutSource = params.get("source");

const paymentUrl = new URL(
    "/checkout/payment",
    window.location.origin
);

paymentUrl.searchParams.set("cart_id", cartId);

if (["chat", "voice"].includes(checkoutSource)) {
    paymentUrl.searchParams.set(
        "source",
        checkoutSource
    );
}

window.location.assign(paymentUrl.toString());


            } catch (error) {

                console.error(
                    "Address save failed:",
                    error
                );

                showMessage(
                    error.message ||
                        "Unable to save delivery address.",
                    "error"
                );


                // Allow retry

                saving = false;

                confirmLocationBtn.disabled = false;

                confirmLocationBtn.textContent =
                    "Save Address & Continue";
            }
        }
    );

});