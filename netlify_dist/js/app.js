/**
 * LinisLink — Complete Client-Side Web & GIS Application for Netlify
 * A Community-Based Waste Collection and Management Monitoring System
 * Pilot Area: Barangay Poblacion (Wards 1–4), Minglanilla, Cebu, Philippines
 */

const POBLACION_POLYGON = [
    [10.2520, 123.7935],
    [10.2545, 123.7982],
    [10.2512, 123.8038],
    [10.2455, 123.8050],
    [10.2392, 123.8015],
    [10.2360, 123.7940],
    [10.2390, 123.7895],
    [10.2465, 123.7890],
    [10.2520, 123.7935]
];

const BBOX = {
    min_lat: 10.2350,
    max_lat: 10.2560,
    min_lng: 123.7870,
    max_lng: 123.8065
};

const POBLACION_LANDMARKS = [
    { name: 'Minglanilla Municipal Hall', lat: 10.2458, lng: 123.7968, zone: 'Poblacion Ward 3' },
    { name: 'Immaculate Heart of Mary Parish Church', lat: 10.2452, lng: 123.7963, zone: 'Poblacion Ward 3' },
    { name: 'Minglanilla Public Market', lat: 10.2440, lng: 123.7972, zone: 'Poblacion Ward 1' },
    { name: 'Minglanilla Central Elementary School', lat: 10.2435, lng: 123.7955, zone: 'Poblacion Ward 2' },
    { name: 'Poblacion Ward 1 Barangay Hall (Caballero St.)', lat: 10.2445, lng: 123.7980, zone: 'Poblacion Ward 1' },
    { name: 'Poblacion Ward 2 Barangay Hall (Ward 2-Tulay Rd)', lat: 10.2430, lng: 123.7940, zone: 'Poblacion Ward 2' },
    { name: 'Poblacion Ward 3 Barangay Hall (Villordon St.)', lat: 10.2461, lng: 123.7963, zone: 'Poblacion Ward 3' },
    { name: 'Poblacion Ward 4 Barangay Hall', lat: 10.2466, lng: 123.7941, zone: 'Poblacion Ward 4' }
];

const WASTE_CATEGORIES = [
    'Overflowing Bin',
    'Full Garbage Bin',
    'Uncollected Garbage',
    'Bins Needing Cleaning',
    'Scattered Waste',
    'Special Collection Request'
];

// Built-in SVG Data URI Thumbnails matching the LinisLink UI Mockup
const SAMPLE_THUMBNAILS = {
    bin: "data:image/svg+xml;utf8," + encodeURIComponent(`
        <svg xmlns="http://www.w3.org/2000/svg" width="120" height="120" viewBox="0 0 120 120">
            <rect width="120" height="120" rx="16" fill="#dcfce7"/>
            <rect x="0" y="84" width="120" height="36" fill="#bbf7d0"/>
            <circle cx="48" cy="36" r="14" fill="#fde047"/>
            <circle cx="68" cy="34" r="15" fill="#cbd5e1"/>
            <circle cx="58" cy="30" r="12" fill="#fca5a5"/>
            <path d="M34 42H86L80 98H40L34 42Z" fill="#15803d"/>
            <rect x="30" y="37" width="60" height="8" rx="4" fill="#166534"/>
            <circle cx="60" cy="68" r="11" fill="#ffffff" fill-opacity="0.25"/>
        </svg>
    `),
    bags: "data:image/svg+xml;utf8," + encodeURIComponent(`
        <svg xmlns="http://www.w3.org/2000/svg" width="120" height="120" viewBox="0 0 120 120">
            <rect width="120" height="120" rx="16" fill="#dbeafe"/>
            <rect x="0" y="85" width="120" height="35" fill="#bfdbfe"/>
            <ellipse cx="45" cy="74" rx="22" ry="20" fill="#1e293b"/>
            <ellipse cx="74" cy="76" rx="22" ry="18" fill="#334155"/>
            <ellipse cx="60" cy="60" rx="20" ry="18" fill="#0f172a"/>
            <circle cx="35" cy="84" r="7" fill="#38bdf8"/>
            <circle cx="84" cy="84" r="7" fill="#facc15"/>
        </svg>
    `),
    cleaned: "data:image/svg+xml;utf8," + encodeURIComponent(`
        <svg xmlns="http://www.w3.org/2000/svg" width="120" height="120" viewBox="0 0 120 120">
            <rect width="120" height="120" rx="16" fill="#ecfdf5"/>
            <rect x="0" y="85" width="120" height="35" fill="#a7f3d0"/>
            <path d="M38 44H82L77 95H43L38 44Z" fill="#059669"/>
            <rect x="34" y="38" width="52" height="8" rx="4" fill="#047857"/>
            <path d="M51 68L58 75L71 60" stroke="#ffffff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
        </svg>
    `)
};

function getReportThumb(r) {
    if (r.photo_data_url) return r.photo_data_url;
    if (r.current_status === 'In Progress') return SAMPLE_THUMBNAILS.bags;
    if (r.current_status === 'Collected' || r.current_status === 'Cleaned' || r.current_status === 'Completed') {
        return SAMPLE_THUMBNAILS.cleaned;
    }
    return SAMPLE_THUMBNAILS.bin;
}

function isPointInPoblacion(lat, lng) {
    lat = parseFloat(lat);
    lng = parseFloat(lng);
    if (isNaN(lat) || isNaN(lng)) return false;

    if (!(BBOX.min_lat <= lat && lat <= BBOX.max_lat && BBOX.min_lng <= lng && lng <= BBOX.max_lng)) {
        return false;
    }

    const polygon = POBLACION_POLYGON;
    const n = polygon.length;
    let inside = false;
    let [p1_lat, p1_lng] = polygon[0];

    for (let i = 1; i <= n; i++) {
        const [p2_lat, p2_lng] = polygon[i % n];
        if (Math.min(p1_lat, p2_lat) < lat && lat <= Math.max(p1_lat, p2_lat)) {
            if (lng <= Math.max(p1_lng, p2_lng)) {
                let x_intersection = p1_lng;
                if (p1_lat !== p2_lat) {
                    x_intersection = (lat - p1_lat) * (p2_lng - p1_lng) / (p2_lat - p1_lat) + p1_lng;
                }
                if (p1_lng === p2_lng || lng <= x_intersection) {
                    inside = !inside;
                }
            }
        }
        p1_lat = p2_lat;
        p1_lng = p2_lng;
    }
    return inside;
}

function getNearestLandmarkLabel(lat, lng) {
    const latF = parseFloat(lat);
    const lngF = parseFloat(lng);
    if (isNaN(latF) || isNaN(lngF)) return 'Barangay Poblacion, Minglanilla, Cebu';
    let nearest = null;
    let minDistSq = Infinity;
    for (const lm of POBLACION_LANDMARKS) {
        const dLat = latF - lm.lat;
        const dLng = lngF - lm.lng;
        const distSq = dLat * dLat + dLng * dLng;
        if (distSq < minDistSq) {
            minDistSq = distSq;
            nearest = lm;
        }
    }
    if (nearest) {
        return `Near ${nearest.name}, ${nearest.zone}, Minglanilla`;
    }
    return `Poblacion, Minglanilla (${latF.toFixed(5)}, ${lngF.toFixed(5)})`;
}

function getPoblacionGeoJSON() {
    const coordinates = POBLACION_POLYGON.map(([lat, lng]) => [lng, lat]);
    return {
        type: 'FeatureCollection',
        features: [
            {
                type: 'Feature',
                properties: {
                    name: 'Barangay Poblacion, Minglanilla, Cebu',
                    wards: 'Wards 1, 2, 3, and 4',
                    municipality: 'Minglanilla',
                    province: 'Cebu'
                },
                geometry: {
                    type: 'Polygon',
                    coordinates: [coordinates]
                }
            }
        ]
    };
}

function formatDateTime(isoStr) {
    if (!isoStr) return 'N/A';
    const d = new Date(isoStr);
    if (isNaN(d.getTime())) return isoStr;
    return d.toLocaleString('en-US', {
        month: 'short',
        day: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        hour12: true
    });
}

function formatRelativeAgo(isoStr) {
    if (!isoStr) return 'Just now';
    const diffMs = Date.now() - new Date(isoStr).getTime();
    const mins = Math.max(1, Math.round(diffMs / 60000));
    if (mins < 60) return `${mins} mins ago`;
    const hrs = Math.round(mins / 60);
    if (hrs < 24) return `${hrs} hour${hrs > 1 ? 's' : ''} ago`;
    const days = Math.round(hrs / 24);
    return `${days} day${days > 1 ? 's' : ''} ago`;
}

function statusBadgeClass(status) {
    const mapping = {
        'Pending': 'badge-status-pending',
        'In Progress': 'badge-status-inprogress',
        'Collected': 'badge-status-completed',
        'Cleaned': 'badge-status-collected',
        'Completed': 'badge-status-completed'
    };
    return mapping[status] || 'badge-status-pending';
}

function uiStatusLabel(status) {
    if (status === 'Pending') return 'Pending';
    if (status === 'In Progress') return 'In Progress';
    return 'Completed';
}

function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

/* ==========================================================================
   Persistent Client-Side Database (localStorage)
   ========================================================================== */
