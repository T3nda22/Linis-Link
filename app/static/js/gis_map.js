/**
 * Linis-Link - GIS Mapping & Personnel Route Navigation Module
 * A Proposed Waste Management System for Minglanilla, Cebu
 * Pilot Area: Barangay Poblacion, Minglanilla, Cebu, Philippines
 * Powered by Leaflet.js, OpenStreetMap & OSRM Street Routing
 */

const EcoGIS = (function () {
    // Center point: Minglanilla Town Plaza / Municipal Hall area in Poblacion
    const POBLACION_CENTER = [10.2450, 123.7960];
    // Default Personnel Dispatch / Start Location: Minglanilla Municipal Hall
    const DEFAULT_START_ORIGIN = [10.2458, 123.7968];
    const DEFAULT_ZOOM = 16;

    // Registry of active map instances by containerId for route navigation
    const mapInstances = {};

    // Status colors matching the research workflow:
    // Pending (Outstanding) -> Collected / Cleaned (Addressed)
    const STATUS_COLORS = {
        'Pending': '#f59e0b',     // Amber: Outstanding (Needs Cleaning / Collection)
        'Collected': '#059669',   // Emerald: Addressed (Marked as Collected)
        'Cleaned': '#0d9488'      // Teal: Addressed (Marked as Cleaned)
    };

    const STATUS_LABELS = {
        'Pending': 'Pending (Outstanding)',
        'Collected': 'Collected (Addressed)',
        'Cleaned': 'Cleaned (Addressed)'
    };

    function createStatusIcon(status) {
        const color = STATUS_COLORS[status] || '#f59e0b';
        const symbol = status === 'Pending' ? '!' : '✓';
        return L.divIcon({
            className: 'custom-leaflet-marker',
            html: `<div style="
                background-color: ${color};
                width: 28px;
                height: 28px;
                border-radius: 50%;
                border: 2.5px solid #ffffff;
                box-shadow: 0 2px 6px rgba(15, 23, 42, 0.32);
                display: flex;
                align-items: center;
                justify-content: center;
                color: white;
                font-size: 13px;
                font-weight: 700;
                font-family: 'Inter', sans-serif;
            ">${symbol}</div>`,
            iconSize: [28, 28],
            iconAnchor: [14, 14],
            popupAnchor: [0, -14]
        });
    }

    function createStartOriginIcon() {
        return L.divIcon({
            className: 'custom-start-origin-marker',
            html: `<div style="
                background-color: #2563eb;
                color: #ffffff;
                padding: 3px 8px;
                border-radius: 999px;
                border: 2px solid #ffffff;
                box-shadow: 0 3px 8px rgba(37, 99, 235, 0.45);
                font-size: 11px;
                font-weight: 700;
                font-family: 'Inter', sans-serif;
                white-space: nowrap;
                display: inline-flex;
                align-items: center;
                gap: 4px;
                cursor: grab;
            "><i class="bi bi-truck"></i> START</div>`,
            iconSize: [68, 26],
            iconAnchor: [34, 13],
            popupAnchor: [0, -14]
        });
    }

    function createDestinationIcon(status) {
        const color = STATUS_COLORS[status] || '#f59e0b';
        return L.divIcon({
            className: 'custom-dest-bin-marker',
            html: `<div style="
                background-color: ${color};
                color: #ffffff;
                padding: 3px 9px;
                border-radius: 999px;
                border: 2px solid #ffffff;
                box-shadow: 0 3px 10px rgba(15, 23, 42, 0.4);
                font-size: 11px;
                font-weight: 700;
                font-family: 'Inter', sans-serif;
                white-space: nowrap;
                display: inline-flex;
                align-items: center;
                gap: 4px;
            "><i class="bi bi-geo-alt-fill"></i> BIN</div>`,
            iconSize: [58, 26],
            iconAnchor: [29, 13],
            popupAnchor: [0, -14]
        });
    }

    function createBaseMap(containerId, options = {}) {
        const center = options.center || POBLACION_CENTER;
        const zoom = options.zoom || DEFAULT_ZOOM;

        const map = L.map(containerId, {
            center: center,
            zoom: zoom,
            maxZoom: 19,
            minZoom: 13
        });

        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            maxZoom: 19,
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors | Linis-Link Minglanilla GIS'
        }).addTo(map);

        return map;
    }

    function addBoundaryLayer(map, callback) {
        fetch('/api/boundary')
            .then(res => res.json())
            .then(geojson => {
                const boundaryLayer = L.geoJSON(geojson, {
                    style: {
                        color: '#059669',
                        weight: 2,
                        dashArray: '6, 6',
                        fillColor: '#10b981',
                        fillOpacity: 0.08
                    },
                    onEachFeature: function (feature, layer) {
                        layer.bindTooltip(
                            "<strong>Minglanilla Poblacion Pilot Area</strong><br>Barangay Poblacion (Wards 1–4), Minglanilla, Cebu",
                            { sticky: true }
                        );
                    }
                }).addTo(map);

                if (callback) callback(boundaryLayer);
            })
            .catch(err => {
                console.warn('Could not load service boundary GeoJSON:', err);
            });
    }

    function addLegendControl(map) {
        const legend = L.control({ position: 'bottomright' });
        legend.onAdd = function () {
            const div = L.DomUtil.create('div', 'map-legend-box');
            div.innerHTML = `
                <div class="fw-bold mb-2 pb-1 border-bottom text-uppercase" style="font-size: 0.68rem; letter-spacing: 0.04em; color: #475569;">
                    GIS Marker Legend
                </div>
                ${Object.entries(STATUS_COLORS).map(([status, color]) => `
                    <div class="map-legend-item">
                        <span class="legend-dot" style="background-color: ${color};"></span>
                        <span style="font-size: 0.75rem; color: #1e293b;">${STATUS_LABELS[status] || status}</span>
                    </div>
                `).join('')}
                <div class="mt-2 pt-1 border-top text-secondary" style="font-size: 0.68rem;">
                    Dashed border: Minglanilla Poblacion
                </div>
            `;
            return div;
        };
        legend.addTo(map);
    }

    function haversineMeters(lat1, lon1, lat2, lon2) {
        const R = 6371000;
        const toRad = d => d * Math.PI / 180;
        const dLat = toRad(lat2 - lat1);
        const dLon = toRad(lon2 - lon1);
        const a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
                  Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) *
                  Math.sin(dLon / 2) * Math.sin(dLon / 2);
        return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    }

    function formatDistance(meters) {
        if (meters < 1000) return `${Math.round(meters)} m`;
        return `${(meters / 1000).toFixed(2)} km`;
    }

    /**
     * REPORT PICKER MAP (For Resident Report Submission)
     */
    function initReportPickerMap(containerId, latInputId, lngInputId, previewContainerId, submitBtnId) {
        const map = createBaseMap(containerId);
        addBoundaryLayer(map);

        let marker = null;
        const latInput = document.getElementById(latInputId);
        const lngInput = document.getElementById(lngInputId);
        const previewEl = document.getElementById(previewContainerId);
        const submitBtn = document.getElementById(submitBtnId);

        function updateCoordinates(lat, lng) {
            lat = parseFloat(lat.toFixed(6));
            lng = parseFloat(lng.toFixed(6));

            latInput.value = lat;
            lngInput.value = lng;

            fetch(`/api/validate-coords?lat=${lat}&lng=${lng}`)
                .then(res => res.json())
                .then(data => {
                    if (previewEl) {
                        if (data.valid) {
                            const locLabel = data.location_label || 'Barangay Poblacion, Minglanilla';
                            const locInput = document.getElementById('location_description');
                            if (locInput) {
                                locInput.value = locLabel;
                            }
                            previewEl.className = 'coordinate-preview-box valid mt-3 text-center';
                            previewEl.innerHTML = `
                                <div class="text-success fw-semibold small mb-1 d-flex align-items-center justify-content-center gap-1">
                                    <i class="bi bi-check-circle-fill"></i> <span>Pinpointed: ${locLabel}</span>
                                </div>
                                <div class="small text-secondary font-monospace">${lat}, ${lng}</div>
                            `;
                            if (submitBtn) {
                                submitBtn.disabled = false;
                                submitBtn.classList.remove('btn-secondary');
                                submitBtn.classList.add('btn-brand');
                            }
                        } else {
                            previewEl.className = 'coordinate-preview-box invalid mt-3 text-center';
                            previewEl.innerHTML = `
                                <div class="text-danger fw-semibold small mb-1 d-flex align-items-center justify-content-center gap-1">
                                    <i class="bi bi-x-circle-fill"></i> <span>Outside Minglanilla Poblacion Pilot Area</span>
                                </div>
                                <div class="small text-danger">Please select a location inside the green dashed boundary on the map.</div>
                            `;
                            if (submitBtn) {
                                submitBtn.disabled = true;
                                submitBtn.classList.remove('btn-brand');
                                submitBtn.classList.add('btn-secondary');
                            }
                        }
                    }
                })
                .catch(err => {
                    console.error('Validation check error:', err);
                });
        }

        function setMarker(lat, lng) {
            if (!marker) {
                const pickerIcon = L.divIcon({
                    className: 'custom-picker-pin',
                    html: `
                        <div style="
                            background-color: #059669;
                            width: 30px;
                            height: 30px;
                            border-radius: 50% 50% 50% 0;
                            transform: rotate(-45deg);
                            border: 2.5px solid #ffffff;
                            box-shadow: 0 3px 8px rgba(15, 23, 42, 0.35);
                            display: flex;
                            align-items: center;
                            justify-content: center;
                            cursor: grab;
                        ">
                            <span style="transform: rotate(45deg); width: 8px; height: 8px; background: white; border-radius: 50%;"></span>
                        </div>
                    `,
                    iconSize: [30, 30],
                    iconAnchor: [15, 30],
                    popupAnchor: [0, -30]
                });

                marker = L.marker([lat, lng], {
                    draggable: true,
                    icon: pickerIcon
                }).addTo(map);

                marker.on('dragend', function (e) {
                    const pos = e.target.getLatLng();
                    updateCoordinates(pos.lat, pos.lng);
                });
            } else {
                marker.setLatLng([lat, lng]);
            }

            map.panTo([lat, lng]);
            updateCoordinates(lat, lng);
        }

        map.on('click', function (e) {
            setMarker(e.latlng.lat, e.latlng.lng);
        });

        if (latInput && lngInput && latInput.value && lngInput.value) {
            setMarker(parseFloat(latInput.value), parseFloat(lngInput.value));
        }

        return { map, setMarker };
    }

    /**
     * Ensures a Google Maps-style Route Navigation HUD element exists above the map container
     */
    function ensureNavHud(containerId) {
        const mapEl = document.getElementById(containerId);
        if (!mapEl) return null;
        let hud = document.getElementById(`${containerId}_navHud`);
        if (!hud) {
            hud = document.createElement('div');
            hud.id = `${containerId}_navHud`;
            hud.className = 'gis-nav-hud';
            mapEl.parentNode.insertBefore(hud, mapEl);
        }
        return hud;
    }

    /**
     * Starts Google Maps-style Focused Route Navigation from Personnel Start Location to Pinpointed Bin
     */
    function startBinRoute(containerId, reportId, destLat, destLng, trackingCode, locationDesc, status) {
        const inst = mapInstances[containerId];
        if (!inst) return;

        const { map, markersLayer, routeLayerGroup } = inst;
        destLat = parseFloat(destLat);
        destLng = parseFloat(destLng);

        // 1. Hide all other markers so map focuses solely on the selected bin & route
        if (map.hasLayer(markersLayer)) {
            map.removeLayer(markersLayer);
        }
        routeLayerGroup.clearLayers();

        let startLat = inst.startCoords ? inst.startCoords[0] : DEFAULT_START_ORIGIN[0];
        let startLng = inst.startCoords ? inst.startCoords[1] : DEFAULT_START_ORIGIN[1];

        const hud = ensureNavHud(containerId);

        function renderRoute(sLat, sLng) {
            inst.startCoords = [sLat, sLng];
            routeLayerGroup.clearLayers();

            // Draggable Start Marker (Origin)
            const startMarker = L.marker([sLat, sLng], {
                icon: createStartOriginIcon(),
                draggable: true
            }).addTo(routeLayerGroup);
            startMarker.bindTooltip("<strong>Start Location (Personnel)</strong><br>Drag pin to adjust starting point", { direction: 'top' });

            startMarker.on('dragend', function (e) {
                const pos = e.target.getLatLng();
                renderRoute(pos.lat, pos.lng);
            });

            // Focused Destination Bin Marker
            const destMarker = L.marker([destLat, destLng], {
                icon: createDestinationIcon(status)
            }).addTo(routeLayerGroup);

            // Pulse target ring around destination bin
            L.circle([destLat, destLng], {
                color: '#2563eb',
                fillColor: '#3b82f6',
                fillOpacity: 0.18,
                radius: 28,
                weight: 2
            }).addTo(routeLayerGroup);

            destMarker.bindPopup(`
                <div style="min-width: 210px; font-family: 'Inter', sans-serif;">
                    <div class="badge badge-status-pending mb-1">Focused Destination Bin</div>
                    <div class="fw-bold text-dark">${trackingCode}</div>
                    <div class="small text-secondary mb-2"><i class="bi bi-geo-alt text-danger me-1"></i>${locationDesc}</div>
                    <a href="/personnel/report/${reportId}" class="btn btn-sm btn-brand w-100">Mark Cleaned / Collected</a>
                </div>
            `).openPopup();

            // Fetch street-following route from OSRM
            const osrmUrl = `https://router.project-osrm.org/route/v1/driving/${sLng},${sLat};${destLng},${destLat}?overview=full&geometries=geojson`;
            fetch(osrmUrl)
                .then(res => res.json())
                .then(data => {
                    if (data && data.routes && data.routes.length > 0) {
                        const route = data.routes[0];
                        const coords = route.geometry.coordinates.map(c => [c[1], c[0]]);
                        const distMeters = route.distance;
                        const durationMins = Math.max(1, Math.round(route.duration / 60));

                        // Outer white casing + Inner Google Maps blue line
                        L.polyline(coords, { color: '#ffffff', weight: 9, opacity: 0.9 }).addTo(routeLayerGroup);
                        const routeLine = L.polyline(coords, {
                            color: '#2563eb',
                            weight: 5,
                            opacity: 0.95,
                            lineCap: 'round',
                            lineJoin: 'round'
                        }).addTo(routeLayerGroup);

                        map.fitBounds(routeLine.getBounds(), { padding: [55, 55], maxZoom: 18 });
                        updateHudBanner(sLat, sLng, distMeters, durationMins);
                    } else {
                        drawFallbackRoute(sLat, sLng);
                    }
                })
                .catch(() => {
                    drawFallbackRoute(sLat, sLng);
                });
        }

        function drawFallbackRoute(sLat, sLng) {
            const coords = [[sLat, sLng], [destLat, destLng]];
            const distMeters = haversineMeters(sLat, sLng, destLat, destLng);
            const durationMins = Math.max(1, Math.round(distMeters / 250));

            L.polyline(coords, { color: '#ffffff', weight: 8, opacity: 0.9 }).addTo(routeLayerGroup);
            const routeLine = L.polyline(coords, {
                color: '#2563eb',
                weight: 4,
                dashArray: '8, 8'
            }).addTo(routeLayerGroup);

            map.fitBounds(routeLine.getBounds(), { padding: [55, 55], maxZoom: 18 });
            updateHudBanner(sLat, sLng, distMeters, durationMins);
        }

        function updateHudBanner(sLat, sLng, distMeters, durationMins) {
            if (!hud) return;
            const gmapsUrl = `https://www.google.com/maps/dir/?api=1&origin=${sLat},${sLng}&destination=${destLat},${destLng}&travelmode=driving`;
            hud.className = 'gis-nav-hud active';
            hud.innerHTML = `
                <div class="d-flex flex-wrap justify-content-between align-items-center gap-3">
                    <div>
                        <div class="d-flex align-items-center gap-2 mb-1">
                            <span class="gis-nav-route-badge"><i class="bi bi-cursor-fill me-1"></i>Focused Bin Navigation</span>
                            <span class="fw-bold text-white small font-monospace">${trackingCode}</span>
                            <span class="badge bg-primary">${formatDistance(distMeters)} &bull; ~${durationMins} min</span>
                        </div>
                        <div class="small text-light opacity-75">
                            <i class="bi bi-truck text-info me-1"></i><strong>Start:</strong> Personnel Location (${sLat.toFixed(4)}, ${sLng.toFixed(4)})
                            <span class="mx-1">&rarr;</span>
                            <i class="bi bi-geo-alt-fill text-warning me-1"></i><strong>Destination:</strong> ${locationDesc}
                        </div>
                    </div>
                    <div class="d-flex flex-wrap align-items-center gap-2">
                        <button type="button" class="btn btn-xs btn-outline-light" onclick="EcoGIS.useMyGpsForRoute('${containerId}', ${reportId}, ${destLat}, ${destLng}, '${trackingCode}', '${locationDesc.replace(/'/g, "\\'")}', '${status}')">
                            <i class="bi bi-crosshair me-1"></i>My GPS Start
                        </button>
                        <a href="${gmapsUrl}" target="_blank" rel="noopener" class="btn btn-xs btn-outline-light">
                            <i class="bi bi-box-arrow-up-right me-1"></i>Google Maps
                        </a>
                        <a href="/personnel/report/${reportId}" class="btn btn-xs btn-brand">
                            <i class="bi bi-check2-circle me-1"></i>Mark Cleaned / Collected
                        </a>
                        <button type="button" class="btn btn-xs btn-danger" onclick="EcoGIS.exitBinRoute('${containerId}')">
                            <i class="bi bi-x-lg me-1"></i>Exit Focus
                        </button>
                    </div>
                </div>
            `;
        }

        renderRoute(startLat, startLng);
    }

    function useMyGpsForRoute(containerId, reportId, destLat, destLng, trackingCode, locationDesc, status) {
        if (!navigator.geolocation) {
            alert('Geolocation is not supported by your browser. You can drag the blue START pin directly on the map.');
            return;
        }
        navigator.geolocation.getCurrentPosition(
            function (pos) {
                const inst = mapInstances[containerId];
                if (inst) {
                    inst.startCoords = [pos.coords.latitude, pos.coords.longitude];
                    startBinRoute(containerId, reportId, destLat, destLng, trackingCode, locationDesc, status);
                }
            },
            function () {
                alert('Could not access your GPS. You can drag the blue START pin anywhere on the map to set your starting point.');
            },
            { enableHighAccuracy: true, timeout: 6000 }
        );
    }

    function exitBinRoute(containerId) {
        const inst = mapInstances[containerId];
        if (!inst) return;
        const { map, markersLayer, routeLayerGroup } = inst;
        routeLayerGroup.clearLayers();
        if (!map.hasLayer(markersLayer)) {
            map.addLayer(markersLayer);
        }
        const hud = document.getElementById(`${containerId}_navHud`);
        if (hud) {
            hud.className = 'gis-nav-hud';
            hud.innerHTML = '';
        }
        map.setView(POBLACION_CENTER, DEFAULT_ZOOM);
    }

    /**
     * SHARED GIS REPORTS MAP
     */
    function initReportsMap(containerId, options = {}) {
        const map = createBaseMap(containerId, options);
        addBoundaryLayer(map);
        addLegendControl(map);

        const markersLayer = L.layerGroup().addTo(map);
        const routeLayerGroup = L.layerGroup().addTo(map);

        mapInstances[containerId] = {
            map,
            markersLayer,
            routeLayerGroup,
            startCoords: DEFAULT_START_ORIGIN.slice()
        };

        function loadReports(filterStatus = 'all', filterCategory = 'all') {
            exitBinRoute(containerId);
            markersLayer.clearLayers();

            let url = '/api/reports-geojson?';
            if (filterStatus && filterStatus !== 'all') url += `status=${encodeURIComponent(filterStatus)}&`;
            if (filterCategory && filterCategory !== 'all') url += `category=${encodeURIComponent(filterCategory)}&`;

            fetch(url)
                .then(res => res.json())
                .then(geojson => {
                    geojson.features.forEach(feature => {
                        const coords = feature.geometry.coordinates;
                        const props = feature.properties;
                        const icon = createStatusIcon(props.status);

                        const marker = L.marker([coords[1], coords[0]], { icon: icon });

                        let photoHtml = '';
                        if (props.photo_url) {
                            photoHtml = `<div class="mt-2 text-center"><img src="${props.photo_url}" class="img-fluid rounded border" style="max-height: 110px; object-fit: cover;" alt="Reported Bin Photo"></div>`;
                        }

                        let staffDetails = '';
                        if (props.resident_name) {
                            staffDetails += `<div class="small text-secondary"><strong>Reported by:</strong> ${props.resident_name}</div>`;
                        }
                        if (props.resolved_by_name) {
                            staffDetails += `<div class="small text-success fw-semibold"><strong>${props.status} by:</strong> ${props.resolved_by_name} (${props.resolved_at || ''})</div>`;
                        }

                        const safeLoc = (props.location_description || '').replace(/'/g, "\\'");
                        let actionBtn = '';
                        if (options.role === 'personnel') {
                            const startNavBtn = `
                                <button type="button" class="btn btn-sm btn-primary w-100 mt-2 d-flex align-items-center justify-content-center gap-1"
                                    onclick="EcoGIS.startBinRoute('${containerId}', ${props.id}, ${coords[1]}, ${coords[0]}, '${props.tracking_code}', '${safeLoc}', '${props.status}')">
                                    <i class="bi bi-cursor-fill"></i> <span>Start Route to Bin</span>
                                </button>
                            `;
                            if (props.status === 'Pending') {
                                actionBtn = `
                                    ${startNavBtn}
                                    <a href="/personnel/report/${props.id}" class="btn btn-sm btn-brand w-100 mt-1">Mark Cleaned / Collected</a>
                                `;
                            } else {
                                actionBtn = `
                                    ${startNavBtn}
                                    <a href="/personnel/report/${props.id}" class="btn btn-sm btn-outline-secondary w-100 mt-1">View Report Details</a>
                                `;
                            }
                        } else if (options.role === 'admin') {
                            actionBtn = `<a href="/admin/report/${props.id}" class="btn btn-sm btn-outline-secondary w-100 mt-2">View Monitoring Details</a>`;
                        } else if (options.role === 'resident') {
                            actionBtn = `<a href="/resident/report/${props.id}" class="btn btn-sm btn-outline-secondary w-100 mt-2">View Report Status</a>`;
                        }

                        const statePill = props.status === 'Pending'
                            ? `<span class="badge badge-status-pending">Outstanding (${props.status})</span>`
                            : `<span class="badge badge-status-completed">Addressed (${props.status})</span>`;

                        const popupContent = `
                            <div style="min-width: 230px; font-family: 'Inter', system-ui, sans-serif;">
                                <div class="d-flex justify-content-between align-items-center mb-2 gap-2">
                                    ${statePill}
                                    <small class="text-secondary font-monospace">${props.tracking_code}</small>
                                </div>
                                <div class="mb-1 text-dark fw-bold" style="font-size: 0.9rem;">${props.title}</div>
                                <div class="small text-dark mb-1"><i class="bi bi-geo-alt text-danger me-1"></i>${props.location_description}</div>
                                <div class="small text-secondary mb-1">Submitted: ${props.submitted_at}</div>
                                ${staffDetails}
                                ${photoHtml}
                                ${actionBtn}
                            </div>
                        `;

                        marker.bindPopup(popupContent);
                        markersLayer.addLayer(marker);
                    });
                })
                .catch(err => console.error('Error fetching reports GeoJSON:', err));
        }

        loadReports(options.initialStatus || 'all', options.initialCategory || 'all');

        return { map, loadReports };
    }

    /**
     * SINGLE REPORT DETAIL MAP (Supports Start Route Navigation for Personnel)
     */
    function initDetailMap(containerId, lat, lng, trackingCode, status, locationDesc = 'Pinpointed Bin Location') {
        const map = createBaseMap(containerId, { center: [lat, lng], zoom: 17 });
        addBoundaryLayer(map);

        const markersLayer = L.layerGroup().addTo(map);
        const routeLayerGroup = L.layerGroup().addTo(map);

        const icon = createStatusIcon(status);
        const marker = L.marker([lat, lng], { icon: icon }).addTo(markersLayer);
        const label = STATUS_LABELS[status] || status;
        marker.bindPopup(`<strong>${trackingCode}</strong><br>Status: <em>${label}</em><br>Lat: ${lat}<br>Lng: ${lng}`).openPopup();

        L.circle([lat, lng], {
            color: STATUS_COLORS[status] || '#059669',
            fillColor: STATUS_COLORS[status] || '#059669',
            fillOpacity: 0.14,
            radius: 35
        }).addTo(markersLayer);

        mapInstances[containerId] = {
            map,
            markersLayer,
            routeLayerGroup,
            startCoords: DEFAULT_START_ORIGIN.slice()
        };

        return map;
    }

    return {
        POBLACION_CENTER,
        STATUS_COLORS,
        createBaseMap,
        addBoundaryLayer,
        initReportPickerMap,
        initReportsMap,
        initDetailMap,
        startBinRoute,
        useMyGpsForRoute,
        exitBinRoute
    };
})();
