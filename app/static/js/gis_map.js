/**
 * Linis-Link - GIS Mapping Module
 * A Proposed Waste Management System for Minglanilla, Cebu
 * Pilot Area: Barangay Poblacion Ward 1, Minglanilla, Cebu, Philippines
 * Powered by Leaflet.js & OpenStreetMap
 *
 * Scope compliance: Manual citizen pinpointing & shared GIS visualization only
 * (no real-time GPS vehicle tracking or automated route optimization).
 */

const EcoGIS = (function () {
    // Center point: Barangay Poblacion Ward 1 Barangay Hall (Caballero St.), Minglanilla
    const POBLACION_CENTER = [10.2445, 123.7980];
    const DEFAULT_ZOOM = 17;

    // Registry of active map instances by containerId
    const mapInstances = {};

    // Status colors matching LinisLink workflow statuses
    const STATUS_COLORS = {
        'Submitted': '#ef4444',      // Red Pin - Submitted
        'Pending': '#ef4444',        // Red Pin - Pending
        'Pending Review': '#ef4444', // Red Pin - Pending Review
        'Approved': '#0284c7',       // Sky Blue Pin - Approved by Officer
        'Assigned': '#6366f1',       // Indigo Pin - Assigned to Collector
        'In Progress': '#f59e0b',    // Orange Pin - In Progress
        'Collected': '#16a34a',      // Green Pin - Completed (Collected)
        'Cleaned': '#16a34a',        // Green Pin - Completed (Cleaned)
        'Completed': '#16a34a',      // Green Pin - Completed
        'Rejected': '#64748b'        // Slate Pin - Rejected
    };

    const STATUS_LABELS = {
        'Submitted': 'Pending Review',
        'Pending': 'Pending Review',
        'Pending Review': 'Pending Review',
        'Approved': 'Approved',
        'Assigned': 'Assigned',
        'In Progress': 'In Progress',
        'Collected': 'Completed (Collected)',
        'Cleaned': 'Completed (Cleaned)',
        'Completed': 'Completed',
        'Rejected': 'Rejected'
    };

    const OUTSTANDING_STATUSES = new Set([
        'Submitted', 'Pending', 'Pending Review', 'Approved', 'Assigned', 'In Progress'
    ]);

    function escapeHtml(val) {
        if (val === null || val === undefined) return '';
        return String(val)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function safeImageUrl(url) {
        if (!url || typeof url !== 'string') return '';
        if (url.startsWith('/static/uploads/')) return escapeHtml(url);
        return '';
    }

    function createStatusIcon(status) {
        const color = STATUS_COLORS[status] || '#ef4444';
        return L.divIcon({
            className: 'custom-leaflet-marker',
            html: `<div style="
                background-color: ${color};
                width: 30px;
                height: 30px;
                border-radius: 50% 50% 50% 0;
                transform: rotate(-45deg);
                border: 2.5px solid #ffffff;
                box-shadow: 0 3px 8px rgba(15, 23, 42, 0.35);
                display: flex;
                align-items: center;
                justify-content: center;
            ">
                <span style="transform: rotate(45deg); width: 9px; height: 9px; background: #ffffff; border-radius: 50%;"></span>
            </div>`,
            iconSize: [30, 30],
            iconAnchor: [15, 30],
            popupAnchor: [0, -28]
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

        setTimeout(function () {
            map.invalidateSize();
        }, 150);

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
                            "<strong>Barangay Poblacion Ward 1</strong><br>Designated Service Area (Approximate), Minglanilla, Cebu",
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
        const legend = L.control({ position: 'bottomleft' });
        legend.onAdd = function () {
            const div = L.DomUtil.create('div', 'map-legend-box');
            div.innerHTML = `
                <div class="map-legend-item">
                    <span class="legend-dot" style="background-color: #ef4444;"></span>
                    <span>Pending</span>
                </div>
                <div class="map-legend-item">
                    <span class="legend-dot" style="background-color: #6366f1;"></span>
                    <span>Assigned</span>
                </div>
                <div class="map-legend-item">
                    <span class="legend-dot" style="background-color: #f59e0b;"></span>
                    <span>In Progress</span>
                </div>
                <div class="map-legend-item">
                    <span class="legend-dot" style="background-color: #16a34a;"></span>
                    <span>Completed</span>
                </div>
            `;
            return div;
        };
        legend.addTo(map);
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

            fetch(`/api/validate-coords?lat=${encodeURIComponent(lat)}&lng=${encodeURIComponent(lng)}`)
                .then(res => res.json())
                .then(data => {
                    if (previewEl) {
                        if (data.valid) {
                            const locLabel = data.location_label || 'Barangay Poblacion Ward 1, Minglanilla';
                            const locInput = document.getElementById('location_description');
                            if (locInput) {
                                locInput.value = locLabel;
                            }
                            previewEl.className = 'coordinate-preview-box valid mt-3 text-center';
                            previewEl.innerHTML = `
                                <div class="text-success fw-semibold small mb-1 d-flex align-items-center justify-content-center gap-1">
                                    <i class="bi bi-check-circle-fill"></i> <span>Pinpointed: ${escapeHtml(locLabel)}</span>
                                </div>
                                <div class="small text-secondary font-monospace">${escapeHtml(lat)}, ${escapeHtml(lng)}</div>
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
                                    <i class="bi bi-x-circle-fill"></i> <span>Outside Barangay Poblacion Ward 1 Service Area</span>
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
        } else {
            const urlParams = new URLSearchParams(window.location.search);
            const qLat = parseFloat(urlParams.get('lat'));
            const qLng = parseFloat(urlParams.get('lng'));
            if (!isNaN(qLat) && !isNaN(qLng)) {
                setMarker(qLat, qLng);
            }
        }

        return { map, setMarker };
    }

    /**
     * SHARED GIS REPORTS MAP
     */
    function initReportsMap(containerId, options = {}) {
        const map = createBaseMap(containerId, options);
        addBoundaryLayer(map);
        addLegendControl(map);

        const markersLayer = L.layerGroup().addTo(map);
        mapInstances[containerId] = { map, markersLayer };

        function loadReports(filterStatus = 'all', filterCategory = 'all') {
            markersLayer.clearLayers();

            let url = '/api/reports-geojson?';
            if (filterStatus && filterStatus !== 'all') url += `status=${encodeURIComponent(filterStatus)}&`;
            if (filterCategory && filterCategory !== 'all') url += `category=${encodeURIComponent(filterCategory)}&`;

            fetch(url)
                .then(res => res.json())
                .then(geojson => {
                    (geojson.features || []).forEach(feature => {
                        const coords = feature.geometry.coordinates;
                        const props = feature.properties || {};
                        const icon = createStatusIcon(props.status);

                        const marker = L.marker([coords[1], coords[0]], { icon: icon });

                        let photoHtml = '';
                        const cleanPhoto = safeImageUrl(props.photo_url);
                        if (cleanPhoto) {
                            photoHtml = `<div class="mt-2 text-center"><img src="${cleanPhoto}" class="img-fluid rounded border" style="max-height: 110px; object-fit: cover;" alt="Reported Bin Photo"></div>`;
                        }

                        let staffDetails = '';
                        if (props.resident_name) {
                            staffDetails += `<div class="small text-secondary"><strong>Reported by:</strong> ${escapeHtml(props.resident_name)}</div>`;
                        }
                        if (props.assigned_to_name) {
                            staffDetails += `<div class="small text-primary fw-semibold"><strong>Assigned to:</strong> ${escapeHtml(props.assigned_to_name)}</div>`;
                        }
                        if (props.resolved_by_name) {
                            staffDetails += `<div class="small text-success fw-semibold"><strong>${escapeHtml(props.status)} by:</strong> ${escapeHtml(props.resolved_by_name)} (${escapeHtml(props.resolved_at || '')})</div>`;
                        }

                        const reportId = parseInt(props.id, 10);
                        let actionBtn = '';
                        if (!isNaN(reportId)) {
                            if (options.role === 'personnel') {
                                if (OUTSTANDING_STATUSES.has(props.status)) {
                                    actionBtn = `<a href="/personnel/report/${reportId}" class="btn btn-sm btn-brand w-100 mt-2">Mark Cleaned / Collected</a>`;
                                } else {
                                    actionBtn = `<a href="/personnel/report/${reportId}" class="btn btn-sm btn-outline-secondary w-100 mt-2">View Report Details</a>`;
                                }
                            } else if (options.role === 'admin' || options.role === 'officer') {
                                actionBtn = `<a href="/admin/report/${reportId}" class="btn btn-sm btn-outline-secondary w-100 mt-2">Review &amp; Assign Report</a>`;
                            } else if (options.role === 'resident') {
                                actionBtn = `<a href="/resident/report/${reportId}" class="btn btn-sm btn-outline-secondary w-100 mt-2">View Report Status</a>`;
                            }
                        }

                        let statePill;
                        if (props.status === 'Rejected') {
                            statePill = `<span class="badge badge-status-rejected">Rejected</span>`;
                        } else if (props.status === 'In Progress') {
                            statePill = `<span class="badge badge-status-inprogress">Outstanding (In Progress)</span>`;
                        } else if (props.status === 'Assigned' || props.status === 'Approved') {
                            statePill = `<span class="badge badge-status-assigned">Outstanding (${escapeHtml(props.status)})</span>`;
                        } else if (OUTSTANDING_STATUSES.has(props.status)) {
                            statePill = `<span class="badge badge-status-pending">Outstanding (${escapeHtml(props.status)})</span>`;
                        } else {
                            statePill = `<span class="badge badge-status-completed">Addressed (${escapeHtml(props.status)})</span>`;
                        }

                        const popupContent = `
                            <div style="min-width: 230px; font-family: 'Inter', system-ui, sans-serif;">
                                <div class="d-flex justify-content-between align-items-center mb-2 gap-2">
                                    ${statePill}
                                    <small class="text-secondary font-monospace">${escapeHtml(props.tracking_code)}</small>
                                </div>
                                <div class="mb-1 text-dark fw-bold" style="font-size: 0.9rem;">${escapeHtml(props.title)}</div>
                                <div class="small text-dark mb-1"><i class="bi bi-geo-alt text-danger me-1"></i>${escapeHtml(props.location_description)}</div>
                                <div class="small text-secondary mb-1">Submitted: ${escapeHtml(props.submitted_at)}</div>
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
     * SINGLE REPORT DETAIL MAP
     */
    function initDetailMap(containerId, lat, lng, trackingCode, status) {
        const map = createBaseMap(containerId, { center: [lat, lng], zoom: 17 });
        addBoundaryLayer(map);

        const markersLayer = L.layerGroup().addTo(map);
        const icon = createStatusIcon(status);
        const marker = L.marker([lat, lng], { icon: icon }).addTo(markersLayer);
        const label = STATUS_LABELS[status] || status;
        marker.bindPopup(
            `<strong>${escapeHtml(trackingCode)}</strong><br>Status: <em>${escapeHtml(label)}</em><br>Lat: ${escapeHtml(lat)}<br>Lng: ${escapeHtml(lng)}`
        ).openPopup();

        L.circle([lat, lng], {
            color: STATUS_COLORS[status] || '#059669',
            fillColor: STATUS_COLORS[status] || '#059669',
            fillOpacity: 0.14,
            radius: 35
        }).addTo(markersLayer);

        mapInstances[containerId] = { map, markersLayer };
        return map;
    }

    return {
        POBLACION_CENTER,
        STATUS_COLORS,
        escapeHtml,
        createBaseMap,
        addBoundaryLayer,
        initReportPickerMap,
        initReportsMap,
        initDetailMap
    };
})();