const EcoStore = (function () {
    const STORAGE_KEY = 'linislink_minglanilla_db_v3';

    const DEFAULT_USERS = [
        {
            id: 1,
            full_name: 'Engr. Roberto Alcantara',
            email: 'admin@linislink.ph',
            username: 'admin',
            password: 'AdminPass123!',
            role: 'admin',
            phone_number: '0917-555-0100',
            account_status: 'active',
            created_at: '2026-10-01T08:00:00.000Z'
        },
        {
            id: 2,
            full_name: 'Danilo Santos',
            email: 'collector1@linislink.ph',
            username: 'danilo_collector',
            password: 'CollectorPass123!',
            role: 'personnel',
            phone_number: '0918-555-0201',
            account_status: 'active',
            created_at: '2026-10-01T08:05:00.000Z'
        },
        {
            id: 3,
            full_name: 'Ramon Fernandez',
            email: 'collector2@linislink.ph',
            username: 'ramon_collector',
            password: 'CollectorPass123!',
            role: 'personnel',
            phone_number: '0918-555-0202',
            account_status: 'active',
            created_at: '2026-10-01T08:10:00.000Z'
        },
        {
            id: 4,
            full_name: 'Juan Dela Cruz',
            email: 'juan.delacruz@gmail.com',
            username: 'juandc',
            password: 'ResidentPass123!',
            role: 'resident',
            phone_number: '0919-555-0301',
            account_status: 'active',
            created_at: '2026-10-01T08:15:00.000Z'
        },
        {
            id: 5,
            full_name: 'Maria Clara Santos',
            email: 'maria.santos@gmail.com',
            username: 'mariaclara',
            password: 'ResidentPass123!',
            role: 'resident',
            phone_number: '0919-555-0302',
            account_status: 'active',
            created_at: '2026-10-01T08:20:00.000Z'
        }
    ];

    function buildDefaultSeedState() {
        const now = Date.now();
        const hr = 3600 * 1000;
        const reports = [
            {
                id: 1,
                tracking_code: 'LL-2026-101A',
                resident_id: 4,
                title: 'Overflowing Waste Bin',
                description: 'Public garbage bin at Poblacion Proper market entrance is overflowing and needs immediate collection.',
                waste_category: 'Overflowing Bin',
                location_description: 'Poblacion Proper, Near Minglanilla Public Market',
                latitude: 10.2440,
                longitude: 123.7972,
                photo_data_url: null,
                current_status: 'Pending',
                resolved_by_id: null,
                collection_proof_photo: null,
                collection_notes: null,
                submission_timestamp: new Date(now - 2 * hr).toISOString(),
                last_updated_timestamp: new Date(now - 2 * hr).toISOString(),
                resolved_timestamp: null
            },
            {
                id: 2,
                tracking_code: 'LL-2026-102B',
                resident_id: 5,
                title: 'Uncollected Garbage',
                description: 'Stacked garbage bags along the roadside pickup point awaiting collection truck.',
                waste_category: 'Uncollected Garbage',
                location_description: 'Poblacion Ward 3, Immaculate Heart of Mary Parish Plaza',
                latitude: 10.2452,
                longitude: 123.7963,
                photo_data_url: null,
                current_status: 'In Progress',
                resolved_by_id: 2,
                collection_proof_photo: null,
                collection_notes: 'Assigned to Danilo Santos (Truck MGL-01) — collection crew en route.',
                submission_timestamp: new Date(now - 3 * hr).toISOString(),
                last_updated_timestamp: new Date(now - 1 * hr).toISOString(),
                resolved_timestamp: null
            },
            {
                id: 3,
                tracking_code: 'LL-2026-103C',
                resident_id: 4,
                title: 'Improper Waste Disposal',
                description: 'Unsegregated plastic and residual waste bags left beside the corner receptacle.',
                waste_category: 'Scattered Waste',
                location_description: 'Near Main Road, Poblacion Ward 1 (Caballero St.)',
                latitude: 10.2445,
                longitude: 123.7980,
                photo_data_url: null,
                current_status: 'Collected',
                resolved_by_id: 2,
                collection_proof_photo: null,
                collection_notes: 'Collected 45 kg of residual waste and cleared roadside corner.',
                submission_timestamp: new Date(now - 5 * hr).toISOString(),
                last_updated_timestamp: new Date(now - 2 * hr).toISOString(),
                resolved_timestamp: new Date(now - 2 * hr).toISOString()
            },
            {
                id: 4,
                tracking_code: 'LL-2026-104D',
                resident_id: 5,
                title: 'Full Garbage Bin',
                description: 'Pinpointed full community garbage bin in Ward 4 awaiting pickup.',
                waste_category: 'Full Garbage Bin',
                location_description: 'Poblacion Ward 4 Barangay Hall Corner, Minglanilla',
                latitude: 10.2466,
                longitude: 123.7941,
                photo_data_url: null,
                current_status: 'Pending',
                resolved_by_id: null,
                collection_proof_photo: null,
                collection_notes: null,
                submission_timestamp: new Date(now - 4 * hr).toISOString(),
                last_updated_timestamp: new Date(now - 4 * hr).toISOString(),
                resolved_timestamp: null
            },
            {
                id: 5,
                tracking_code: 'LL-2026-105E',
                resident_id: 4,
                title: 'Bins Needing Cleaning',
                description: 'Roadside waste bin requires emptying and sanitation.',
                waste_category: 'Bins Needing Cleaning',
                location_description: 'Poblacion Ward 2 (Ward 2-Tulay Road), Minglanilla',
                latitude: 10.2430,
                longitude: 123.7940,
                photo_data_url: null,
                current_status: 'In Progress',
                resolved_by_id: 3,
                collection_proof_photo: null,
                collection_notes: 'Ramon Fernandez dispatched with Eco-Truck MGL-02.',
                submission_timestamp: new Date(now - 6 * hr).toISOString(),
                last_updated_timestamp: new Date(now - 2 * hr).toISOString(),
                resolved_timestamp: null
            },
            {
                id: 6,
                tracking_code: 'LL-2026-106F',
                resident_id: 5,
                title: 'Full Garbage Bin',
                description: 'Pinpointed bin outside the school gate requiring collection and cleaning.',
                waste_category: 'Full Garbage Bin',
                location_description: 'Minglanilla Central Elementary School, Poblacion Ward 2',
                latitude: 10.2435,
                longitude: 123.7955,
                photo_data_url: null,
                current_status: 'Cleaned',
                resolved_by_id: 3,
                collection_proof_photo: null,
                collection_notes: 'Bin emptied, sanitized, and surrounding sidewalk swept clean.',
                submission_timestamp: new Date(now - 9 * hr).toISOString(),
                last_updated_timestamp: new Date(now - 6 * hr).toISOString(),
                resolved_timestamp: new Date(now - 6 * hr).toISOString()
            },
            {
                id: 7,
                tracking_code: 'LL-2026-107G',
                resident_id: 4,
                title: 'Overflowing Waste Bin',
                description: 'Full recyclable and residual bin along Villordon Street.',
                waste_category: 'Overflowing Bin',
                location_description: 'Poblacion Ward 3 Barangay Hall (Villordon St.)',
                latitude: 10.2461,
                longitude: 123.7963,
                photo_data_url: null,
                current_status: 'Pending',
                resolved_by_id: null,
                collection_proof_photo: null,
                collection_notes: null,
                submission_timestamp: new Date(now - 7 * hr).toISOString(),
                last_updated_timestamp: new Date(now - 7 * hr).toISOString(),
                resolved_timestamp: null
            },
            {
                id: 8,
                tracking_code: 'LL-2026-108H',
                resident_id: 5,
                title: 'Full Garbage Bin',
                description: 'Public waste bin near municipal plaza walkway.',
                waste_category: 'Full Garbage Bin',
                location_description: 'Minglanilla Municipal Hall Perimeter, Poblacion Ward 3',
                latitude: 10.2458,
                longitude: 123.7968,
                photo_data_url: null,
                current_status: 'Collected',
                resolved_by_id: 2,
                collection_proof_photo: null,
                collection_notes: 'Collected during morning scheduled route and transported to Minglanilla MRF.',
                submission_timestamp: new Date(now - 12 * hr).toISOString(),
                last_updated_timestamp: new Date(now - 8 * hr).toISOString(),
                resolved_timestamp: new Date(now - 8 * hr).toISOString()
            }
        ];

        const schedules = [
            {
                id: 1,
                area_name: 'Poblacion Proper',
                waste_type: 'Residual Waste',
                collection_day: 'Apr. 25, 2026 (Fri)',
                collection_time: '06:00 AM - 08:30 AM',
                assigned_personnel: 'Danilo Santos',
                vehicle_unit: 'Truck MGL-01',
                status: 'On Schedule'
            },
            {
                id: 2,
                area_name: 'San Francisco / Ward 2',
                waste_type: 'Recyclable',
                collection_day: 'Apr. 26, 2026 (Sat)',
                collection_time: '06:30 AM - 09:00 AM',
                assigned_personnel: 'Ramon Fernandez',
                vehicle_unit: 'Eco-Truck MGL-02',
                status: 'On Schedule'
            },
            {
                id: 3,
                area_name: 'Talima / Ward 3',
                waste_type: 'Biodegradable',
                collection_day: 'Apr. 27, 2026 (Sun)',
                collection_time: '06:00 AM - 08:30 AM',
                assigned_personnel: 'Danilo Santos',
                vehicle_unit: 'Truck MGL-01',
                status: 'On Schedule'
            },
            {
                id: 4,
                area_name: 'Poblacion Ward 1 (Public Market)',
                waste_type: 'Biodegradable',
                collection_day: 'Apr. 28, 2026 (Mon)',
                collection_time: '05:30 AM - 08:00 AM',
                assigned_personnel: 'Ramon Fernandez',
                vehicle_unit: 'Truck MGL-01',
                status: 'On Schedule'
            },
            {
                id: 5,
                area_name: 'Poblacion Ward 4',
                waste_type: 'Residual Waste',
                collection_day: 'Apr. 29, 2026 (Tue)',
                collection_time: '06:00 AM - 09:00 AM',
                assigned_personnel: 'Danilo Santos',
                vehicle_unit: 'Eco-Truck MGL-02',
                status: 'On Schedule'
            }
        ];

        const announcements = [
            {
                id: 1,
                title: 'Minglanilla Poblacion Weekend Community Clean-Up Drive',
                category: 'Clean-Up Drive',
                content: 'Join Barangay Poblacion officials, youth volunteers, and LinisLink coordinators for our monthly street and drainage clean-up starting at Minglanilla Town Plaza.',
                event_date: 'Saturday, 06:00 AM - 10:00 AM',
                location: 'Minglanilla Town Plaza & Poblacion Wards 1–4'
            },
            {
                id: 2,
                title: 'RA 9003 Household & Market Waste Segregation Reminder',
                category: 'Segregation Advisory',
                content: 'All households and commercial stalls in Minglanilla Poblacion are reminded to separate Biodegradable, Recyclable, and Residual waste prior to scheduled truck collection.',
                event_date: 'Effective Daily',
                location: 'Municipality of Minglanilla, Cebu'
            },
            {
                id: 3,
                title: 'Special Recyclable & Bulky Waste Recovery Schedule',
                category: 'Collection Schedule',
                content: 'Residents with recyclable materials (PET bottles, cardboard, metal, glass) may pinpoint their collection point on the LinisLink map every Saturday for MRF pickup.',
                event_date: 'Every Saturday',
                location: 'Barangay Poblacion Wards 1–4'
            }
        ];

        const history = [
            { id: 1, report_id: 1, updated_by_id: 4, previous_status: 'None', new_status: 'Pending', note: 'Resident pinpointed overflowing waste bin on the LinisLink GIS map.', timestamp: new Date(now - 2 * hr).toISOString() },
            { id: 2, report_id: 2, updated_by_id: 5, previous_status: 'None', new_status: 'Pending', note: 'Resident pinpointed uncollected garbage on the LinisLink GIS map.', timestamp: new Date(now - 3 * hr).toISOString() },
            { id: 3, report_id: 2, updated_by_id: 2, previous_status: 'Pending', new_status: 'In Progress', note: 'Assigned to Danilo Santos (Truck MGL-01) — collection crew en route.', timestamp: new Date(now - 1 * hr).toISOString() },
            { id: 4, report_id: 3, updated_by_id: 4, previous_status: 'None', new_status: 'Pending', note: 'Resident pinpointed improper waste disposal on the LinisLink GIS map.', timestamp: new Date(now - 5 * hr).toISOString() },
            { id: 5, report_id: 3, updated_by_id: 2, previous_status: 'Pending', new_status: 'Collected', note: 'Collected 45 kg of residual waste and cleared roadside corner.', timestamp: new Date(now - 2 * hr).toISOString() },
            { id: 6, report_id: 6, updated_by_id: 3, previous_status: 'Pending', new_status: 'Cleaned', note: 'Bin emptied, sanitized, and surrounding sidewalk swept clean.', timestamp: new Date(now - 6 * hr).toISOString() }
        ];

        const notifications = [
            { id: 1, user_id: 4, related_report_id: 1, title: 'Report Submitted (LL-2026-101A)', notification_message: 'Your pinpointed report at Poblacion Proper is now visible on the LinisLink GIS map.', is_read: false, created_timestamp: new Date(now - 2 * hr).toISOString() },
            { id: 2, user_id: 5, related_report_id: 2, title: 'Crew Dispatched: In Progress (LL-2026-102B)', notification_message: 'Danilo Santos (Truck MGL-01) is now en route to collect the reported waste at Parish Plaza.', is_read: false, created_timestamp: new Date(now - 1 * hr).toISOString() },
            { id: 3, user_id: 4, related_report_id: 3, title: 'Waste Collected (LL-2026-103C)', notification_message: 'Your reported concern near Main Road (Caballero St.) has been marked as Collected.', is_read: false, created_timestamp: new Date(now - 2 * hr).toISOString() }
        ];

        return {
            users: JSON.parse(JSON.stringify(DEFAULT_USERS)),
            reports,
            schedules,
            announcements,
            history,
            notifications,
            currentUserId: 1 // Default to Admin view matching the mockup
        };
    }

    function load() {
        try {
            const raw = localStorage.getItem(STORAGE_KEY);
            if (!raw) {
                const init = buildDefaultSeedState();
                save(init);
                return init;
            }
            const parsed = JSON.parse(raw);
            if (!parsed.schedules) parsed.schedules = buildDefaultSeedState().schedules;
            if (!parsed.announcements) parsed.announcements = buildDefaultSeedState().announcements;
            return parsed;
        } catch (e) {
            return buildDefaultSeedState();
        }
    }

    function save(state) {
        try {
            localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
        } catch (e) {
            console.error('Could not save state to localStorage:', e);
        }
    }

    function resetAll() {
        const init = buildDefaultSeedState();
        init.reports = [];
        init.history = [];
        init.notifications = [];
        save(init);
        return init;
    }

    function seedSampleReports() {
        const currentUser = getCurrentUser();
        const seeded = buildDefaultSeedState();
        if (currentUser) seeded.currentUserId = currentUser.id;
        save(seeded);
    }

    function getCurrentUser() {
        const state = load();
        if (!state.currentUserId) return null;
        return state.users.find(u => u.id === state.currentUserId) || null;
    }

    function setCurrentUser(userId) {
        const state = load();
        state.currentUserId = userId;
        save(state);
    }

    function getUserById(id) {
        const state = load();
        return state.users.find(u => u.id === Number(id)) || null;
    }

    function enrichReport(r, state) {
        const resident = state.users.find(u => u.id === r.resident_id) || { full_name: 'Resident', email: '', phone_number: '' };
        const resolved_by = r.resolved_by_id ? (state.users.find(u => u.id === r.resolved_by_id) || null) : null;
        const is_addressed = r.current_status === 'Collected' || r.current_status === 'Cleaned' || r.current_status === 'Completed';
        const is_outstanding = !is_addressed;
        const status_history = state.history
            .filter(h => h.report_id === r.id)
            .sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp))
            .map(h => ({
                ...h,
                updated_by: state.users.find(u => u.id === h.updated_by_id) || { full_name: 'System User', role: 'user' }
            }));

        return {
            ...r,
            resident,
            resolved_by,
            is_outstanding,
            is_addressed,
            ui_status_label: uiStatusLabel(r.current_status),
            monitoring_state_label: is_addressed ? 'Addressed' : 'Outstanding',
            status_history
        };
    }

    function getReports() {
        const state = load();
        return state.reports
            .slice()
            .sort((a, b) => new Date(b.submission_timestamp) - new Date(a.submission_timestamp))
            .map(r => enrichReport(r, state));
    }

    function getReportById(id) {
        const state = load();
        const r = state.reports.find(item => item.id === Number(id));
        if (!r) return null;
        return enrichReport(r, state);
    }

    function createReport({ resident_id, title, description, waste_category, location_description, latitude, longitude, photo_data_url }) {
        const state = load();
        const nextId = state.reports.length > 0 ? Math.max(...state.reports.map(r => r.id)) + 1 : 1;
        const now = new Date().toISOString();
        const randomHex = Math.random().toString(16).substring(2, 6).toUpperCase();
        const tracking_code = `LL-2026-${randomHex}`;

        const newReport = {
            id: nextId,
            tracking_code,
            resident_id,
            title: title || 'Full Garbage Bin',
            description: description || 'Pinpointed full garbage bin requiring collection or cleaning.',
            waste_category: waste_category || 'Full Garbage Bin',
            location_description,
            latitude: parseFloat(latitude),
            longitude: parseFloat(longitude),
            photo_data_url: photo_data_url || null,
            current_status: 'Pending',
            resolved_by_id: null,
            collection_proof_photo: null,
            collection_notes: null,
            submission_timestamp: now,
            last_updated_timestamp: now,
            resolved_timestamp: null
        };

        state.reports.push(newReport);

        const nextHistoryId = state.history.length > 0 ? Math.max(...state.history.map(h => h.id)) + 1 : 1;
        state.history.push({
            id: nextHistoryId,
            report_id: nextId,
            updated_by_id: resident_id,
            previous_status: 'None',
            new_status: 'Pending',
            note: 'Resident pinpointed bin location on the LinisLink GIS map.',
            timestamp: now
        });

        const nextNotifId = state.notifications.length > 0 ? Math.max(...state.notifications.map(n => n.id)) + 1 : 1;
        state.notifications.push({
            id: nextNotifId,
            user_id: resident_id,
            related_report_id: nextId,
            title: `Report Submitted (${tracking_code})`,
            notification_message: `Your pinpointed report at ${location_description} is now live on the LinisLink GIS map.`,
            is_read: false,
            created_timestamp: now
        });

        save(state);
        return enrichReport(newReport, state);
    }

    function updateReportStatus({ report_id, personnel_id, new_status, notes, proof_photo_data_url }) {
        const state = load();
        const r = state.reports.find(item => item.id === Number(report_id));
        if (!r) return null;

        const prevStatus = r.current_status;
        const now = new Date().toISOString();
        const personnel = state.users.find(u => u.id === Number(personnel_id)) || { full_name: 'Personnel' };

        r.current_status = new_status;
        r.resolved_by_id = Number(personnel_id);
        if (new_status === 'Collected' || new_status === 'Cleaned' || new_status === 'Completed') {
            r.resolved_timestamp = now;
        }
        r.last_updated_timestamp = now;
        if (notes) r.collection_notes = notes;
        if (proof_photo_data_url) r.collection_proof_photo = proof_photo_data_url;

        const nextHistoryId = state.history.length > 0 ? Math.max(...state.history.map(h => h.id)) + 1 : 1;
        state.history.push({
            id: nextHistoryId,
            report_id: r.id,
            updated_by_id: Number(personnel_id),
            previous_status: prevStatus,
            new_status: new_status,
            note: notes || `Collection personnel (${personnel.full_name}) updated report status to ${new_status}.`,
            timestamp: now
        });

        const nextNotifId = state.notifications.length > 0 ? Math.max(...state.notifications.map(n => n.id)) + 1 : 1;
        state.notifications.push({
            id: nextNotifId,
            user_id: r.resident_id,
            related_report_id: r.id,
            title: `Report ${new_status} (${r.tracking_code})`,
            notification_message: `Your reported bin at ${r.location_description} has been updated to ${new_status} by ${personnel.full_name}.`,
            is_read: false,
            created_timestamp: now
        });

        save(state);
        return enrichReport(r, state);
    }

    function getSchedules() {
        const state = load();
        return state.schedules || [];
    }

    function addSchedule({ area_name, waste_type, collection_day, collection_time, assigned_personnel, vehicle_unit }) {
        const state = load();
        const nextId = state.schedules.length > 0 ? Math.max(...state.schedules.map(s => s.id)) + 1 : 1;
        const item = {
            id: nextId,
            area_name,
            waste_type,
            collection_day,
            collection_time: collection_time || '06:00 AM - 09:00 AM',
            assigned_personnel: assigned_personnel || 'Danilo Santos',
            vehicle_unit: vehicle_unit || 'Truck MGL-01',
            status: 'On Schedule'
        };
        state.schedules.push(item);
        save(state);
        return item;
    }

    function updateScheduleStatus(id, newStatus) {
        const state = load();
        const s = state.schedules.find(item => item.id === Number(id));
        if (s) {
            s.status = newStatus;
            save(state);
        }
        return s;
    }

    function getAnnouncements() {
        const state = load();
        return state.announcements || [];
    }

    function addAnnouncement({ title, category, event_date, location, content }) {
        const state = load();
        const nextId = state.announcements.length > 0 ? Math.max(...state.announcements.map(a => a.id)) + 1 : 1;
        const item = {
            id: nextId,
            title,
            category: category || 'Community Advisory',
            event_date: event_date || 'Effective Immediately',
            location: location || 'Barangay Poblacion, Minglanilla',
            content
        };
        state.announcements.unshift(item);
        save(state);
        return item;
    }

    function getNotificationsForUser(userId) {
        const state = load();
        return state.notifications
            .filter(n => !userId || n.user_id === Number(userId))
            .sort((a, b) => new Date(b.created_timestamp) - new Date(a.created_timestamp));
    }

    function markNotificationsRead(userId) {
        const state = load();
        state.notifications.forEach(n => {
            if (!userId || n.user_id === Number(userId)) n.is_read = true;
        });
        save(state);
    }

    function getAllUsers() {
        const state = load();
        return state.users.slice();
    }

    function createUser({ full_name, email, username, phone_number, password, role }) {
        const state = load();
        const existsEmail = state.users.some(u => u.email.toLowerCase() === email.toLowerCase());
        if (existsEmail) return { error: 'Email address is already registered.' };
        const existsUser = state.users.some(u => u.username.toLowerCase() === username.toLowerCase());
        if (existsUser) return { error: 'Username is already taken.' };

        const nextId = state.users.length > 0 ? Math.max(...state.users.map(u => u.id)) + 1 : 1;
        const newUser = {
            id: nextId,
            full_name,
            email: email.toLowerCase(),
            username,
            password,
            role: role || 'resident',
            phone_number,
            account_status: 'active',
            created_at: new Date().toISOString()
        };
        state.users.push(newUser);
        save(state);
        return { user: newUser };
    }

    function toggleUserStatus(userId) {
        const state = load();
        const u = state.users.find(item => item.id === Number(userId));
        if (!u) return null;
        u.account_status = u.account_status === 'active' ? 'suspended' : 'active';
        save(state);
        return u;
    }

    function getAuditHistory() {
        const state = load();
        return state.history
            .slice()
            .sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp))
            .map(h => ({
                ...h,
                report: state.reports.find(r => r.id === h.report_id) || null,
                updated_by: state.users.find(u => u.id === h.updated_by_id) || { full_name: 'User', role: 'resident' }
            }));
    }

    return {
        load,
        save,
        resetAll,
        seedSampleReports,
        getCurrentUser,
        setCurrentUser,
        getUserById,
        getReports,
        getReportById,
        createReport,
        updateReportStatus,
        getSchedules,
        addSchedule,
        updateScheduleStatus,
        getAnnouncements,
        addAnnouncement,
        getNotificationsForUser,
        markNotificationsRead,
        getAllUsers,
        createUser,
        toggleUserStatus,
        getAuditHistory
    };
})();

/* ==========================================================================
   Leaflet GIS Mapping Engine (Client-Side)
   ========================================================================== */
const EcoGIS = (function () {
    const POBLACION_CENTER = [10.2450, 123.7960];
    const DEFAULT_START_POINT = [10.2458, 123.7968]; // Minglanilla Municipal Hall
    const DEFAULT_ZOOM = 16;

    const STATUS_COLORS = {
        'Pending': '#ef4444',      // Red Teardrop Pin
        'In Progress': '#f59e0b',  // Orange Teardrop Pin
        'Collected': '#16a34a',    // Green Teardrop Pin
        'Cleaned': '#16a34a',      // Green Teardrop Pin
        'Completed': '#16a34a'     // Green Teardrop Pin
    };

    const mapControllers = {};

    function haversineMeters(lat1, lng1, lat2, lng2) {
        const R = 6371000;
        const toRad = d => (d * Math.PI) / 180;
        const dLat = toRad(lat2 - lat1);
        const dLng = toRad(lng2 - lng1);
        const a =
            Math.sin(dLat / 2) * Math.sin(dLat / 2) +
            Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) *
            Math.sin(dLng / 2) * Math.sin(dLng / 2);
        return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    }

    function formatDistance(meters) {
        if (meters < 1000) return `${Math.round(meters)} m`;
        return `${(meters / 1000).toFixed(2)} km`;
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
            attribution: '&copy; OpenStreetMap contributors | LinisLink Minglanilla GIS'
        }).addTo(map);

        return map;
    }

    function addBoundaryLayer(map) {
        const geojson = getPoblacionGeoJSON();
        L.geoJSON(geojson, {
            style: {
                color: '#16a34a',
                weight: 2,
                dashArray: '6, 6',
                fillColor: '#22c55e',
                fillOpacity: 0.08
            },
            onEachFeature: function (feature, layer) {
                layer.bindTooltip(
                    '<strong>Minglanilla Poblacion Service Area</strong><br>Barangay Poblacion (Wards 1–4), Minglanilla, Cebu',
                    { sticky: true }
                );
            }
        }).addTo(map);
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

            const valid = isPointInPoblacion(lat, lng);
            if (previewEl) {
                if (valid) {
                    const locLabel = getNearestLandmarkLabel(lat, lng);
                    const locInput = document.getElementById('location_description');
                    if (locInput) locInput.value = locLabel;

                    previewEl.className = 'coordinate-preview-box valid mt-3 text-center';
                    previewEl.innerHTML = `
                        <div class="text-success fw-semibold small mb-1 d-flex align-items-center justify-content-center gap-1">
                            <i class="bi bi-check-circle-fill"></i> <span>Pinpointed: ${escapeHtml(locLabel)}</span>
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
                        <div class="small text-danger">Please click inside the green dashed boundary on the map.</div>
                    `;
                    if (submitBtn) {
                        submitBtn.disabled = true;
                        submitBtn.classList.remove('btn-brand');
                        submitBtn.classList.add('btn-secondary');
                    }
                }
            }
        }

        function setMarker(lat, lng) {
            if (!marker) {
                const pickerIcon = L.divIcon({
                    className: 'custom-picker-pin',
                    html: `
                        <div style="
                            background-color: #16a34a;
                            width: 32px;
                            height: 32px;
                            border-radius: 50% 50% 50% 0;
                            transform: rotate(-45deg);
                            border: 2.5px solid #ffffff;
                            box-shadow: 0 3px 8px rgba(15, 23, 42, 0.35);
                            display: flex;
                            align-items: center;
                            justify-content: center;
                            cursor: grab;
                        ">
                            <span style="transform: rotate(45deg); width: 9px; height: 9px; background: white; border-radius: 50%;"></span>
                        </div>
                    `,
                    iconSize: [32, 32],
                    iconAnchor: [16, 32],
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

        return { map, setMarker };
    }

    function initReportsMap(containerId, options = {}) {
        const map = createBaseMap(containerId, options);
        addBoundaryLayer(map);
        addLegendControl(map);

        const markersLayer = L.layerGroup().addTo(map);
        const routeLayer = L.layerGroup().addTo(map);
        let allReportsCache = [];
        let activeHudEl = null;

        function clearNavigationHud() {
            routeLayer.clearLayers();
            if (activeHudEl && activeHudEl.parentNode) {
                activeHudEl.parentNode.removeChild(activeHudEl);
                activeHudEl = null;
            }
            if (!map.hasLayer(markersLayer)) {
                markersLayer.addTo(map);
            }
        }

        function startRouteToBin(reportId) {
            const target = allReportsCache.find(item => String(item.id) === String(reportId)) || EcoStore.getReportById(reportId);
            if (!target) return;

            if (map.hasLayer(markersLayer)) {
                map.removeLayer(markersLayer);
            }
            routeLayer.clearLayers();

            const destLat = parseFloat(target.latitude);
            const destLng = parseFloat(target.longitude);
            let startLat = DEFAULT_START_POINT[0];
            let startLng = DEFAULT_START_POINT[1];

            const startIcon = L.divIcon({
                className: 'custom-start-marker',
                html: `<div style="
                    background-color: #2563eb;
                    color: #ffffff;
                    padding: 4px 10px;
                    border-radius: 999px;
                    border: 2.5px solid #ffffff;
                    box-shadow: 0 3px 8px rgba(15, 23, 42, 0.35);
                    font-size: 11px;
                    font-weight: 700;
                    white-space: nowrap;
                    display: inline-flex;
                    align-items: center;
                    gap: 4px;
                "><i class="bi bi-truck"></i> START</div>`,
                iconSize: [74, 28],
                iconAnchor: [37, 14],
                popupAnchor: [0, -14]
            });

            const destIcon = L.divIcon({
                className: 'custom-dest-marker',
                html: `<div style="
                    background-color: #16a34a;
                    color: #ffffff;
                    padding: 4px 10px;
                    border-radius: 999px;
                    border: 2.5px solid #ffffff;
                    box-shadow: 0 3px 8px rgba(15, 23, 42, 0.35);
                    font-size: 11px;
                    font-weight: 700;
                    white-space: nowrap;
                    display: inline-flex;
                    align-items: center;
                    gap: 4px;
                "><i class="bi bi-geo-alt-fill"></i> BIN</div>`,
                iconSize: [64, 28],
                iconAnchor: [32, 14],
                popupAnchor: [0, -14]
            });

            const startMarker = L.marker([startLat, startLng], {
                draggable: true,
                icon: startIcon
            }).addTo(routeLayer);

            const destMarker = L.marker([destLat, destLng], {
                icon: destIcon
            }).addTo(routeLayer);

            destMarker.bindPopup(`
                <div style="font-family: 'Inter', sans-serif; min-width: 220px;">
                    <div class="d-flex justify-content-between align-items-center mb-1">
                        <span class="badge ${statusBadgeClass(target.current_status)}">${escapeHtml(target.ui_status_label)}</span>
                        <small class="font-monospace text-secondary">${escapeHtml(target.tracking_code)}</small>
                    </div>
                    <div class="fw-bold text-dark small mb-1">${escapeHtml(target.title)}</div>
                    <div class="small text-secondary mb-2"><i class="bi bi-geo-alt text-danger me-1"></i>${escapeHtml(target.location_description)}</div>
                    <a href="#/personnel/report/${target.id}" class="btn btn-xs btn-brand w-100">Update Bin Status</a>
                </div>
            `).openPopup();

            let routePolyline = null;

            function renderHud(distanceText, durationText, startLabel) {
                const container = document.getElementById(containerId);
                if (!container) return;
                container.style.position = 'relative';

                if (!activeHudEl) {
                    activeHudEl = document.createElement('div');
                    activeHudEl.className = 'gis-nav-hud';
                    L.DomEvent.disableClickPropagation(activeHudEl);
                    container.appendChild(activeHudEl);
                }

                const gmapsUrl = `https://www.google.com/maps/dir/?api=1&origin=${startLat},${startLng}&destination=${destLat},${destLng}&travelmode=driving`;

                activeHudEl.innerHTML = `
                    <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
                        <div class="d-flex align-items-center gap-2">
                            <span class="gis-nav-route-badge">
                                <i class="bi bi-sign-turn-right-fill"></i>
                                <span>${distanceText} &bull; ${durationText}</span>
                            </span>
                            <div>
                                <div class="fw-bold text-dark small">${escapeHtml(target.tracking_code)} — ${escapeHtml(target.location_description)}</div>
                                <div class="text-secondary" style="font-size: 0.74rem;">
                                    <strong>Start:</strong> ${escapeHtml(startLabel)} &rarr; <strong>Destination:</strong> Pinpointed Bin (${destLat.toFixed(5)}, ${destLng.toFixed(5)})
                                </div>
                            </div>
                        </div>
                        <div class="d-flex flex-wrap align-items-center gap-1">
                            <button type="button" class="btn btn-xs btn-outline-secondary" onclick="EcoGIS.useMyGpsForRoute('${containerId}')">
                                <i class="bi bi-crosshair me-1"></i>My GPS Start
                            </button>
                            <a href="${gmapsUrl}" target="_blank" rel="noopener" class="btn btn-xs btn-outline-secondary">
                                <i class="bi bi-box-arrow-up-right me-1"></i>Google Maps
                            </a>
                            <a href="#/personnel/report/${target.id}" class="btn btn-xs btn-brand">
                                <i class="bi bi-check2-circle me-1"></i>Mark Cleaned / Collected
                            </a>
                            <button type="button" class="btn btn-xs btn-danger" onclick="EcoGIS.exitBinRoute('${containerId}')">
                                <i class="bi bi-x-lg me-1"></i>Exit Focus
                            </button>
                        </div>
                    </div>
                `;
            }

            function drawRoute(sLat, sLng, label) {
                startLat = sLat;
                startLng = sLng;
                startMarker.setLatLng([startLat, startLng]);

                if (routePolyline) routeLayer.removeLayer(routePolyline);

                const straightDist = haversineMeters(startLat, startLng, destLat, destLng);
                const fallbackDuration = `${Math.max(1, Math.round(straightDist / 250))} min drive`;

                const osrmUrl = `https://router.project-osrm.org/route/v1/driving/${startLng},${startLat};${destLng},${destLat}?overview=full&geometries=geojson`;
                fetch(osrmUrl)
                    .then(res => res.json())
                    .then(data => {
                        if (data && data.routes && data.routes.length > 0) {
                            const route = data.routes[0];
                            const coords = route.geometry.coordinates.map(c => [c[1], c[0]]);
                            routePolyline = L.polyline(coords, {
                                color: '#2563eb',
                                weight: 5,
                                opacity: 0.9
                            }).addTo(routeLayer);
                            const distTxt = formatDistance(route.distance);
                            const durMin = Math.max(1, Math.round(route.duration / 60));
                            renderHud(distTxt, `${durMin} min`, label);
                            map.fitBounds(routePolyline.getBounds(), { padding: [70, 70], maxZoom: 18 });
                        } else {
                            throw new Error('Fallback line');
                        }
                    })
                    .catch(() => {
                        routePolyline = L.polyline([[startLat, startLng], [destLat, destLng]], {
                            color: '#2563eb',
                            weight: 4,
                            dashArray: '8, 8',
                            opacity: 0.85
                        }).addTo(routeLayer);
                        renderHud(formatDistance(straightDist), fallbackDuration, label);
                        map.fitBounds(routePolyline.getBounds(), { padding: [70, 70], maxZoom: 18 });
                    });
            }

            startMarker.on('dragend', function (e) {
                const pos = e.target.getLatLng();
                drawRoute(pos.lat, pos.lng, `Custom Start (${pos.lat.toFixed(4)}, ${pos.lng.toFixed(4)})`);
            });

            drawRoute(startLat, startLng, 'Minglanilla Municipal Hall (Dispatch Start)');

            mapControllers[containerId].setGpsStart = function () {
                if (!navigator.geolocation) {
                    alert('Geolocation is not supported by your browser.');
                    return;
                }
                navigator.geolocation.getCurrentPosition(
                    function (pos) {
                        drawRoute(pos.coords.latitude, pos.coords.longitude, 'My Live GPS Location');
                    },
                    function () {
                        alert('Unable to retrieve GPS location. You can drag the blue START marker anywhere on the map.');
                    },
                    { enableHighAccuracy: true, timeout: 6000 }
                );
            };
        }

        function exitRouteFocus() {
            clearNavigationHud();
            map.setView(POBLACION_CENTER, DEFAULT_ZOOM);
        }

        function loadReports(filterStatus = 'all', filterCategory = 'all') {
            clearNavigationHud();
            markersLayer.clearLayers();
            let reports = EcoStore.getReports();
            allReportsCache = reports.slice();

            if (filterStatus && filterStatus !== 'all') {
                if (filterStatus === 'Outstanding') {
                    reports = reports.filter(r => r.is_outstanding);
                } else if (filterStatus === 'Addressed' || filterStatus === 'Completed') {
                    reports = reports.filter(r => r.is_addressed);
                } else {
                    reports = reports.filter(r => r.current_status === filterStatus);
                }
            }

            if (filterCategory && filterCategory !== 'all') {
                reports = reports.filter(r => r.waste_category === filterCategory);
            }

            reports.forEach(r => {
                const icon = createStatusIcon(r.current_status);
                const marker = L.marker([r.latitude, r.longitude], { icon });

                const startBtn = `
                    <button type="button" class="btn btn-sm btn-primary w-100 mt-2 d-flex align-items-center justify-content-center gap-1" onclick="EcoGIS.startBinRoute('${containerId}', ${r.id})">
                        <i class="bi bi-cursor-fill"></i> <span>Start Route to Bin</span>
                    </button>
                `;

                let actionBtn = '';
                if (options.role === 'personnel') {
                    actionBtn = `
                        ${startBtn}
                        <a href="#/personnel/report/${r.id}" class="btn btn-sm btn-brand w-100 mt-1">Mark Cleaned / Collected</a>
                    `;
                } else if (options.role === 'admin') {
                    actionBtn = `
                        ${startBtn}
                        <a href="#/admin/report/${r.id}" class="btn btn-sm btn-outline-secondary w-100 mt-1">View Monitoring Details</a>
                    `;
                } else {
                    actionBtn = `
                        ${startBtn}
                        <a href="#/resident/report/${r.id}" class="btn btn-sm btn-outline-secondary w-100 mt-1">View Report Status</a>
                    `;
                }

                const popupContent = `
                    <div style="min-width: 230px; font-family: 'Inter', system-ui, sans-serif;">
                        <div class="d-flex justify-content-between align-items-center mb-2 gap-2">
                            <span class="badge ${statusBadgeClass(r.current_status)}">${escapeHtml(r.ui_status_label)}</span>
                            <small class="text-secondary font-monospace">${escapeHtml(r.tracking_code)}</small>
                        </div>
                        <div class="mb-1 text-dark fw-bold" style="font-size: 0.92rem;">${escapeHtml(r.title)}</div>
                        <div class="small text-dark mb-1"><i class="bi bi-geo-alt text-danger me-1"></i>${escapeHtml(r.location_description)}</div>
                        <div class="small text-secondary mb-1">Submitted: ${formatDateTime(r.submission_timestamp)}</div>
                        ${actionBtn}
                    </div>
                `;

                marker.bindPopup(popupContent);
                markersLayer.addLayer(marker);
            });
        }

        const controller = {
            map,
            loadReports,
            startRouteToBin,
            exitRouteFocus,
            setGpsStart: function () {}
        };
        mapControllers[containerId] = controller;

        loadReports(options.initialStatus || 'all', options.initialCategory || 'all');
        return controller;
    }

    function startBinRoute(containerId, reportId) {
        const ctrl = mapControllers[containerId];
        if (!ctrl) return;
        ctrl.startRouteToBin(reportId);
    }

    function useMyGpsForRoute(containerId) {
        const ctrl = mapControllers[containerId];
        if (!ctrl || !ctrl.setGpsStart) return;
        ctrl.setGpsStart();
    }

    function exitBinRoute(containerId) {
        const ctrl = mapControllers[containerId];
        if (!ctrl) return;
        ctrl.exitRouteFocus();
    }

    function initDetailMap(containerId, lat, lng, trackingCode, status) {
        const map = createBaseMap(containerId, { center: [lat, lng], zoom: 17 });
        addBoundaryLayer(map);

        const icon = createStatusIcon(status);
        const marker = L.marker([lat, lng], { icon }).addTo(map);
        marker.bindPopup(`<strong>${escapeHtml(trackingCode)}</strong><br>Status: <em>${escapeHtml(status)}</em><br>Lat: ${lat}<br>Lng: ${lng}`).openPopup();

        L.circle([lat, lng], {
            color: STATUS_COLORS[status] || '#16a34a',
            fillColor: STATUS_COLORS[status] || '#16a34a',
            fillOpacity: 0.14,
            radius: 35
        }).addTo(map);

        return map;
    }

    return {
        initReportPickerMap,
        initReportsMap,
        initDetailMap,
        startBinRoute,
        useMyGpsForRoute,
        exitBinRoute
    };
})();

/* ==========================================================================
   SPA View Router & LinisLink Sidebar UI Controller (EcoApp)
   ========================================================================== */
const EcoApp = (function () {
    let flashMessages = [];

    function flash(message, category = 'success') {
        flashMessages.push({ message, category });
    }

    function navigate(hashPath) {
        if (window.location.hash === hashPath) {
            renderCurrentRoute();
        } else {
            window.location.hash = hashPath;
        }
    }

    function demoLogin(role) {
        const users = EcoStore.getAllUsers();
        const target = users.find(u => u.role === role && u.account_status === 'active');
        if (!target) {
            flash(`No active ${role} account found.`, 'danger');
            navigate('#/login');
            return;
        }
        EcoStore.setCurrentUser(target.id);
        const roleLabels = {
            resident: 'Resident / Household',
            personnel: 'Collection Personnel',
            admin: 'Barangay Admin / Waste Officer'
        };
        flash(`Switched to ${roleLabels[role] || role} view (${target.full_name}).`, 'info');
        if (role === 'admin') navigate('#/admin/dashboard');
        else if (role === 'personnel') navigate('#/personnel/dashboard');
        else navigate('#/resident/dashboard');
    }

    function logout() {
        EcoStore.setCurrentUser(null);
        flash('You have been signed out.', 'info');
        navigate('#/login');
    }

    function loadSampleData() {
        EcoStore.seedSampleReports();
        flash('Sample Minglanilla reports, schedules, and announcements restored!', 'success');
        renderCurrentRoute();
    }

    function clearAllReports() {
        const currentUser = EcoStore.getCurrentUser();
        EcoStore.resetAll();
        if (currentUser) EcoStore.setCurrentUser(currentUser.id);
        flash('All waste reports cleared.', 'info');
        renderCurrentRoute();
    }

    function renderShell(routePath) {
        const user = EcoStore.getCurrentUser();
        const sidebarEl = document.getElementById('appSidebar');
        const topbarEl = document.getElementById('appTopbar');

        const isDash = ['/', '/admin/dashboard', '/personnel/dashboard', '/resident/dashboard'].includes(routePath);
        const isMap = ['/admin/map', '/personnel/map', '/map'].includes(routePath);
        const isReports = routePath.startsWith('/admin/report') || routePath.startsWith('/personnel/task') || routePath.startsWith('/personnel/report') || routePath.startsWith('/resident/report');
        const isSchedule = routePath === '/schedules';
        const isPersonnel = routePath === '/admin/users' || routePath === '/personnel';
        const isAnalytics = routePath === '/analytics' || routePath === '/admin/audit-log';
        const isAnnouncements = routePath === '/announcements' || routePath === '/about' || routePath === '/resident/notifications';
        const isSettings = routePath === '/settings' || routePath === '/login' || routePath === '/register';

        const dashHref = !user ? '#/' : (user.role === 'admin' ? '#/admin/dashboard' : (user.role === 'personnel' ? '#/personnel/dashboard' : '#/resident/dashboard'));
        const mapHref = !user ? '#/admin/map' : (user.role === 'personnel' ? '#/personnel/map' : '#/admin/map');
        const reportsHref = !user ? '#/admin/reports' : (user.role === 'admin' ? '#/admin/reports' : (user.role === 'personnel' ? '#/personnel/tasks' : '#/resident/reports'));

        if (sidebarEl) {
            sidebarEl.innerHTML = `
                <div>
                    <div class="linis-brand-box">
                        <a href="#/" class="linis-brand-link">
                            <div class="linis-logo-emblem">
                                <svg width="64" height="64" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
                                    <path d="M12 16C12 16 26 8 36 22C42 30 34 44 22 40C10 36 12 16 12 16Z" fill="url(#leafGradN)" stroke="#bbf7d0" stroke-width="1.5"/>
                                    <path d="M14 18C22 24 28 30 33 39" stroke="#0b351c" stroke-width="2" stroke-linecap="round"/>
                                    <circle cx="38" cy="36" r="18" fill="#14532d" stroke="#4ade80" stroke-width="2"/>
                                    <path d="M38 25L43 31H39.5V36H36.5V31H33L38 25Z" fill="#f0fdf4"/>
                                    <path d="M47 41L41 46V42.5H36V39.5H41V36L47 41Z" fill="#86efac"/>
                                    <path d="M29 41L35 36V39.5H40V42.5H35V46L29 41Z" fill="#4ade80"/>
                                    <defs>
                                        <linearGradient id="leafGradN" x1="12" y1="12" x2="38" y2="42" gradientUnits="userSpaceOnUse">
                                            <stop stop-color="#86efac"/>
                                            <stop offset="1" stop-color="#22c55e"/>
                                        </linearGradient>
                                    </defs>
                                </svg>
                            </div>
                            <div class="linis-brand-title">LinisLink</div>
                            <div class="linis-brand-tagline">Cleaner Minglanilla,<br>Greener Tomorrow</div>
                        </a>
                    </div>

                    <nav class="linis-nav">
                        <a href="${dashHref}" class="linis-nav-link ${isDash ? 'active' : ''}">
                            <i class="bi bi-house-door-fill"></i>
                            <span>Dashboard</span>
                        </a>
                        <a href="${mapHref}" class="linis-nav-link ${isMap ? 'active' : ''}">
                            <i class="bi bi-geo-alt-fill"></i>
                            <span>GIS Map</span>
                        </a>
                        <a href="${reportsHref}" class="linis-nav-link ${isReports ? 'active' : ''}">
                            <i class="bi bi-file-earmark-text-fill"></i>
                            <span>Waste Reports</span>
                        </a>
                        <a href="#/schedules" class="linis-nav-link ${isSchedule ? 'active' : ''}">
                            <i class="bi bi-calendar-event-fill"></i>
                            <span>Collection Schedule</span>
                        </a>
                        <a href="#/admin/users" class="linis-nav-link ${isPersonnel ? 'active' : ''}">
                            <i class="bi bi-people-fill"></i>
                            <span>Personnel</span>
                        </a>
                        <a href="#/analytics" class="linis-nav-link ${isAnalytics ? 'active' : ''}">
                            <i class="bi bi-bar-chart-fill"></i>
                            <span>Reports &amp; Analytics</span>
                        </a>
                        <a href="#/announcements" class="linis-nav-link ${isAnnouncements ? 'active' : ''}">
                            <i class="bi bi-megaphone-fill"></i>
                            <span>Announcements</span>
                        </a>
                        <a href="#/settings" class="linis-nav-link ${isSettings ? 'active' : ''}">
                            <i class="bi bi-gear-fill"></i>
                            <span>Settings</span>
                        </a>
                    </nav>
                </div>

                <div class="linis-sidebar-art">
                    <svg viewBox="0 0 260 155" fill="none" xmlns="http://www.w3.org/2000/svg">
                        <circle cx="130" cy="70" r="55" fill="#22c55e" fill-opacity="0.12"/>
                        <path d="M98 48L105 32L112 48V85H98V48Z" fill="#d1fae5" fill-opacity="0.88"/>
                        <path d="M105 23V32" stroke="#d1fae5" stroke-width="2" stroke-linecap="round"/>
                        <path d="M102 27H108" stroke="#d1fae5" stroke-width="1.8" stroke-linecap="round"/>
                        <path d="M112 52L134 38L156 52V85H112V52Z" fill="#ecfdf5" fill-opacity="0.92"/>
                        <path d="M134 30V38" stroke="#ecfdf5" stroke-width="2" stroke-linecap="round"/>
                        <path d="M131 33H137" stroke="#ecfdf5" stroke-width="1.8" stroke-linecap="round"/>
                        <rect x="129" y="66" width="10" height="19" rx="5" fill="#0d3d1f"/>
                        <circle cx="134" cy="54" r="4.5" fill="#0d3d1f"/>
                        <path d="M156 50L162 36L168 50V85H156V50Z" fill="#d1fae5" fill-opacity="0.85"/>
                        <circle cx="66" cy="72" r="14" fill="#22c55e" fill-opacity="0.55"/>
                        <circle cx="82" cy="75" r="11" fill="#16a34a" fill-opacity="0.65"/>
                        <circle cx="184" cy="74" r="13" fill="#22c55e" fill-opacity="0.55"/>
                        <circle cx="200" cy="70" r="15" fill="#16a34a" fill-opacity="0.65"/>
                        <path d="M0 92C55 72 115 76 175 88C210 95 238 90 260 83V155H0V92Z" fill="#15803d" fill-opacity="0.65"/>
                        <path d="M0 104C65 92 140 80 260 98V155H0V104Z" fill="#072312" fill-opacity="0.78"/>
                        <text x="130" y="124" text-anchor="middle" fill="#ffffff" font-family="'Caveat', cursive" font-size="22" font-weight="700">Together for a</text>
                        <text x="130" y="144" text-anchor="middle" fill="#bbf7d0" font-family="'Caveat', cursive" font-size="21" font-weight="700">Cleaner Community</text>
                    </svg>
                </div>
            `;
        }

        if (topbarEl) {
            const greetingName = user ? (user.role === 'admin' ? 'Admin' : user.full_name.split(' ')[0]) : 'Admin';
            const unreadCount = EcoStore.getNotificationsForUser(user ? user.id : null).filter(n => !n.is_read).length || 3;

            topbarEl.innerHTML = `
                <div>
                    <h1 class="linis-greeting-title">Good morning, ${escapeHtml(greetingName)} 👋</h1>
                    <p class="linis-greeting-sub">Here's what's happening in Minglanilla today.</p>
                </div>

                <div class="linis-topbar-actions">
                    <form id="topbarSearchForm" class="linis-search-pill">
                        <i class="bi bi-search text-secondary"></i>
                        <input type="text" id="topbarSearchInput" placeholder="Search reports, locations...">
                    </form>

                    <a href="#/resident/report/new" class="btn btn-brand btn-sm rounded-pill px-3 py-2 d-inline-flex align-items-center gap-1 shadow-xs">
                        <i class="bi bi-geo-alt-fill"></i>
                        <span>Pinpoint Bin</span>
                    </a>

                    <div class="dropdown">
                        <button class="btn btn-sm btn-light border rounded-pill px-3 py-2 dropdown-toggle fw-semibold" type="button" data-bs-toggle="dropdown" aria-expanded="false">
                            <i class="bi bi-sliders2 me-1 text-success"></i>Switch Role
                        </button>
                        <ul class="dropdown-menu dropdown-menu-end shadow-sm border">
                            <li><h6 class="dropdown-header text-uppercase" style="font-size: 0.68rem;">Quick Role Preview</h6></li>
                            <li><a class="dropdown-item small py-2" href="#" onclick="EcoApp.demoLogin('admin'); return false;"><i class="bi bi-shield-check text-primary me-2"></i>Admin / Officer View</a></li>
                            <li><a class="dropdown-item small py-2" href="#" onclick="EcoApp.demoLogin('personnel'); return false;"><i class="bi bi-truck text-warning me-2"></i>Collection Personnel (Route Start)</a></li>
                            <li><a class="dropdown-item small py-2" href="#" onclick="EcoApp.demoLogin('resident'); return false;"><i class="bi bi-person text-success me-2"></i>Resident (1-Click Pinpoint Bin)</a></li>
                            <li><hr class="dropdown-divider"></li>
                            <li><a class="dropdown-item small py-1 text-secondary" href="#" onclick="EcoApp.loadSampleData(); return false;"><i class="bi bi-database-add me-2"></i>Restore Sample Minglanilla Data</a></li>
                            <li><a class="dropdown-item small py-1 text-danger" href="#" onclick="EcoApp.clearAllReports(); return false;"><i class="bi bi-arrow-counterclockwise me-2"></i>Clear All Reports</a></li>
                        </ul>
                    </div>

                    <a href="#/resident/notifications" class="linis-notif-btn" title="Notifications">
                        <i class="bi bi-bell-fill"></i>
                        <span class="linis-notif-badge">${unreadCount}</span>
                    </a>

                    <div class="dropdown">
                        <a href="#" class="linis-avatar-btn dropdown-toggle" data-bs-toggle="dropdown" aria-expanded="false">
                            <span class="linis-avatar-circle">${escapeHtml(user ? user.full_name[0] : 'A')}</span>
                            <span class="d-none d-sm-inline">${escapeHtml(user ? user.full_name.split(' ')[0] : 'Admin')}</span>
                        </a>
                        <ul class="dropdown-menu dropdown-menu-end shadow-sm border">
                            <li><span class="dropdown-item-text small fw-bold text-dark">${escapeHtml(user ? user.full_name : 'Engr. Roberto Alcantara')}</span></li>
                            <li><span class="dropdown-item-text text-muted small">${escapeHtml(user ? user.role.toUpperCase() : 'ADMIN')}</span></li>
                            <li><hr class="dropdown-divider"></li>
                            <li><a class="dropdown-item small" href="#/settings"><i class="bi bi-gear me-2"></i>Settings</a></li>
                            <li><a class="dropdown-item small" href="#/about"><i class="bi bi-journal-text me-2"></i>Project Guide &amp; Scope</a></li>
                            <li><a class="dropdown-item small text-danger" href="#" onclick="EcoApp.logout(); return false;"><i class="bi bi-box-arrow-right me-2"></i>Sign Out</a></li>
                        </ul>
                    </div>
                </div>
            `;

            const searchForm = document.getElementById('topbarSearchForm');
            if (searchForm) {
                searchForm.addEventListener('submit', function (e) {
                    e.preventDefault();
                    const q = document.getElementById('topbarSearchInput').value.trim();
                    navigate(`#/admin/reports?search=${encodeURIComponent(q)}`);
                });
            }
        }
    }

    function renderFlashMessages() {
        const container = document.getElementById('appFlashContainer');
        if (!container) return;
        if (flashMessages.length === 0) {
            container.innerHTML = '';
            return;
        }
        container.innerHTML = flashMessages.map(f => {
            let icon = '<i class="bi bi-info-circle-fill text-primary"></i>';
            if (f.category === 'success') icon = '<i class="bi bi-check-circle-fill text-success"></i>';
            else if (f.category === 'danger') icon = '<i class="bi bi-exclamation-triangle-fill text-danger"></i>';
            else if (f.category === 'warning') icon = '<i class="bi bi-exclamation-circle-fill text-warning"></i>';

            return `
                <div class="alert alert-${f.category} alert-dismissible fade show border shadow-xs d-flex align-items-center gap-2 py-2 px-3 rounded-3" role="alert">
                    ${icon}
                    <div class="flex-grow-1 small fw-medium">${escapeHtml(f.message)}</div>
                    <button type="button" class="btn-close btn-sm" data-bs-dismiss="alert" aria-label="Close"></button>
                </div>
            `;
        }).join('');
        flashMessages = [];
    }

    /* ----------------------------------------------------------------------
       Main LinisLink Mockup Dashboard (Shared by #/, #/admin/dashboard)
       ---------------------------------------------------------------------- */
    function viewMainDashboard(mainEl) {
        const user = EcoStore.getCurrentUser();
        const reports = EcoStore.getReports();
        const schedules = EcoStore.getSchedules();

        const total_reports = reports.length;
        const pending_count = reports.filter(r => r.current_status === 'Pending').length;
        const in_progress_count = reports.filter(r => r.current_status === 'In Progress').length;
        const completed_count = reports.filter(r => r.is_addressed).length;

        const fullMapHref = (user && user.role === 'personnel') ? '#/personnel/map' : '#/admin/map';
        const allReportsHref = (user && user.role === 'personnel') ? '#/personnel/tasks' : '#/admin/reports';

        mainEl.innerHTML = `
            <!-- 4 Top KPI Cards (Exact Match to LinisLink Mockup) -->
            <div class="row g-3 mb-3">
                <div class="col-xl-3 col-sm-6">
                    <div class="linis-kpi-card">
                        <div class="linis-kpi-circle green">
                            <i class="bi bi-file-earmark-text-fill"></i>
                        </div>
                        <div class="linis-kpi-body">
                            <div class="linis-kpi-title">Total Reports</div>
                            <div class="linis-kpi-row">
                                <div class="linis-kpi-num">${total_reports}</div>
                                <span class="linis-kpi-trend up-green"><i class="bi bi-arrow-up-short"></i>12%</span>
                            </div>
                        </div>
                    </div>
                </div>

                <div class="col-xl-3 col-sm-6">
                    <div class="linis-kpi-card">
                        <div class="linis-kpi-circle orange">
                            <i class="bi bi-clock-fill"></i>
                        </div>
                        <div class="linis-kpi-body">
                            <div class="linis-kpi-title">Pending</div>
                            <div class="linis-kpi-row">
                                <div class="linis-kpi-num">${pending_count}</div>
                                <span class="linis-kpi-trend up-orange"><i class="bi bi-arrow-up-short"></i>5%</span>
                            </div>
                        </div>
                    </div>
                </div>

                <div class="col-xl-3 col-sm-6">
                    <div class="linis-kpi-card">
                        <div class="linis-kpi-circle blue">
                            <i class="bi bi-truck"></i>
                        </div>
                        <div class="linis-kpi-body">
                            <div class="linis-kpi-title">In Progress</div>
                            <div class="linis-kpi-row">
                                <div class="linis-kpi-num">${in_progress_count}</div>
                                <span class="linis-kpi-trend up-blue"><i class="bi bi-arrow-up-short"></i>2%</span>
                            </div>
                        </div>
                    </div>
                </div>

                <div class="col-xl-3 col-sm-6">
                    <div class="linis-kpi-card">
                        <div class="linis-kpi-circle green">
                            <i class="bi bi-check-lg"></i>
                        </div>
                        <div class="linis-kpi-body">
                            <div class="linis-kpi-title">Completed</div>
                            <div class="linis-kpi-row">
                                <div class="linis-kpi-num">${completed_count}</div>
                                <span class="linis-kpi-trend up-green"><i class="bi bi-arrow-up-short"></i>8%</span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Middle Row: Waste Reports Map + Recent Reports -->
            <div class="row g-3 mb-3" id="poblacionMapSection">
                <div class="col-lg-8">
                    <div class="linis-card h-100 d-flex flex-column">
                        <div class="linis-card-header">
                            <h2 class="linis-card-title">
                                <i class="bi bi-geo-alt-fill"></i>
                                <span>Waste Reports Map</span>
                            </h2>
                            <a href="${fullMapHref}" class="btn-view-pill">
                                <span>View Full Map</span> <i class="bi bi-arrow-right"></i>
                            </a>
                        </div>
                        <div class="px-3 pb-3 flex-grow-1">
                            <div id="landingPublicMap" class="eco-map-container h-100" style="min-height: 360px;"></div>
                        </div>
                    </div>
                </div>

                <div class="col-lg-4">
                    <div class="linis-card h-100">
                        <div class="linis-card-header">
                            <h2 class="linis-card-title">
                                <i class="bi bi-file-earmark-text-fill"></i>
                                <span>Recent Reports</span>
                            </h2>
                            <a href="${allReportsHref}" class="link-view-all">
                                <span>View All</span> <i class="bi bi-arrow-right"></i>
                            </a>
                        </div>

                        <div class="linis-recent-list">
                            ${reports.slice(0, 4).map(r => {
                                const detailHref = (user && user.role === 'personnel')
                                    ? `#/personnel/report/${r.id}`
                                    : ((user && user.role === 'resident') ? `#/resident/report/${r.id}` : `#/admin/report/${r.id}`);
                                return `
                                    <a href="${detailHref}" class="linis-recent-item">
                                        <img src="${getReportThumb(r)}" alt="${escapeHtml(r.title)}" class="linis-recent-thumb">
                                        <div class="linis-recent-info">
                                            <div class="linis-recent-top">
                                                <div class="linis-recent-title">${escapeHtml(r.title)}</div>
                                                <span class="badge ${statusBadgeClass(r.current_status)}">${escapeHtml(r.ui_status_label)}</span>
                                            </div>
                                            <div class="linis-recent-meta">
                                                <i class="bi bi-geo-alt-fill text-success"></i>
                                                <span>${escapeHtml(r.location_description)}</span>
                                            </div>
                                            <div class="linis-recent-meta">
                                                <i class="bi bi-clock"></i>
                                                <span>${formatRelativeAgo(r.submission_timestamp)}</span>
                                            </div>
                                        </div>
                                    </a>
                                `;
                            }).join('')}
                        </div>
                    </div>
                </div>
            </div>

            <!-- Bottom Row: Upcoming Collection Schedule -->
            <div class="row g-3">
                <div class="col-12">
                    <div class="linis-card">
                        <div class="linis-card-header">
                            <h2 class="linis-card-title">
                                <i class="bi bi-calendar-check-fill"></i>
                                <span>Upcoming Collection Schedule</span>
                            </h2>
                            <a href="#/schedules" class="link-view-all">
                                <span>View Schedule</span> <i class="bi bi-arrow-right"></i>
                            </a>
                        </div>
                        <div class="px-3 pb-3">
                            <div class="table-responsive">
                                <table class="linis-schedule-table">
                                    <thead>
                                        <tr>
                                            <th>Area</th>
                                            <th>Waste Type</th>
                                            <th>Collection Day</th>
                                            <th>Status</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        ${schedules.slice(0, 5).map(s => `
                                            <tr>
                                                <td class="fw-bold text-dark">${escapeHtml(s.area_name)}</td>
                                                <td>${escapeHtml(s.waste_type)}</td>
                                                <td>${escapeHtml(s.collection_day)}</td>
                                                <td><span class="badge-on-schedule">${escapeHtml(s.status)}</span></td>
                                            </tr>
                                        `).join('')}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;

        EcoGIS.initReportsMap('landingPublicMap', {
            initialStatus: 'all',
            role: user ? user.role : 'admin'
        });
    }

    /* ----------------------------------------------------------------------
       Collection Schedule Management View (#/schedules)
       ---------------------------------------------------------------------- */
    function viewSchedules(mainEl) {
        const schedules = EcoStore.getSchedules();

        mainEl.innerHTML = `
            <div class="row g-4">
                <div class="col-lg-8">
                    <div class="linis-card p-4">
                        <div class="d-flex flex-wrap justify-content-between align-items-center mb-3 pb-2 border-bottom gap-2">
                            <div>
                                <div class="eyebrow-badge mb-1">
                                    <i class="bi bi-calendar-check-fill"></i>
                                    <span>Regular Scheduled Collection &bull; Minglanilla</span>
                                </div>
                                <h2 class="h4 fw-bold mb-1">Waste Collection Schedule Management</h2>
                                <p class="text-secondary small mb-0">
                                    Predetermined barangay collection schedules classified by area and waste type (RA 9003).
                                </p>
                            </div>
                            <span class="badge-on-schedule">${schedules.length} Active Schedules</span>
                        </div>

                        <div class="table-responsive">
                            <table class="linis-schedule-table">
                                <thead>
                                    <tr>
                                        <th>Area / Barangay Zone</th>
                                        <th>Waste Type</th>
                                        <th>Collection Day &amp; Time</th>
                                        <th>Assigned Crew</th>
                                        <th>Status</th>
                                        <th class="text-end">Update</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    ${schedules.map(s => `
                                        <tr>
                                            <td class="fw-bold text-dark"><i class="bi bi-geo-alt-fill text-success me-1"></i>${escapeHtml(s.area_name)}</td>
                                            <td><span class="badge bg-light text-dark border">${escapeHtml(s.waste_type)}</span></td>
                                            <td>
                                                <div class="fw-semibold">${escapeHtml(s.collection_day)}</div>
                                                <div class="small text-secondary">${escapeHtml(s.collection_time || '06:00 AM - 09:00 AM')}</div>
                                            </td>
                                            <td>
                                                <div class="small fw-semibold text-dark">${escapeHtml(s.assigned_personnel || 'Danilo Santos')}</div>
                                                <div class="small text-secondary">${escapeHtml(s.vehicle_unit || 'Truck MGL-01')}</div>
                                            </td>
                                            <td><span class="badge-on-schedule">${escapeHtml(s.status)}</span></td>
                                            <td class="text-end">
                                                <select class="form-select form-select-sm d-inline-block" style="width: 132px;" onchange="EcoApp.changeScheduleStatus(${s.id}, this.value)">
                                                    <option value="On Schedule" ${s.status === 'On Schedule' ? 'selected' : ''}>On Schedule</option>
                                                    <option value="In Progress" ${s.status === 'In Progress' ? 'selected' : ''}>In Progress</option>
                                                    <option value="Completed" ${s.status === 'Completed' ? 'selected' : ''}>Completed</option>
                                                    <option value="Delayed" ${s.status === 'Delayed' ? 'selected' : ''}>Delayed</option>
                                                </select>
                                            </td>
                                        </tr>
                                    `).join('')}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>

                <div class="col-lg-4">
                    <div class="linis-card p-4">
                        <h3 class="h6 fw-bold mb-2 pb-2 border-bottom">
                            <i class="bi bi-plus-circle-fill text-success me-1"></i>Publish Collection Schedule
                        </h3>
                        <form id="addScheduleForm">
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Area / Barangay Zone</label>
                                <input type="text" id="sch_area" class="form-control form-control-sm" placeholder="e.g. Poblacion Proper" required>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Waste Type (RA 9003)</label>
                                <select id="sch_type" class="form-select form-select-sm">
                                    <option value="Residual Waste">Residual Waste</option>
                                    <option value="Biodegradable">Biodegradable</option>
                                    <option value="Recyclable">Recyclable</option>
                                    <option value="Special Waste">Special Waste</option>
                                </select>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Collection Day</label>
                                <input type="text" id="sch_day" class="form-control form-control-sm" placeholder="e.g. Apr. 30, 2026 (Wed)" required>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Collection Window</label>
                                <input type="text" id="sch_time" class="form-control form-control-sm" value="06:00 AM - 09:00 AM">
                            </div>
                            <div class="row g-2 mb-3">
                                <div class="col-6">
                                    <label class="form-label small fw-bold">Personnel</label>
                                    <input type="text" id="sch_person" class="form-control form-control-sm" value="Danilo Santos">
                                </div>
                                <div class="col-6">
                                    <label class="form-label small fw-bold">Vehicle</label>
                                    <input type="text" id="sch_vehicle" class="form-control form-control-sm" value="Truck MGL-01">
                                </div>
                            </div>
                            <button type="submit" class="btn btn-brand w-100">
                                <i class="bi bi-calendar-plus me-1"></i>Save Schedule
                            </button>
                        </form>
                    </div>
                </div>
            </div>
        `;

        document.getElementById('addScheduleForm').addEventListener('submit', function (e) {
            e.preventDefault();
            EcoStore.addSchedule({
                area_name: document.getElementById('sch_area').value.trim(),
                waste_type: document.getElementById('sch_type').value,
                collection_day: document.getElementById('sch_day').value.trim(),
                collection_time: document.getElementById('sch_time').value.trim(),
                assigned_personnel: document.getElementById('sch_person').value.trim(),
                vehicle_unit: document.getElementById('sch_vehicle').value.trim()
            });
            flash('New collection schedule published!', 'success');
            renderCurrentRoute();
        });
    }

    function changeScheduleStatus(id, newStatus) {
        EcoStore.updateScheduleStatus(id, newStatus);
        flash(`Collection schedule status updated to ${newStatus}.`, 'info');
        renderCurrentRoute();
    }

    /* ----------------------------------------------------------------------
       Announcements & RA 9003 Waste Segregation View (#/announcements)
       ---------------------------------------------------------------------- */
    function viewAnnouncements(mainEl) {
        const announcements = EcoStore.getAnnouncements();

        mainEl.innerHTML = `
            <div class="row g-4">
                <div class="col-lg-8">
                    <div class="linis-card p-4 mb-4">
                        <div class="eyebrow-badge mb-2">
                            <i class="bi bi-recycle"></i>
                            <span>Republic Act No. 9003 &bull; Ecological Solid Waste Management</span>
                        </div>
                        <h2 class="h5 fw-bold mb-3 pb-2 border-bottom">Minglanilla Waste Classification &amp; Segregation Guide</h2>
                        <div class="row g-3">
                            <div class="col-md-6">
                                <div class="p-3 rounded-3 border h-100" style="background: #f0fdf4; border-color: #bbf7d0 !important;">
                                    <span class="badge bg-success mb-2">1. Biodegradable (Compostable)</span>
                                    <p class="small text-secondary mb-2">Food scraps, kitchen waste, fruit/vegetable peelings, yard trimmings, and dry leaves.</p>
                                    <div class="small fw-semibold text-dark"><i class="bi bi-check2-circle text-success me-1"></i>Composting &amp; scheduled organic pickup.</div>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="p-3 rounded-3 border h-100" style="background: #eff6ff; border-color: #bfdbfe !important;">
                                    <span class="badge bg-primary mb-2">2. Recyclable Materials (MRF)</span>
                                    <p class="small text-secondary mb-2">Clean PET plastic bottles, aluminum/tin cans, cardboard, paper, and glass bottles.</p>
                                    <div class="small fw-semibold text-dark"><i class="bi bi-check2-circle text-primary me-1"></i>Rinsed and recovered at Minglanilla MRF.</div>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="p-3 rounded-3 border h-100" style="background: #fffbeb; border-color: #fde68a !important;">
                                    <span class="badge bg-warning text-dark mb-2">3. Residual Waste</span>
                                    <p class="small text-secondary mb-2">Sachets, candy wrappers, soiled styrofoam, sanitary composites, and non-recyclables.</p>
                                    <div class="small fw-semibold text-dark"><i class="bi bi-check2-circle text-warning me-1"></i>Tied securely for municipal truck collection.</div>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="p-3 rounded-3 border h-100" style="background: #fef2f2; border-color: #fecaca !important;">
                                    <span class="badge bg-danger mb-2">4. Special / Bulky Waste</span>
                                    <p class="small text-secondary mb-2">E-waste, broken bulbs, batteries, paint containers, and bulky household items.</p>
                                    <div class="small fw-semibold text-dark"><i class="bi bi-check2-circle text-danger me-1"></i>Pinpoint on GIS map for special collection.</div>
                                </div>
                            </div>
                        </div>
                    </div>

                    <div class="linis-card p-4">
                        <div class="d-flex justify-content-between align-items-center mb-3 pb-2 border-bottom">
                            <h2 class="h5 fw-bold mb-0"><i class="bi bi-megaphone-fill text-success me-2"></i>Community Announcements &amp; Clean-Up Drives</h2>
                            <span class="badge bg-light text-dark border">${announcements.length} Published</span>
                        </div>
                        <div class="vstack gap-3">
                            ${announcements.map(a => `
                                <div class="p-3 rounded-3 border bg-light">
                                    <div class="d-flex justify-content-between align-items-center mb-2">
                                        <span class="badge-on-schedule">${escapeHtml(a.category)}</span>
                                        <span class="small text-secondary"><i class="bi bi-calendar3 me-1"></i>${escapeHtml(a.event_date)}</span>
                                    </div>
                                    <h3 class="h6 fw-bold text-dark mb-1">${escapeHtml(a.title)}</h3>
                                    <p class="small text-secondary mb-2">${escapeHtml(a.content)}</p>
                                    <div class="small text-dark fw-semibold"><i class="bi bi-geo-alt-fill text-danger me-1"></i>${escapeHtml(a.location)}</div>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                </div>

                <div class="col-lg-4">
                    <div class="linis-card p-4 mb-4">
                        <h3 class="h6 fw-bold mb-2 pb-2 border-bottom"><i class="bi bi-plus-circle-fill text-success me-1"></i>Publish Announcement</h3>
                        <form id="addAnnouncementForm">
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Title</label>
                                <input type="text" id="ann_title" class="form-control form-control-sm" placeholder="e.g. Barangay Clean-Up Drive" required>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Category</label>
                                <select id="ann_cat" class="form-select form-select-sm">
                                    <option value="Clean-Up Drive">Clean-Up Drive</option>
                                    <option value="Segregation Advisory">Segregation Advisory</option>
                                    <option value="Collection Schedule">Collection Schedule</option>
                                </select>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Date / Time</label>
                                <input type="text" id="ann_date" class="form-control form-control-sm" placeholder="e.g. Saturday, 6:00 AM" required>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Location</label>
                                <input type="text" id="ann_loc" class="form-control form-control-sm" value="Barangay Poblacion, Minglanilla">
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Message</label>
                                <textarea id="ann_content" rows="3" class="form-control form-control-sm" required></textarea>
                            </div>
                            <button type="submit" class="btn btn-brand w-100">Publish Announcement</button>
                        </form>
                    </div>
                </div>
            </div>
        `;

        document.getElementById('addAnnouncementForm').addEventListener('submit', function (e) {
            e.preventDefault();
            EcoStore.addAnnouncement({
                title: document.getElementById('ann_title').value.trim(),
                category: document.getElementById('ann_cat').value,
                event_date: document.getElementById('ann_date').value.trim(),
                location: document.getElementById('ann_loc').value.trim(),
                content: document.getElementById('ann_content').value.trim()
            });
            flash('Community announcement published!', 'success');
            renderCurrentRoute();
        });
    }

    /* ----------------------------------------------------------------------
       Reports & Analytics View (#/analytics)
       ---------------------------------------------------------------------- */
    function viewAnalytics(mainEl) {
        const reports = EcoStore.getReports();
        const history = EcoStore.getAuditHistory();
        const total = reports.length;
        const pending = reports.filter(r => r.current_status === 'Pending').length;
        const inProgress = reports.filter(r => r.current_status === 'In Progress').length;
        const completed = reports.filter(r => r.is_addressed).length;
        const rate = total > 0 ? ((completed / total) * 100).toFixed(1) : '0.0';

        const catMap = {};
        reports.forEach(r => {
            catMap[r.waste_category] = (catMap[r.waste_category] || 0) + 1;
        });

        mainEl.innerHTML = `
            <div class="d-flex flex-wrap justify-content-between align-items-center mb-3 gap-2">
                <div>
                    <div class="eyebrow-badge mb-1"><i class="bi bi-bar-chart-fill"></i><span>LinisLink Analytical Summary &bull; Minglanilla</span></div>
                    <h2 class="h4 fw-bold mb-0">Waste Collection Monitoring &amp; Analytics</h2>
                </div>
                <button type="button" class="btn btn-sm btn-outline-secondary" onclick="window.print()">
                    <i class="bi bi-printer me-1"></i>Print Summary Report
                </button>
            </div>

            <div class="row g-3 mb-4">
                <div class="col-xl-3 col-sm-6">
                    <div class="linis-kpi-card">
                        <div class="linis-kpi-circle green"><i class="bi bi-file-earmark-text-fill"></i></div>
                        <div class="linis-kpi-body">
                            <div class="linis-kpi-title">Total Reports</div>
                            <div class="linis-kpi-row"><div class="linis-kpi-num">${total}</div><span class="linis-kpi-trend up-green">100%</span></div>
                        </div>
                    </div>
                </div>
                <div class="col-xl-3 col-sm-6">
                    <div class="linis-kpi-card">
                        <div class="linis-kpi-circle orange"><i class="bi bi-clock-fill"></i></div>
                        <div class="linis-kpi-body">
                            <div class="linis-kpi-title">Pending</div>
                            <div class="linis-kpi-row"><div class="linis-kpi-num">${pending}</div><span class="linis-kpi-trend up-orange">Awaiting Crew</span></div>
                        </div>
                    </div>
                </div>
                <div class="col-xl-3 col-sm-6">
                    <div class="linis-kpi-card">
                        <div class="linis-kpi-circle blue"><i class="bi bi-truck"></i></div>
                        <div class="linis-kpi-body">
                            <div class="linis-kpi-title">In Progress</div>
                            <div class="linis-kpi-row"><div class="linis-kpi-num">${inProgress}</div><span class="linis-kpi-trend up-blue">En Route</span></div>
                        </div>
                    </div>
                </div>
                <div class="col-xl-3 col-sm-6">
                    <div class="linis-kpi-card">
                        <div class="linis-kpi-circle green"><i class="bi bi-check-lg"></i></div>
                        <div class="linis-kpi-body">
                            <div class="linis-kpi-title">Completed (${rate}%)</div>
                            <div class="linis-kpi-row"><div class="linis-kpi-num">${completed}</div><span class="linis-kpi-trend up-green">Addressed</span></div>
                        </div>
                    </div>
                </div>
            </div>

            <div class="row g-4">
                <div class="col-lg-5">
                    <div class="linis-card p-4 h-100">
                        <h3 class="h6 fw-bold mb-3 pb-2 border-bottom">Reported Concerns by Waste Category</h3>
                        <div class="vstack gap-3">
                            ${Object.entries(catMap).map(([cat, cnt]) => {
                                const pct = total > 0 ? ((cnt / total) * 100).toFixed(1) : 0;
                                return `
                                    <div>
                                        <div class="d-flex justify-content-between small fw-semibold mb-1">
                                            <span>${escapeHtml(cat)}</span>
                                            <span>${cnt} reports (${pct}%)</span>
                                        </div>
                                        <div class="progress" style="height: 9px; border-radius: 999px;">
                                            <div class="progress-bar bg-success" style="width: ${pct}%;"></div>
                                        </div>
                                    </div>
                                `;
                            }).join('')}
                        </div>
                    </div>
                </div>

                <div class="col-lg-7">
                    <div class="linis-card p-4 h-100">
                        <h3 class="h6 fw-bold mb-3 pb-2 border-bottom">Recent Collection &amp; Status Activity Log</h3>
                        <div class="table-responsive">
                            <table class="linis-schedule-table">
                                <thead>
                                    <tr>
                                        <th>Code</th>
                                        <th>Status</th>
                                        <th>Updated By</th>
                                        <th>Remarks</th>
                                        <th>Time</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    ${history.slice(0, 8).map(h => `
                                        <tr>
                                            <td class="font-monospace fw-bold">${escapeHtml(h.report ? h.report.tracking_code : 'N/A')}</td>
                                            <td><span class="badge ${statusBadgeClass(h.new_status)}">${escapeHtml(h.new_status)}</span></td>
                                            <td class="small fw-semibold">${escapeHtml(h.updated_by.full_name)}</td>
                                            <td class="small text-secondary">${escapeHtml(h.note)}</td>
                                            <td class="small text-secondary">${formatRelativeAgo(h.timestamp)}</td>
                                        </tr>
                                    `).join('')}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    /* ----------------------------------------------------------------------
       Settings & Role Switcher View (#/settings)
       ---------------------------------------------------------------------- */
    function viewSettings(mainEl) {
        const users = EcoStore.getAllUsers();
        mainEl.innerHTML = `
            <div class="row g-4">
                <div class="col-lg-5">
                    <div class="linis-card p-4 mb-4">
                        <h2 class="h5 fw-bold mb-2 pb-2 border-bottom"><i class="bi bi-sliders2 text-success me-2"></i>Quick Actor Role Switcher</h2>
                        <p class="small text-secondary mb-3">Switch between the primary system actors in LinisLink:</p>
                        <div class="d-grid gap-2">
                            <button type="button" class="btn btn-outline-success text-start p-3" onclick="EcoApp.demoLogin('admin')">
                                <div class="fw-bold"><i class="bi bi-shield-check me-2"></i>1. Barangay Admin / Waste Officer</div>
                                <div class="small text-secondary">Manages schedules, announcements, personnel &amp; monitoring</div>
                            </button>
                            <button type="button" class="btn btn-outline-primary text-start p-3" onclick="EcoApp.demoLogin('personnel')">
                                <div class="fw-bold"><i class="bi bi-truck me-2"></i>2. Waste Collector / Collection Personnel</div>
                                <div class="small text-secondary">Starts route to pinpointed bins &amp; marks bins In Progress / Collected / Cleaned</div>
                            </button>
                            <button type="button" class="btn btn-outline-dark text-start p-3" onclick="EcoApp.demoLogin('resident')">
                                <div class="fw-bold"><i class="bi bi-geo-alt-fill text-danger me-2"></i>3. Resident / Household</div>
                                <div class="small text-secondary">1-click pinpoints full bins on the GIS map (photo optional)</div>
                            </button>
                        </div>
                        <div class="d-flex gap-2 mt-3 pt-3 border-top">
                            <button type="button" class="btn btn-sm btn-brand flex-grow-1" onclick="EcoApp.loadSampleData()">
                                <i class="bi bi-database-add me-1"></i>Restore Sample Data
                            </button>
                            <button type="button" class="btn btn-sm btn-outline-danger" onclick="EcoApp.clearAllReports()">
                                <i class="bi bi-trash me-1"></i>Clear Reports
                            </button>
                        </div>
                    </div>
                </div>

                <div class="col-lg-7">
                    <div class="linis-card p-4">
                        <div class="d-flex justify-content-between align-items-center mb-3 pb-2 border-bottom">
                            <h2 class="h5 fw-bold mb-0"><i class="bi bi-people-fill text-success me-2"></i>Registered System Accounts</h2>
                            <a href="#/admin/users" class="btn btn-sm btn-brand">Manage Personnel</a>
                        </div>
                        <div class="table-responsive">
                            <table class="linis-schedule-table">
                                <thead>
                                    <tr>
                                        <th>Full Name</th>
                                        <th>Role</th>
                                        <th>Contact</th>
                                        <th>Status</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    ${users.map(u => `
                                        <tr>
                                            <td>
                                                <div class="fw-bold text-dark">${escapeHtml(u.full_name)}</div>
                                                <div class="small text-secondary">@${escapeHtml(u.username)} &bull; ${escapeHtml(u.email)}</div>
                                            </td>
                                            <td><span class="badge bg-light text-dark border">${escapeHtml(u.role)}</span></td>
                                            <td class="small text-secondary">${escapeHtml(u.phone_number)}</td>
                                            <td><span class="badge-on-schedule">${escapeHtml(u.account_status)}</span></td>
                                        </tr>
                                    `).join('')}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    /* ----------------------------------------------------------------------
       Resident Views (1-Click Pinpoint + Optional Photo)
       ---------------------------------------------------------------------- */
    function viewResidentNewReport(mainEl) {
        let user = EcoStore.getCurrentUser();
        if (!user) {
            user = EcoStore.getUserById(4);
            EcoStore.setCurrentUser(user.id);
        }

        mainEl.innerHTML = `
            <div class="row g-4">
                <div class="col-lg-8">
                    <div class="linis-card p-4 h-100 d-flex flex-column">
                        <div class="d-flex flex-wrap justify-content-between align-items-center mb-3 gap-2">
                            <div>
                                <h2 class="h5 fw-bold mb-0">1. Pinpoint Bin Location on Map <span class="badge-on-schedule ms-1">Required</span></h2>
                                <div class="text-secondary small">Click anywhere inside the green boundary of Minglanilla Poblacion to place the pin</div>
                            </div>
                            <button type="button" class="btn btn-outline-secondary btn-sm" id="btnLocateMe">
                                <i class="bi bi-crosshair me-1"></i>Use My Location
                            </button>
                        </div>

                        <div class="d-flex flex-wrap gap-1 mb-3 align-items-center">
                            <span class="small fw-semibold text-secondary me-1">Quick Pin:</span>
                            ${POBLACION_LANDMARKS.map(lm => `
                                <button type="button" class="btn btn-xs btn-outline-secondary btn-landmark-jump" data-lat="${lm.lat}" data-lng="${lm.lng}">
                                    ${escapeHtml(lm.name)}
                                </button>
                            `).join('')}
                        </div>

                        <div id="pickerMap" class="eco-map-container flex-grow-1" style="min-height: 440px;"></div>

                        <div id="coordinatePreview" class="coordinate-preview-box mt-3 text-center">
                            <div class="text-secondary small">
                                <i class="bi bi-geo-alt text-success me-1"></i>
                                Click inside the highlighted boundary on the map above to pinpoint the full garbage bin.
                            </div>
                        </div>
                    </div>
                </div>

                <div class="col-lg-4">
                    <div class="linis-card p-4 h-100 d-flex flex-column justify-content-between">
                        <form id="reportForm" class="d-flex flex-column h-100 justify-content-between" novalidate>
                            <div>
                                <input type="hidden" id="reportLat" value="">
                                <input type="hidden" id="reportLng" value="">
                                <input type="hidden" id="location_description" value="">

                                <div class="mb-4">
                                    <div class="d-flex justify-content-between align-items-center mb-2">
                                        <h2 class="h6 fw-bold mb-0">2. Add Photo of Bin</h2>
                                        <span class="badge bg-light text-secondary border">Optional</span>
                                    </div>
                                    <p class="text-secondary small mb-3">
                                        You may attach a photo of the full garbage bin, or leave this blank and submit right away.
                                    </p>

                                    <div class="upload-dropzone" onclick="document.getElementById('photoInput').click()">
                                        <div id="dropzonePrompt">
                                            <i class="bi bi-camera text-success fs-2 d-block mb-2"></i>
                                            <div class="fw-semibold text-dark small">Click to attach a photo (Optional)</div>
                                            <div class="text-secondary mt-1" style="font-size: 0.75rem;">JPG, PNG, or WEBP</div>
                                        </div>
                                        <div id="photoPreviewContainer" style="display: none;">
                                            <img id="photoPreviewImg" src="#" alt="Preview" class="img-fluid rounded border shadow-xs" style="max-height: 170px;">
                                            <div class="small text-success fw-semibold mt-2">
                                                <i class="bi bi-check-circle-fill me-1"></i>Photo attached
                                            </div>
                                        </div>
                                    </div>
                                    <input type="file" class="d-none" id="photoInput" accept="image/*">
                                </div>

                                <div class="p-3 rounded-3 bg-light border small text-secondary mb-4">
                                    <div class="fw-semibold text-dark mb-1"><i class="bi bi-info-circle text-success me-1"></i>Automatic Recording</div>
                                    Your pinpointed map coordinates, nearest Minglanilla landmark, submission timestamp, and <strong>Pending</strong> status are recorded automatically.
                                </div>
                            </div>

                            <div class="pt-3 border-top">
                                <button type="submit" class="btn btn-secondary w-100 py-2" id="btnSubmitReport" disabled>
                                    <i class="bi bi-geo-alt-fill me-1"></i>Submit Pinpointed Bin
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            </div>
        `;

        const picker = EcoGIS.initReportPickerMap('pickerMap', 'reportLat', 'reportLng', 'coordinatePreview', 'btnSubmitReport');
        let attachedPhotoDataUrl = null;

        document.querySelectorAll('.btn-landmark-jump').forEach(btn => {
            btn.addEventListener('click', function () {
                picker.setMarker(parseFloat(this.getAttribute('data-lat')), parseFloat(this.getAttribute('data-lng')));
            });
        });

        const locateBtn = document.getElementById('btnLocateMe');
        if (locateBtn) {
            locateBtn.addEventListener('click', function () {
                if (!navigator.geolocation) return;
                navigator.geolocation.getCurrentPosition(pos => {
                    picker.setMarker(pos.coords.latitude, pos.coords.longitude);
                });
            });
        }

        const photoInput = document.getElementById('photoInput');
        if (photoInput) {
            photoInput.addEventListener('change', function () {
                const file = this.files[0];
                if (file) {
                    const reader = new FileReader();
                    reader.onload = function (e) {
                        attachedPhotoDataUrl = e.target.result;
                        document.getElementById('photoPreviewImg').src = attachedPhotoDataUrl;
                        document.getElementById('photoPreviewContainer').style.display = 'block';
                        document.getElementById('dropzonePrompt').style.display = 'none';
                    };
                    reader.readAsDataURL(file);
                }
            });
        }

        document.getElementById('reportForm').addEventListener('submit', function (e) {
            e.preventDefault();
            const lat = document.getElementById('reportLat').value;
            const lng = document.getElementById('reportLng').value;
            if (!lat || !lng || !isPointInPoblacion(lat, lng)) return;
            const autoLocation = document.getElementById('location_description').value.trim() || getNearestLandmarkLabel(lat, lng);
            const created = EcoStore.createReport({
                resident_id: user.id,
                title: 'Full Garbage Bin',
                description: `Pinpointed full garbage bin at ${autoLocation} (${lat}, ${lng}).`,
                waste_category: 'Full Garbage Bin',
                location_description: autoLocation,
                latitude: lat,
                longitude: lng,
                photo_data_url: attachedPhotoDataUrl
            });
            flash(`Waste report ${created.tracking_code} submitted and pinned on the LinisLink GIS map!`, 'success');
            navigate(`#/resident/report/${created.id}`);
        });
    }

    /* ----------------------------------------------------------------------
       Personnel Shared GIS Map & Route Navigation View (#/personnel/map, #/admin/map)
       ---------------------------------------------------------------------- */
    function viewFullGisMap(mainEl, params) {
        const user = EcoStore.getCurrentUser();
        const outstanding_reports = EcoStore.getReports().filter(r => r.is_outstanding);

        mainEl.innerHTML = `
            <div class="row g-3">
                <div class="col-12">
                    <div class="linis-card p-4">
                        <div class="d-flex flex-wrap justify-content-between align-items-center mb-3 pb-2 border-bottom gap-2">
                            <div>
                                <h2 class="h4 fw-bold mb-1">LinisLink Shared GIS Map &amp; Route Navigation</h2>
                                <p class="text-secondary small mb-0">
                                    Click <strong>Start</strong> on any pinpointed bin to isolate that destination and draw the turn-by-turn route from your starting location.
                                </p>
                            </div>
                            <select id="fullMapFilter" class="form-select form-select-sm" style="max-width: 220px;">
                                <option value="all">Show All Markers</option>
                                <option value="Pending">Pending (Red Pins)</option>
                                <option value="In Progress">In Progress (Orange Pins)</option>
                                <option value="Completed">Completed (Green Pins)</option>
                            </select>
                        </div>

                        <div class="row g-3">
                            <div class="col-lg-8">
                                <div id="collectorFullRouteMap" class="eco-map-container map-lg"></div>
                            </div>
                            <div class="col-lg-4">
                                <div class="p-3 h-100 rounded-3 bg-light border">
                                    <div class="d-flex justify-content-between align-items-center mb-3 pb-2 border-bottom">
                                        <h3 class="h6 fw-bold mb-0">Active Pinpointed Bins</h3>
                                        <span class="badge badge-status-pending">${outstanding_reports.length} Active</span>
                                    </div>
                                    <div class="vstack gap-2 small" style="max-height: 540px; overflow-y: auto;">
                                        ${outstanding_reports.map(r => `
                                            <div class="rounded-3 border bg-white p-3">
                                                <div class="d-flex justify-content-between align-items-center mb-1">
                                                    <span class="badge ${statusBadgeClass(r.current_status)}">${escapeHtml(r.ui_status_label)}</span>
                                                    <span class="font-monospace text-secondary fw-semibold">${escapeHtml(r.tracking_code)}</span>
                                                </div>
                                                <div class="fw-bold text-dark">${escapeHtml(r.title)}</div>
                                                <div class="text-secondary small mb-2"><i class="bi bi-geo-alt text-danger me-1"></i>${escapeHtml(r.location_description)}</div>
                                                <div class="d-flex flex-wrap gap-1 pt-2 border-top">
                                                    <button type="button" class="btn btn-xs btn-primary" onclick="EcoGIS.startBinRoute('collectorFullRouteMap', ${r.id})">
                                                        <i class="bi bi-cursor-fill me-1"></i>Start
                                                    </button>
                                                    <button type="button" class="btn btn-xs btn-outline-primary" onclick="EcoApp.quickMarkReport(${r.id}, 'In Progress')">In Progress</button>
                                                    <button type="button" class="btn btn-xs btn-brand" onclick="EcoApp.quickMarkReport(${r.id}, 'Collected')">Collected</button>
                                                    <button type="button" class="btn btn-xs btn-outline-secondary" onclick="EcoApp.quickMarkReport(${r.id}, 'Cleaned')">Cleaned</button>
                                                </div>
                                            </div>
                                        `).join('')}
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;

        const mapCtrl = EcoGIS.initReportsMap('collectorFullRouteMap', {
            initialStatus: 'all',
            role: user ? user.role : 'personnel'
        });

        document.getElementById('fullMapFilter').addEventListener('change', function () {
            mapCtrl.loadReports(this.value, 'all');
        });

        const startRouteId = params ? params.get('start_route') : null;
        if (startRouteId) {
            setTimeout(() => EcoGIS.startBinRoute('collectorFullRouteMap', startRouteId), 200);
        }
    }

    function quickMarkReport(reportId, status) {
        let user = EcoStore.getCurrentUser();
        if (!user) user = EcoStore.getUserById(2);
        const updated = EcoStore.updateReportStatus({
            report_id: reportId,
            personnel_id: user.id,
            new_status: status,
            notes: `Updated to ${status} by ${user.full_name}.`
        });
        if (updated) flash(`Report ${updated.tracking_code} marked as ${status}.`, 'success');
        renderCurrentRoute();
    }

    /* ----------------------------------------------------------------------
       Master Waste Reports Table (#/admin/reports, #/personnel/tasks, #/resident/reports)
       ---------------------------------------------------------------------- */
    function viewReportsList(mainEl, params) {
        const statusFilter = params.get('status') || '';
        const searchQ = (params.get('search') || '').toLowerCase();
        let reports = EcoStore.getReports();

        if (statusFilter === 'Pending') reports = reports.filter(r => r.current_status === 'Pending');
        else if (statusFilter === 'In Progress') reports = reports.filter(r => r.current_status === 'In Progress');
        else if (statusFilter === 'Completed') reports = reports.filter(r => r.is_addressed);

        if (searchQ) {
            reports = reports.filter(r =>
                r.tracking_code.toLowerCase().includes(searchQ) ||
                r.title.toLowerCase().includes(searchQ) ||
                r.location_description.toLowerCase().includes(searchQ)
            );
        }

        mainEl.innerHTML = `
            <div class="linis-card p-4">
                <div class="d-flex flex-wrap justify-content-between align-items-center mb-3 pb-2 border-bottom gap-2">
                    <div>
                        <h2 class="h4 fw-bold mb-1">Waste Reports &amp; Pinpointed Bins</h2>
                        <p class="text-secondary small mb-0">Monitor Pending, In Progress, and Completed waste concerns in Minglanilla.</p>
                    </div>
                    <div class="d-flex gap-2">
                        <a href="#/resident/report/new" class="btn btn-sm btn-brand">
                            <i class="bi bi-plus-lg me-1"></i>Pinpoint Full Bin
                        </a>
                    </div>
                </div>

                <ul class="nav nav-pills mb-3 gap-2">
                    <li class="nav-item"><a class="nav-link ${statusFilter === '' ? 'active bg-success text-white' : 'bg-light border text-dark'}" href="#/admin/reports">All (${EcoStore.getReports().length})</a></li>
                    <li class="nav-item"><a class="nav-link ${statusFilter === 'Pending' ? 'active bg-danger text-white' : 'bg-light border text-dark'}" href="#/admin/reports?status=Pending">Pending</a></li>
                    <li class="nav-item"><a class="nav-link ${statusFilter === 'In Progress' ? 'active bg-primary text-white' : 'bg-light border text-dark'}" href="#/admin/reports?status=In Progress">In Progress</a></li>
                    <li class="nav-item"><a class="nav-link ${statusFilter === 'Completed' ? 'active bg-success text-white' : 'bg-light border text-dark'}" href="#/admin/reports?status=Completed">Completed</a></li>
                </ul>

                <div class="table-responsive">
                    <table class="linis-schedule-table">
                        <thead>
                            <tr>
                                <th>Tracking ID</th>
                                <th>Concern</th>
                                <th>Location</th>
                                <th>Submitted</th>
                                <th>Status</th>
                                <th class="text-end">Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${reports.map(r => `
                                <tr>
                                    <td class="font-monospace fw-bold">${escapeHtml(r.tracking_code)}</td>
                                    <td>
                                        <div class="d-flex align-items-center gap-2">
                                            <img src="${getReportThumb(r)}" alt="" style="width: 40px; height: 40px; border-radius: 8px; object-fit: cover;">
                                            <div>
                                                <div class="fw-bold text-dark">${escapeHtml(r.title)}</div>
                                                <div class="small text-secondary">${escapeHtml(r.waste_category)}</div>
                                            </div>
                                        </div>
                                    </td>
                                    <td>
                                        <div class="small fw-semibold text-dark"><i class="bi bi-geo-alt-fill text-danger me-1"></i>${escapeHtml(r.location_description)}</div>
                                        <div class="small text-secondary font-monospace">${r.latitude}, ${r.longitude}</div>
                                    </td>
                                    <td class="small text-secondary">${formatDateTime(r.submission_timestamp)}</td>
                                    <td><span class="badge ${statusBadgeClass(r.current_status)}">${escapeHtml(r.ui_status_label)} (${escapeHtml(r.current_status)})</span></td>
                                    <td class="text-end">
                                        <div class="d-inline-flex flex-wrap gap-1 justify-content-end">
                                            <a href="#/personnel/map?start_route=${r.id}" class="btn btn-xs btn-primary"><i class="bi bi-cursor-fill me-1"></i>Start Route</a>
                                            <button type="button" class="btn btn-xs btn-outline-primary" onclick="EcoApp.quickMarkReport(${r.id}, 'In Progress')">In Progress</button>
                                            <button type="button" class="btn btn-xs btn-brand" onclick="EcoApp.quickMarkReport(${r.id}, 'Collected')">Collected</button>
                                            <button type="button" class="btn btn-xs btn-outline-secondary" onclick="EcoApp.quickMarkReport(${r.id}, 'Cleaned')">Cleaned</button>
                                            <a href="#/personnel/report/${r.id}" class="btn btn-xs btn-outline-dark">Details</a>
                                        </div>
                                    </td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                </div>
            </div>
        `;
    }

    /* ----------------------------------------------------------------------
       Report Detail & Status Update View
       ---------------------------------------------------------------------- */
    function viewReportDetail(mainEl, reportId) {
        const report = EcoStore.getReportById(reportId);
        if (!report) {
            navigate('#/admin/reports');
            return;
        }
        const user = EcoStore.getCurrentUser() || EcoStore.getUserById(2);

        mainEl.innerHTML = `
            <div class="row g-4">
                <div class="col-lg-7">
                    <div class="linis-card p-4 mb-4">
                        <div class="d-flex justify-content-between align-items-start border-bottom pb-3 mb-3">
                            <div>
                                <div class="small text-secondary font-monospace">${escapeHtml(report.tracking_code)}</div>
                                <h2 class="h4 fw-bold mb-1">${escapeHtml(report.title)}</h2>
                                <span class="badge ${statusBadgeClass(report.current_status)}">${escapeHtml(report.ui_status_label)} (${escapeHtml(report.current_status)})</span>
                            </div>
                            <a href="#/personnel/map?start_route=${report.id}" class="btn btn-sm btn-primary">
                                <i class="bi bi-cursor-fill me-1"></i>Start Route to Bin
                            </a>
                        </div>

                        <p class="small text-secondary mb-3">${escapeHtml(report.description)}</p>
                        <div class="p-3 rounded-3 bg-light border small mb-3">
                            <div><strong>Location:</strong> ${escapeHtml(report.location_description)}</div>
                            <div><strong>Coordinates:</strong> <span class="font-monospace">${report.latitude}, ${report.longitude}</span></div>
                            <div><strong>Reported By:</strong> ${escapeHtml(report.resident.full_name)}</div>
                        </div>

                        <div id="detailMap" class="eco-map-container map-sm"></div>
                    </div>
                </div>

                <div class="col-lg-5">
                    <div class="linis-card p-4 mb-4">
                        <h3 class="h6 fw-bold mb-3 pb-2 border-bottom">Update Report Status</h3>
                        <form id="updateStatusForm">
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Status</label>
                                <select id="upd_status" class="form-select">
                                    <option value="Pending" ${report.current_status === 'Pending' ? 'selected' : ''}>Pending</option>
                                    <option value="In Progress" ${report.current_status === 'In Progress' ? 'selected' : ''}>In Progress (Crew En Route)</option>
                                    <option value="Collected" ${report.current_status === 'Collected' ? 'selected' : ''}>Completed — Collected</option>
                                    <option value="Cleaned" ${report.current_status === 'Cleaned' ? 'selected' : ''}>Completed — Cleaned</option>
                                </select>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Collection Notes / Quantity</label>
                                <textarea id="upd_notes" rows="3" class="form-control" placeholder="e.g. Bin emptied and area cleaned.">${escapeHtml(report.collection_notes || '')}</textarea>
                            </div>
                            <button type="submit" class="btn btn-brand w-100">Save Status Update</button>
                        </form>
                    </div>

                    <div class="linis-card p-4">
                        <h3 class="h6 fw-bold mb-3 pb-2 border-bottom">Status History</h3>
                        <div class="eco-timeline">
                            ${report.status_history.map(h => `
                                <div class="timeline-step completed">
                                    <div class="timeline-step-dot"></div>
                                    <div class="d-flex justify-content-between">
                                        <span class="badge ${statusBadgeClass(h.new_status)}">${escapeHtml(h.new_status)}</span>
                                        <span class="small text-secondary">${formatDateTime(h.timestamp)}</span>
                                    </div>
                                    <div class="small fw-semibold mt-1">${escapeHtml(h.updated_by.full_name)}</div>
                                    <div class="small text-secondary">${escapeHtml(h.note || '')}</div>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                </div>
            </div>
        `;

        EcoGIS.initDetailMap('detailMap', report.latitude, report.longitude, report.tracking_code, report.current_status);

        document.getElementById('updateStatusForm').addEventListener('submit', function (e) {
            e.preventDefault();
            const st = document.getElementById('upd_status').value;
            const notes = document.getElementById('upd_notes').value.trim();
            EcoStore.updateReportStatus({
                report_id: report.id,
                personnel_id: user.id,
                new_status: st,
                notes: notes
            });
            flash(`Report ${report.tracking_code} updated to ${st}!`, 'success');
            renderCurrentRoute();
        });
    }

    /* ----------------------------------------------------------------------
       Personnel & Account Management View (#/admin/users)
       ---------------------------------------------------------------------- */
    function viewPersonnelUsers(mainEl) {
        const users = EcoStore.getAllUsers();
        mainEl.innerHTML = `
            <div class="row g-4">
                <div class="col-lg-4">
                    <div class="linis-card p-4">
                        <h3 class="h6 fw-bold mb-2 pb-2 border-bottom">Register Collection Personnel</h3>
                        <form id="createPersonnelForm">
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Full Name</label>
                                <input type="text" class="form-control form-control-sm" id="p_name" placeholder="e.g. Pedro Penduko" required>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Email</label>
                                <input type="email" class="form-control form-control-sm" id="p_email" placeholder="collector@linislink.ph" required>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Username</label>
                                <input type="text" class="form-control form-control-sm" id="p_username" placeholder="pedro_collector" required>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Phone</label>
                                <input type="text" class="form-control form-control-sm" id="p_phone" placeholder="0918-000-0000" required>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Password</label>
                                <input type="password" class="form-control form-control-sm" id="p_password" value="Collector123!" required>
                            </div>
                            <button type="submit" class="btn btn-brand w-100">Register Personnel</button>
                        </form>
                    </div>
                </div>

                <div class="col-lg-8">
                    <div class="linis-card p-4">
                        <h2 class="h5 fw-bold mb-3 pb-2 border-bottom">Personnel &amp; User Accounts (${users.length})</h2>
                        <div class="table-responsive">
                            <table class="linis-schedule-table">
                                <thead>
                                    <tr>
                                        <th>Name</th>
                                        <th>Role</th>
                                        <th>Contact</th>
                                        <th>Status</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    ${users.map(u => `
                                        <tr>
                                            <td>
                                                <div class="fw-bold text-dark">${escapeHtml(u.full_name)}</div>
                                                <div class="small text-secondary">@${escapeHtml(u.username)} &bull; ${escapeHtml(u.email)}</div>
                                            </td>
                                            <td><span class="badge bg-light text-dark border">${escapeHtml(u.role)}</span></td>
                                            <td class="small text-secondary">${escapeHtml(u.phone_number)}</td>
                                            <td><span class="badge-on-schedule">${escapeHtml(u.account_status)}</span></td>
                                        </tr>
                                    `).join('')}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </div>
        `;

        document.getElementById('createPersonnelForm').addEventListener('submit', function (e) {
            e.preventDefault();
            const res = EcoStore.createUser({
                full_name: document.getElementById('p_name').value.trim(),
                email: document.getElementById('p_email').value.trim(),
                username: document.getElementById('p_username').value.trim(),
                phone_number: document.getElementById('p_phone').value.trim(),
                password: document.getElementById('p_password').value,
                role: 'personnel'
            });
            if (res.error) {
                flash(res.error, 'danger');
                renderFlashMessages();
                return;
            }
            flash(`Personnel account created for ${res.user.full_name}!`, 'success');
            renderCurrentRoute();
        });
    }

    function viewNotifications(mainEl) {
        const user = EcoStore.getCurrentUser();
        EcoStore.markNotificationsRead(user ? user.id : null);
        const notifs = EcoStore.getNotificationsForUser(user ? user.id : null);
        mainEl.innerHTML = `
            <div class="linis-card p-4">
                <h2 class="h5 fw-bold mb-3 pb-2 border-bottom"><i class="bi bi-bell-fill text-success me-2"></i>System Notifications (${notifs.length})</h2>
                <div class="vstack gap-2">
                    ${notifs.map(n => `
                        <div class="p-3 rounded-3 bg-light border">
                            <div class="d-flex justify-content-between">
                                <div class="fw-bold small text-dark">${escapeHtml(n.title)}</div>
                                <small class="text-secondary">${formatRelativeAgo(n.created_timestamp)}</small>
                            </div>
                            <div class="small text-secondary mt-1">${escapeHtml(n.notification_message)}</div>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
    }

    /* ----------------------------------------------------------------------
       Main Route Dispatcher
       ---------------------------------------------------------------------- */
    function renderCurrentRoute() {
        const rawHash = window.location.hash || '#/';
        const cleanHash = rawHash.startsWith('#') ? rawHash.slice(1) : rawHash;
        const [pathPart, queryPart] = cleanHash.split('?');
        const routePath = pathPart || '/';
        const params = new URLSearchParams(queryPart || '');

        renderShell(routePath);
        renderFlashMessages();

        const mainEl = document.getElementById('appMainContent');
        if (!mainEl) return;

        window.scrollTo({ top: 0, behavior: 'instant' });

        if (['/', '', '/admin/dashboard', '/personnel/dashboard', '/resident/dashboard'].includes(routePath)) {
            viewMainDashboard(mainEl);
        } else if (['/admin/map', '/personnel/map', '/map'].includes(routePath)) {
            viewFullGisMap(mainEl, params);
        } else if (['/admin/reports', '/personnel/tasks', '/resident/reports'].includes(routePath)) {
            viewReportsList(mainEl, params);
        } else if (routePath === '/resident/report/new') {
            viewResidentNewReport(mainEl);
        } else if (routePath.startsWith('/admin/report/') || routePath.startsWith('/personnel/report/') || routePath.startsWith('/resident/report/')) {
            const id = routePath.split('/').pop();
            viewReportDetail(mainEl, id);
        } else if (routePath === '/schedules') {
            viewSchedules(mainEl);
        } else if (routePath === '/announcements' || routePath === '/about') {
            viewAnnouncements(mainEl);
        } else if (routePath === '/analytics' || routePath === '/admin/audit-log') {
            viewAnalytics(mainEl);
        } else if (routePath === '/admin/users' || routePath === '/personnel') {
            viewPersonnelUsers(mainEl);
        } else if (routePath === '/resident/notifications') {
            viewNotifications(mainEl);
        } else if (routePath === '/settings' || routePath === '/login' || routePath === '/register') {
            viewSettings(mainEl);
        } else {
            viewMainDashboard(mainEl);
        }
    }

    function init() {
        window.addEventListener('hashchange', renderCurrentRoute);
        renderCurrentRoute();
    }

    return {
        init,
        navigate,
        demoLogin,
        logout,
        quickMarkReport,
        changeScheduleStatus,
        loadSampleData,
        clearAllReports
    };
})();

document.addEventListener('DOMContentLoaded', function () {
    EcoApp.init();
});
