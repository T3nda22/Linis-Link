/**
 * LinisLink — Complete Client-Side Web & GIS Application for Netlify
 * A Community-Based Waste Collection and Management Monitoring System
 * Pilot Area: Barangay Poblacion (Wards 1–4), Minglanilla, Cebu, Philippines
 */

const POBLACION_POLYGON = [
    [10.2482, 123.7968],
    [10.2495, 123.8018],
    [10.2455, 123.8045],
    [10.2400, 123.8020],
    [10.2395, 123.7972],
    [10.2435, 123.7966],
    [10.2482, 123.7968]
];

const BBOX = {
    min_lat: 10.2390,
    max_lat: 10.2500,
    min_lng: 123.7960,
    max_lng: 123.8050
};

const POBLACION_LANDMARKS = [
    { name: 'Poblacion Ward 1 Barangay Hall (Caballero St.)', lat: 10.2445, lng: 123.7980, zone: 'Poblacion Ward 1' },
    { name: 'Minglanilla Public Market (Ward 1 Sector)', lat: 10.2440, lng: 123.7972, zone: 'Poblacion Ward 1' },
    { name: 'Caballero Street Commercial & Residential Zone', lat: 10.2452, lng: 123.7988, zone: 'Poblacion Ward 1' },
    { name: 'Ward 1 National Highway Junction', lat: 10.2428, lng: 123.7985, zone: 'Poblacion Ward 1' },
    { name: 'Poblacion Ward 1 Lower Coastal Purok', lat: 10.2418, lng: 123.8002, zone: 'Poblacion Ward 1' }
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

const MINGLANILLA_BARANGAYS = [
    'Poblacion Ward 1'
];

function cleanPhoneInput(raw) {
    if (!raw) return '';
    const s = String(raw).trim();
    if (s.startsWith('+')) {
        return '+' + s.slice(1).replace(/[\s\-()]/g, '');
    }
    return s.replace(/[\s\-()]/g, '');
}

function isValidPhPhone(raw) {
    const cleaned = cleanPhoneInput(raw);
    return /^(?:09\d{9}|\+639\d{9})$/.test(cleaned);
}

function normalizePhPhone(raw) {
    const cleaned = cleanPhoneInput(raw);
    if (!/^(?:09\d{9}|\+639\d{9})$/.test(cleaned)) return null;
    if (cleaned.startsWith('09')) return '+63' + cleaned.slice(1);
    return cleaned;
}

/* ==========================================================================
   Persistent Client-Side Database (localStorage)
   ========================================================================== */
const EcoStore = (function () {
    const STORAGE_KEY = 'linislink_minglanilla_db_v7';

    const DEFAULT_USERS = [
        {
            id: 1,
            full_name: 'Engr. Roberto Alcantara',
            email: 'admin@ecotrack.ph',
            username: 'admin',
            password: 'AdminPass123!',
            role: 'admin',
            phone_number: '+639175550100',
            barangay: 'Poblacion Ward 1',
            assigned_area: 'Barangay Poblacion Ward 1',
            is_phone_verified: true,
            otp_code: null,
            account_status: 'active',
            created_at: '2026-10-01T08:00:00.000Z'
        },
        {
            id: 2,
            full_name: 'Danilo Santos',
            email: 'collector1@ecotrack.ph',
            username: 'danilo_collector',
            password: 'CollectorPass123!',
            role: 'personnel',
            phone_number: '+639185550201',
            barangay: 'Poblacion Ward 1',
            assigned_area: 'Poblacion Ward 1',
            is_phone_verified: true,
            otp_code: null,
            account_status: 'active',
            created_at: '2026-10-01T08:05:00.000Z'
        },
        {
            id: 3,
            full_name: 'Ramon Fernandez',
            email: 'collector2@ecotrack.ph',
            username: 'ramon_collector',
            password: 'CollectorPass123!',
            role: 'personnel',
            phone_number: '+639185550202',
            barangay: 'Poblacion Ward 1',
            assigned_area: 'Poblacion Ward 1',
            is_phone_verified: true,
            otp_code: null,
            account_status: 'active',
            created_at: '2026-10-01T08:10:00.000Z'
        }
    ];

    function buildDefaultSeedState() {
        return {
            users: JSON.parse(JSON.stringify(DEFAULT_USERS)),
            reports: [],
            schedules: [],
            announcements: [],
            history: [],
            sms_logs: [],
            notifications: [],
            currentUserId: 1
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
            if (!parsed.sms_logs) parsed.sms_logs = buildDefaultSeedState().sms_logs;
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

    function addSchedule({ barangay, area_name, waste_type, collection_day, collection_time, assigned_personnel, vehicle_unit }) {
        const state = load();
        const nextId = state.schedules.length > 0 ? Math.max(...state.schedules.map(s => s.id)) + 1 : 1;
        const item = {
            id: nextId,
            barangay: barangay || 'Poblacion Ward 1',
            area_name: area_name || barangay || 'Poblacion Ward 1',
            waste_type,
            collection_day,
            collection_time: collection_time || '7:00 AM',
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

    function dispatchScheduleSms(scheduleId) {
        const state = load();
        const sched = state.schedules.find(s => s.id === Number(scheduleId));
        if (!sched) return { sent: 0, skipped_duplicate: 0, skipped_unverified: 0 };

        const bgy = sched.barangay || sched.area_name;
        const bgyLabel = bgy.toLowerCase().startsWith('barangay') ? bgy : `Barangay ${bgy}`;
        const smsText = `ECO TRACK REMINDER: Waste collection in ${bgyLabel} is scheduled for ${sched.collection_day}, at ${sched.collection_time || '7:00 AM'}. Please prepare and properly dispose of your waste. Thank you!`;

        const residents = state.users.filter(u => u.role === 'resident' && u.account_status === 'active' && u.barangay === bgy);
        let sentCount = 0;
        let dupCount = 0;
        let unvCount = 0;

        residents.forEach(res => {
            if (!res.phone_number || !res.is_phone_verified) {
                unvCount++;
                return;
            }
            const already = (state.sms_logs || []).some(
                l => l.user_id === res.id && l.schedule_id === sched.id && l.message_type === 'schedule_reminder'
            );
            if (already) {
                dupCount++;
                return;
            }
            const nextLogId = (state.sms_logs && state.sms_logs.length > 0) ? Math.max(...state.sms_logs.map(l => l.id)) + 1 : 1;
            state.sms_logs.unshift({
                id: nextLogId,
                user_id: res.id,
                schedule_id: sched.id,
                phone_number: res.phone_number,
                message_type: 'schedule_reminder',
                message_body: smsText,
                delivery_status: 'gateway_not_configured',
                created_at: new Date().toISOString()
            });
            const nextNotifId = state.notifications.length > 0 ? Math.max(...state.notifications.map(n => n.id)) + 1 : 1;
            state.notifications.unshift({
                id: nextNotifId,
                user_id: res.id,
                related_report_id: null,
                title: `SMS Collection Reminder (${bgyLabel})`,
                notification_message: smsText,
                is_read: false,
                created_timestamp: new Date().toISOString()
            });
            sentCount++;
        });

        save(state);
        return { sent: sentCount, skipped_duplicate: dupCount, skipped_unverified: unvCount };
    }

    function getSmsLogs(userId = null) {
        const state = load();
        const logs = (state.sms_logs || []).slice();
        if (userId) {
            return logs.filter(l => l.user_id === Number(userId));
        }
        return logs.map(l => ({
            ...l,
            user: state.users.find(u => u.id === l.user_id) || { full_name: 'Resident', barangay: 'Poblacion Proper' }
        }));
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

    function createUser({ full_name, email, username, phone_number, barangay, assigned_area, password, role }) {
        const state = load();
        const existsEmail = state.users.some(u => u.email.toLowerCase() === email.toLowerCase());
        if (existsEmail) return { error: 'Email address is already registered.' };
        const existsUser = state.users.some(u => u.username.toLowerCase() === username.toLowerCase());
        if (existsUser) return { error: 'Username is already taken.' };

        if (!isValidPhPhone(phone_number)) {
            return { error: 'Invalid Philippine mobile number. Accepted formats: 09XXXXXXXXX or +639XXXXXXXXX.' };
        }
        const normalizedPhone = normalizePhPhone(phone_number);
        const existsPhone = state.users.some(u => normalizePhPhone(u.phone_number) === normalizedPhone);
        if (existsPhone) {
            return { error: 'This Philippine mobile number is already registered to another account.' };
        }

        const nextId = state.users.length > 0 ? Math.max(...state.users.map(u => u.id)) + 1 : 1;
        const otpCode = String(Math.floor(100000 + Math.random() * 900000));
        const isPersonnel = role === 'personnel';
        const newUser = {
            id: nextId,
            full_name,
            email: email.toLowerCase(),
            username,
            password,
            role: role || 'resident',
            phone_number: normalizedPhone,
            barangay: barangay || assigned_area || 'Poblacion Ward 1',
            assigned_area: assigned_area || barangay || 'Poblacion Ward 1',
            is_phone_verified: isPersonnel,
            otp_code: isPersonnel ? null : otpCode,
            account_status: 'active',
            created_at: new Date().toISOString()
        };
        state.users.push(newUser);
        if (!isPersonnel) {
            const nextLogId = (state.sms_logs && state.sms_logs.length > 0) ? Math.max(...state.sms_logs.map(l => l.id)) + 1 : 1;
            state.sms_logs.unshift({
                id: nextLogId,
                user_id: nextId,
                schedule_id: null,
                phone_number: normalizedPhone,
                message_type: 'otp',
                message_body: `ECO TRACK / LINISLINK VERIFICATION: Your 6-digit OTP code is ${otpCode}. Valid for 10 minutes.`,
                delivery_status: 'gateway_not_configured',
                created_at: new Date().toISOString()
            });
        }
        save(state);
        return { user: newUser, otpCode };
    }

    function updateUserPhoneAndBarangay(userId, rawPhone, newBarangay) {
        const state = load();
        const u = state.users.find(item => item.id === Number(userId));
        if (!u) return { error: 'User not found.' };
        if (!isValidPhPhone(rawPhone)) {
            return { error: 'Invalid Philippine mobile number. Accepted formats: 09XXXXXXXXX or +639XXXXXXXXX.' };
        }
        const normalizedPhone = normalizePhPhone(rawPhone);
        const dup = state.users.some(other => other.id !== u.id && normalizePhPhone(other.phone_number) === normalizedPhone);
        if (dup) {
            return { error: 'This mobile phone number is already registered to another account.' };
        }

        const phoneChanged = (normalizedPhone !== u.phone_number);
        u.phone_number = normalizedPhone;
        if (newBarangay) u.barangay = newBarangay;

        if (phoneChanged || !u.is_phone_verified) {
            const otpCode = String(Math.floor(100000 + Math.random() * 900000));
            u.is_phone_verified = false;
            u.otp_code = otpCode;
            const nextLogId = (state.sms_logs && state.sms_logs.length > 0) ? Math.max(...state.sms_logs.map(l => l.id)) + 1 : 1;
            state.sms_logs.unshift({
                id: nextLogId,
                user_id: u.id,
                schedule_id: null,
                phone_number: normalizedPhone,
                message_type: 'otp',
                message_body: `ECO TRACK / LINISLINK VERIFICATION: Your 6-digit OTP code is ${otpCode}. Valid for 10 minutes.`,
                delivery_status: 'gateway_not_configured',
                created_at: new Date().toISOString()
            });
            save(state);
            return { user: u, requiresOtp: true, otpCode };
        }
        save(state);
        return { user: u, requiresOtp: false };
    }

    function verifyUserOtp(userId, enteredCode) {
        const state = load();
        const u = state.users.find(item => item.id === Number(userId));
        if (!u) return { error: 'User not found.' };
        if (!u.otp_code || String(enteredCode).trim() !== String(u.otp_code).trim()) {
            return { error: 'Invalid 6-digit OTP code entered. Please check the code and try again.' };
        }
        u.is_phone_verified = true;
        u.otp_code = null;
        save(state);
        return { user: u };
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
        dispatchScheduleSms,
        getSmsLogs,
        getAnnouncements,
        addAnnouncement,
        getNotificationsForUser,
        markNotificationsRead,
        getAllUsers,
        createUser,
        updateUserPhoneAndBarangay,
        verifyUserOtp,
        toggleUserStatus,
        getAuditHistory
    };
})();

/* ==========================================================================
   Leaflet GIS Mapping Engine (Client-Side)
   ========================================================================== */
const EcoGIS = (function () {
    const POBLACION_CENTER = [10.2445, 123.7980];
    const DEFAULT_START_POINT = [10.2445, 123.7980]; // Poblacion Ward 1 Barangay Hall
    const DEFAULT_ZOOM = 17;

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
                    '<strong>Barangay Poblacion Ward 1</strong><br>Designated Service Area, Minglanilla, Cebu',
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

                let actionBtn = '';
                if (options.role === 'personnel') {
                    actionBtn = `<a href="#/personnel/report/${r.id}" class="btn btn-sm btn-brand w-100 mt-2">Mark Cleaned / Collected</a>`;
                } else if (options.role === 'admin') {
                    actionBtn = `<a href="#/admin/report/${r.id}" class="btn btn-sm btn-outline-secondary w-100 mt-2">View Monitoring Details</a>`;
                } else {
                    actionBtn = `<a href="#/resident/report/${r.id}" class="btn btn-sm btn-outline-secondary w-100 mt-2">View Report Status</a>`;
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

        const isStandaloneAuth = ['/login', '/register', '/verify-otp'].includes(routePath);
        if (isStandaloneAuth) {
            if (sidebarEl) sidebarEl.style.display = 'none';
            if (topbarEl) topbarEl.style.display = 'none';
            return;
        }
        if (sidebarEl) sidebarEl.style.display = '';
        if (topbarEl) topbarEl.style.display = '';

        const isDash = ['/', '/admin/dashboard', '/personnel/dashboard', '/resident/dashboard'].includes(routePath);
        const isMap = ['/admin/map', '/personnel/map', '/map'].includes(routePath);
        const isReports = routePath.startsWith('/admin/report') || routePath.startsWith('/personnel/task') || routePath.startsWith('/personnel/report') || routePath.startsWith('/resident/report');
        const isSchedule = routePath === '/schedules';
        const isPersonnel = routePath === '/admin/users' || routePath === '/personnel';
        const isAnalytics = routePath === '/analytics' || routePath === '/admin/audit-log';
        const isAnnouncements = routePath === '/announcements' || routePath === '/about' || routePath === '/resident/notifications';
        const isSettings = routePath === '/settings';

        const dashHref = !user ? '#/' : (user.role === 'admin' ? '#/admin/dashboard' : (user.role === 'personnel' ? '#/personnel/dashboard' : '#/resident/dashboard'));

        let roleNavHtml = '';
        if (user && user.role === 'admin') {
            roleNavHtml = `
                <a href="#/admin/dashboard" class="linis-nav-link ${isDash ? 'active' : ''}"><i class="bi bi-house-door-fill"></i><span>Admin Dashboard</span></a>
                <a href="#/admin/map" class="linis-nav-link ${isMap ? 'active' : ''}"><i class="bi bi-geo-alt-fill"></i><span>GIS Monitoring Map</span></a>
                <a href="#/admin/reports" class="linis-nav-link ${isReports ? 'active' : ''}"><i class="bi bi-file-earmark-text-fill"></i><span>Waste Reports</span></a>
                <a href="#/schedules" class="linis-nav-link ${isSchedule ? 'active' : ''}"><i class="bi bi-calendar-event-fill"></i><span>Schedules &amp; SMS</span></a>
                <a href="#/admin/users" class="linis-nav-link ${isPersonnel ? 'active' : ''}"><i class="bi bi-people-fill"></i><span>Users &amp; Collectors</span></a>
                <a href="#/analytics" class="linis-nav-link ${isAnalytics ? 'active' : ''}"><i class="bi bi-bar-chart-fill"></i><span>Reports &amp; Analytics</span></a>
                <a href="#/announcements" class="linis-nav-link ${isAnnouncements ? 'active' : ''}"><i class="bi bi-megaphone-fill"></i><span>Announcements</span></a>
                <a href="#/settings" class="linis-nav-link ${isSettings ? 'active' : ''}"><i class="bi bi-gear-fill"></i><span>Settings</span></a>
            `;
        } else if (user && user.role === 'personnel') {
            roleNavHtml = `
                <a href="#/personnel/dashboard" class="linis-nav-link ${isDash ? 'active' : ''}"><i class="bi bi-house-door-fill"></i><span>Collector Dashboard</span></a>
                <a href="#/personnel/map" class="linis-nav-link ${isMap ? 'active' : ''}"><i class="bi bi-geo-alt-fill"></i><span>Assigned GIS Map</span></a>
                <a href="#/personnel/tasks" class="linis-nav-link ${isReports ? 'active' : ''}"><i class="bi bi-check2-square"></i><span>Assigned Tasks</span></a>
                <a href="#/schedules" class="linis-nav-link ${isSchedule ? 'active' : ''}"><i class="bi bi-calendar-event-fill"></i><span>Assigned Schedules</span></a>
                <a href="#/announcements" class="linis-nav-link ${isAnnouncements ? 'active' : ''}"><i class="bi bi-megaphone-fill"></i><span>Advisories</span></a>
                <a href="#/settings" class="linis-nav-link ${isSettings ? 'active' : ''}"><i class="bi bi-gear-fill"></i><span>Account Settings</span></a>
            `;
        } else if (user && user.role === 'resident') {
            roleNavHtml = `
                <a href="#/resident/dashboard" class="linis-nav-link ${isDash ? 'active' : ''}"><i class="bi bi-house-door-fill"></i><span>My Dashboard</span></a>
                <a href="#/resident/report/new" class="linis-nav-link ${routePath === '/resident/report/new' ? 'active' : ''}"><i class="bi bi-geo-alt-fill"></i><span>Pinpoint Full Bin</span></a>
                <a href="#/resident/reports" class="linis-nav-link ${isReports && routePath !== '/resident/report/new' ? 'active' : ''}"><i class="bi bi-file-earmark-text-fill"></i><span>My Reports</span></a>
                <a href="#/schedules" class="linis-nav-link ${isSchedule ? 'active' : ''}"><i class="bi bi-calendar-event-fill"></i><span>Collection Schedule</span></a>
                <a href="#/resident/notifications" class="linis-nav-link ${routePath === '/resident/notifications' ? 'active' : ''}"><i class="bi bi-bell-fill"></i><span>Notifications &amp; SMS</span></a>
                <a href="#/announcements" class="linis-nav-link ${routePath === '/announcements' ? 'active' : ''}"><i class="bi bi-megaphone-fill"></i><span>Segregation Guide</span></a>
                <a href="#/settings" class="linis-nav-link ${isSettings ? 'active' : ''}"><i class="bi bi-gear-fill"></i><span>Profile &amp; Phone</span></a>
            `;
        } else {
            roleNavHtml = `
                <a href="#/login" class="linis-nav-link"><i class="bi bi-box-arrow-in-right"></i><span>Sign In</span></a>
                <a href="#/register" class="linis-nav-link"><i class="bi bi-person-plus-fill"></i><span>Resident Sign Up</span></a>
            `;
        }

        if (sidebarEl) {
            sidebarEl.innerHTML = `
                <div>
                    <div class="linis-brand-box" style="background: #000000; padding: 1.15rem 1rem; border-bottom: 2px solid #16a34a;">
                        <a href="${dashHref}" class="linis-brand-link">
                            <img src="/images/linislink_logo.jpg" alt="LinisLink — Smarter, Cleaner, Greener" style="max-width: 178px; width: 100%; height: auto; object-fit: contain; display: block; margin: 0 auto;">
                        </a>
                    </div>

                    <nav class="linis-nav">
                        ${roleNavHtml}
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

                    <a href="${user ? '#/resident/report/new' : '#/login'}" class="btn btn-brand btn-sm rounded-pill px-3 py-2 d-inline-flex align-items-center gap-1 shadow-xs">
                        <i class="bi bi-geo-alt-fill"></i>
                        <span>Pinpoint Bin</span>
                    </a>

                    <a href="#/resident/notifications" class="linis-notif-btn" title="Notifications">
                        <i class="bi bi-bell-fill"></i>
                        <span class="linis-notif-badge">${unreadCount}</span>
                    </a>

                    ${user ? `
                    <div class="dropdown">
                        <a href="#" class="linis-avatar-btn dropdown-toggle" data-bs-toggle="dropdown" aria-expanded="false">
                            <span class="linis-avatar-circle">${escapeHtml(user.full_name[0])}</span>
                            <span class="d-none d-sm-inline">${escapeHtml(user.full_name.split(' ')[0])}</span>
                        </a>
                        <ul class="dropdown-menu dropdown-menu-end shadow-sm border">
                            <li><span class="dropdown-item-text small fw-bold text-dark">${escapeHtml(user.full_name)}</span></li>
                            <li><span class="dropdown-item-text text-muted small">${escapeHtml(user.role.toUpperCase())} &bull; ${escapeHtml(user.email)}</span></li>
                            <li><hr class="dropdown-divider"></li>
                            <li><a class="dropdown-item small" href="#/settings"><i class="bi bi-gear me-2"></i>Settings</a></li>
                            <li><a class="dropdown-item small" href="#/about"><i class="bi bi-journal-text me-2"></i>Project Guide &amp; Scope</a></li>
                            <li><a class="dropdown-item small text-danger" href="#" onclick="EcoApp.logout(); return false;"><i class="bi bi-box-arrow-right me-2"></i>Sign Out</a></li>
                        </ul>
                    </div>
                    ` : `
                    <a href="#/login" class="linis-avatar-btn">
                        <span class="linis-avatar-circle"><i class="bi bi-person-fill"></i></span>
                        <span class="d-none d-sm-inline">Sign In</span>
                    </a>
                    `}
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
        const user = EcoStore.getCurrentUser();
        const isAdmin = !user || user.role === 'admin';
        const isCollector = user && user.role === 'personnel';
        const schedules = EcoStore.getSchedules();
        const smsLogs = EcoStore.getSmsLogs(user && user.role === 'resident' ? user.id : null);

        mainEl.innerHTML = `
            <div class="row g-4">
                <div class="${isAdmin ? 'col-lg-8' : 'col-12'}">
                    <div class="linis-card p-4 mb-4">
                        <div class="d-flex flex-wrap justify-content-between align-items-center mb-3 pb-2 border-bottom gap-2">
                            <div>
                                <div class="eyebrow-badge mb-1">
                                    <i class="bi bi-calendar-check-fill"></i>
                                    <span>Barangay Collection Schedules &amp; SMS Reminders &bull; Minglanilla</span>
                                </div>
                                <h2 class="h4 fw-bold mb-1">Waste Collection Schedule Management</h2>
                                <p class="text-secondary small mb-0">
                                    Manage barangay schedules and dispatch automated SMS reminders to verified residents in each barangay.
                                </p>
                            </div>
                            <span class="badge-on-schedule">${schedules.length} Active Schedules</span>
                        </div>

                        <div class="table-responsive">
                            <table class="linis-schedule-table">
                                <thead>
                                    <tr>
                                        <th>Barangay &amp; Zone</th>
                                        <th>Waste Type</th>
                                        <th>Collection Date &amp; Time</th>
                                        <th>Assigned Collector</th>
                                        <th>Status</th>
                                        ${(isAdmin || isCollector) ? '<th class="text-end">Actions</th>' : ''}
                                    </tr>
                                </thead>
                                <tbody>
                                    ${schedules.map(s => `
                                        <tr>
                                            <td>
                                                <div class="fw-bold text-dark"><i class="bi bi-geo-alt-fill text-success me-1"></i>Barangay ${escapeHtml(s.barangay || s.area_name)}</div>
                                                <div class="small text-secondary">${escapeHtml(s.area_name)}</div>
                                            </td>
                                            <td><span class="badge bg-light text-dark border">${escapeHtml(s.waste_type)}</span></td>
                                            <td>
                                                <div class="fw-semibold">${escapeHtml(s.collection_day)}</div>
                                                <div class="small text-secondary">${escapeHtml(s.collection_time || '7:00 AM')}</div>
                                            </td>
                                            <td>
                                                <div class="small fw-semibold text-dark">${escapeHtml(s.assigned_personnel || 'Danilo Santos')}</div>
                                                <div class="small text-secondary">${escapeHtml(s.vehicle_unit || 'Truck MGL-01')}</div>
                                            </td>
                                            <td><span class="badge-on-schedule">${escapeHtml(s.status)}</span></td>
                                            ${(isAdmin || isCollector) ? `
                                            <td class="text-end">
                                                <div class="d-inline-flex flex-wrap gap-1 justify-content-end align-items-center">
                                                    <select class="form-select form-select-sm d-inline-block" style="width: 128px;" onchange="EcoApp.changeScheduleStatus(${s.id}, this.value)">
                                                        <option value="On Schedule" ${s.status === 'On Schedule' ? 'selected' : ''}>On Schedule</option>
                                                        <option value="In Progress" ${s.status === 'In Progress' ? 'selected' : ''}>In Progress</option>
                                                        <option value="Completed" ${s.status === 'Completed' ? 'selected' : ''}>Completed</option>
                                                        <option value="Delayed" ${s.status === 'Delayed' ? 'selected' : ''}>Delayed</option>
                                                    </select>
                                                    ${isAdmin ? `
                                                    <button type="button" class="btn btn-xs btn-brand" onclick="EcoApp.sendScheduleSms(${s.id})">
                                                        <i class="bi bi-chat-dots-fill me-1"></i>Send SMS
                                                    </button>
                                                    ` : ''}
                                                </div>
                                            </td>
                                            ` : ''}
                                        </tr>
                                    `).join('')}
                                </tbody>
                            </table>
                        </div>
                    </div>

                    <div class="linis-card p-4">
                        <div class="d-flex justify-content-between align-items-center mb-3 pb-2 border-bottom">
                            <div>
                                <h3 class="h6 fw-bold mb-0"><i class="bi bi-chat-left-text-fill text-success me-2"></i>SMS Waste Collection Notifications Log</h3>
                                <div class="small text-secondary">Sent only to verified Philippine mobile numbers &bull; Duplicate reminders prevented</div>
                            </div>
                            <span class="badge badge-status-pending">Gateway Not Configured (.env)</span>
                        </div>
                        <div class="vstack gap-2">
                            ${smsLogs.slice(0, 8).map(log => `
                                <div class="p-3 rounded-3 bg-light border small">
                                    <div class="d-flex justify-content-between align-items-center mb-1">
                                        <div>
                                            <strong class="text-dark">${escapeHtml(log.user ? log.user.full_name : 'Resident')}</strong>
                                            <span class="font-monospace text-secondary ms-1">(${escapeHtml(log.phone_number)})</span>
                                        </div>
                                        <span class="text-secondary" style="font-size: 0.72rem;">${formatRelativeAgo(log.created_at)}</span>
                                    </div>
                                    <div class="font-monospace text-dark p-2 bg-white rounded border">${escapeHtml(log.message_body)}</div>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                </div>

                ${isAdmin ? `
                <div class="col-lg-4">
                    <div class="linis-card p-4">
                        <h3 class="h6 fw-bold mb-2 pb-2 border-bottom">
                            <i class="bi bi-plus-circle-fill text-success me-1"></i>Create Schedule &amp; Send SMS
                        </h3>
                        <form id="addScheduleForm">
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Target Barangay</label>
                                <select id="sch_bgy" class="form-select form-select-sm">
                                    ${MINGLANILLA_BARANGAYS.map(b => `<option value="${escapeHtml(b)}">Barangay ${escapeHtml(b)}</option>`).join('')}
                                </select>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Specific Zone / Street Description (Ward 1)</label>
                                <input type="text" id="sch_area" class="form-control form-control-sm" placeholder="e.g. Caballero St. / Public Market Perimeter" required>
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
                            <div class="row g-2 mb-3">
                                <div class="col-7">
                                    <label class="form-label small fw-bold">Collection Date</label>
                                    <input type="text" id="sch_day" class="form-control form-control-sm" placeholder="e.g. November 30, 2026" required>
                                </div>
                                <div class="col-5">
                                    <label class="form-label small fw-bold">Time</label>
                                    <input type="text" id="sch_time" class="form-control form-control-sm" value="7:00 AM" required>
                                </div>
                            </div>
                            <div class="row g-2 mb-3">
                                <div class="col-6">
                                    <label class="form-label small fw-bold">Collector</label>
                                    <input type="text" id="sch_person" class="form-control form-control-sm" value="Danilo Santos">
                                </div>
                                <div class="col-6">
                                    <label class="form-label small fw-bold">Vehicle</label>
                                    <input type="text" id="sch_vehicle" class="form-control form-control-sm" value="Truck MGL-01">
                                </div>
                            </div>
                            <div class="form-check mb-3 p-2 ps-4 rounded bg-light border">
                                <input class="form-check-input ms-0 me-2" type="checkbox" id="sch_auto_sms" checked>
                                <label class="form-check-label small fw-semibold text-dark" for="sch_auto_sms">
                                    Automatically send SMS reminder to verified residents in this barangay
                                </label>
                            </div>
                            <button type="submit" class="btn btn-brand w-100">
                                <i class="bi bi-calendar-plus me-1"></i>Publish Schedule
                            </button>
                        </form>
                    </div>
                </div>
                ` : ''}
            </div>
        `;

        const formEl = document.getElementById('addScheduleForm');
        if (formEl) {
            formEl.addEventListener('submit', function (e) {
                e.preventDefault();
                const bgy = document.getElementById('sch_bgy').value;
                const created = EcoStore.addSchedule({
                    barangay: bgy,
                    area_name: document.getElementById('sch_area').value.trim(),
                    waste_type: document.getElementById('sch_type').value,
                    collection_day: document.getElementById('sch_day').value.trim(),
                    collection_time: document.getElementById('sch_time').value.trim(),
                    assigned_personnel: document.getElementById('sch_person').value.trim(),
                    vehicle_unit: document.getElementById('sch_vehicle').value.trim()
                });
                if (document.getElementById('sch_auto_sms').checked) {
                    const res = EcoStore.dispatchScheduleSms(created.id);
                    flash(`Schedule published for Barangay ${bgy}! ${res.sent} verified resident(s) queued in SMS Reminder Log.`, 'warning');
                } else {
                    flash('New collection schedule published!', 'success');
                }
                renderCurrentRoute();
            });
        }
    }

    function sendScheduleSms(scheduleId) {
        const res = EcoStore.dispatchScheduleSms(scheduleId);
        if (res.sent > 0) {
            flash(`Queued ${res.sent} SMS collection reminder(s) for verified residents (Gateway Not Configured in .env).`, 'warning');
        } else if (res.skipped_duplicate > 0) {
            flash(`Duplicate prevention: All ${res.skipped_duplicate} verified resident(s) in this barangay already received this schedule reminder.`, 'info');
        } else {
            flash('No verified residents found for this barangay.', 'warning');
        }
        renderCurrentRoute();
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
       Settings, Account Profile, Standalone Login, Register & OTP Views
       ---------------------------------------------------------------------- */
    function viewSettings(mainEl) {
        const user = EcoStore.getCurrentUser();
        if (!user) {
            navigate('#/login');
            return;
        }
        const smsLogs = EcoStore.getSmsLogs(user.id);
        mainEl.innerHTML = `
            <div class="row g-4">
                <div class="col-lg-5">
                    <div class="linis-card p-4 mb-4">
                        <h2 class="h5 fw-bold mb-3 pb-2 border-bottom"><i class="bi bi-person-badge-fill text-success me-2"></i>Account Profile &amp; Mobile Verification</h2>
                        <div class="d-flex align-items-center gap-3 mb-3">
                            <div class="linis-avatar-circle" style="width: 52px; height: 52px; font-size: 1.25rem;">
                                ${escapeHtml(user.full_name[0])}
                            </div>
                            <div>
                                <div class="fw-bold text-dark fs-5">${escapeHtml(user.full_name)}</div>
                                <div class="small text-secondary">@${escapeHtml(user.username)} &bull; <span class="badge-on-schedule">${escapeHtml(user.role === 'personnel' ? 'Garbage Collector' : user.role)}</span></div>
                            </div>
                        </div>
                        <div class="p-3 rounded-3 bg-light border small mb-3">
                            <div class="mb-2"><strong>Email Address:</strong> ${escapeHtml(user.email)}</div>
                            <div class="mb-2"><strong>Registered Barangay:</strong> Barangay ${escapeHtml(user.barangay || 'Poblacion Ward 1')}</div>
                            <div class="mb-2 d-flex justify-content-between align-items-center">
                                <span><strong>Mobile Number:</strong> <span class="font-monospace">${escapeHtml(user.phone_number || 'Not set')}</span></span>
                                ${user.is_phone_verified
                                    ? '<span class="badge-on-schedule"><i class="bi bi-patch-check-fill me-1"></i>Verified</span>'
                                    : '<a href="#/verify-otp" class="badge badge-status-pending text-decoration-none">Verify OTP</a>'
                                }
                            </div>
                        </div>

                        <h3 class="h6 fw-bold mb-2 pt-2 border-top">Update Mobile Number &amp; Barangay</h3>
                        <p class="small text-secondary mb-3">
                            Accepted formats: <code>09XXXXXXXXX</code> or <code>+639XXXXXXXXX</code>. Updating your number requires SMS OTP verification.
                        </p>
                        <form id="updatePhoneForm">
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Philippine Mobile Number</label>
                                <input type="text" id="set_phone" class="form-control form-control-sm" value="${escapeHtml(user.phone_number || '')}" placeholder="09171234567 or +639171234567" required>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Registered Barangay</label>
                                <select id="set_bgy" class="form-select form-select-sm">
                                    ${MINGLANILLA_BARANGAYS.map(b => `<option value="${escapeHtml(b)}" ${user.barangay === b ? 'selected' : ''}>Barangay ${escapeHtml(b)}</option>`).join('')}
                                </select>
                            </div>
                            <button type="submit" class="btn btn-brand btn-sm w-100 py-2">
                                <i class="bi bi-shield-check me-1"></i>Save &amp; Verify Mobile Number
                            </button>
                        </form>

                        <div class="mt-3 pt-3 border-top">
                            <button type="button" class="btn btn-sm btn-outline-danger w-100" onclick="EcoApp.logout()">
                                <i class="bi bi-box-arrow-right me-1"></i>Sign Out of Account
                            </button>
                        </div>
                    </div>
                </div>

                <div class="col-lg-7">
                    <div class="linis-card p-4">
                        <div class="d-flex justify-content-between align-items-center mb-3 pb-2 border-bottom">
                            <div>
                                <h2 class="h6 fw-bold mb-0"><i class="bi bi-chat-square-text-fill text-success me-2"></i>Your SMS OTP &amp; Collection Reminder History</h2>
                                <div class="small text-secondary">Recent SMS verification codes and waste collection schedule reminders</div>
                            </div>
                            <span class="badge badge-status-pending">Gateway Not Configured (.env)</span>
                        </div>
                        <div class="vstack gap-2">
                            ${smsLogs.map(log => `
                                <div class="p-3 rounded-3 bg-light border small">
                                    <div class="d-flex justify-content-between align-items-center mb-1">
                                        <span class="fw-bold text-dark text-uppercase" style="font-size: 0.72rem;">
                                            ${log.message_type === 'otp' ? 'SMS OTP Verification' : 'Collection Schedule Reminder'} &bull; <span class="font-monospace">${escapeHtml(log.phone_number)}</span>
                                        </span>
                                        <span class="text-secondary" style="font-size: 0.72rem;">${formatRelativeAgo(log.created_at)}</span>
                                    </div>
                                    <div class="font-monospace text-dark p-2 bg-white rounded border">${escapeHtml(log.message_body)}</div>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                </div>
            </div>
        `;

        document.getElementById('updatePhoneForm').addEventListener('submit', function (e) {
            e.preventDefault();
            const rawPhone = document.getElementById('set_phone').value.trim();
            const newBgy = document.getElementById('set_bgy').value;
            const res = EcoStore.updateUserPhoneAndBarangay(user.id, rawPhone, newBgy);
            if (res.error) {
                flash(res.error, 'danger');
                renderFlashMessages();
                return;
            }
            if (res.requiresOtp) {
                flash(`SMS Gateway Notice: No SMS_API_KEY configured in .env. Use verification OTP code: ${res.otpCode}`, 'warning');
                navigate('#/verify-otp');
            } else {
                flash('Account settings updated!', 'success');
                renderCurrentRoute();
            }
        });
    }

    function viewLogin(mainEl) {
        mainEl.innerHTML = `
            <div class="d-flex align-items-center justify-content-center py-4" style="min-height: 82vh;">
                <div class="linis-card overflow-hidden shadow-lg" style="max-width: 460px; width: 100%; border-radius: 1.35rem;">
                    <div style="background: #000000; padding: 1.5rem; text-align: center; border-bottom: 2px solid #16a34a;">
                        <img src="/images/linislink_logo.jpg" alt="LinisLink — Smarter, Cleaner, Greener" style="max-width: 190px; width: 100%; height: auto; object-fit: contain;">
                    </div>
                    <div class="p-4 p-md-5">
                        <div class="text-center mb-4">
                            <h1 class="h4 fw-bold mb-1">Sign In to Your Account</h1>
                            <p class="text-secondary small mb-0">Minglanilla, Cebu Waste Collection &amp; GIS Monitoring</p>
                        </div>

                        <form id="loginForm" novalidate>
                            <div class="mb-3">
                                <label class="form-label small fw-bold" for="login_id">Email or Username</label>
                                <input type="text" class="form-control" id="login_id" placeholder="Enter your email or username" required>
                            </div>
                            <div class="mb-4">
                                <label class="form-label small fw-bold" for="password">Password</label>
                                <input type="password" class="form-control" id="password" placeholder="••••••••" required>
                            </div>
                            <button type="submit" class="btn btn-brand w-100 py-2 fw-bold">Sign In</button>
                        </form>

                        <div class="text-center mt-4 pt-3 border-top small text-secondary">
                            Don't have a resident account yet?
                            <a href="#/register" class="fw-bold text-success text-decoration-none ms-1">Sign Up Here</a>
                        </div>
                    </div>
                </div>
            </div>
        `;

        document.getElementById('loginForm').addEventListener('submit', function (e) {
            e.preventDefault();
            const loginId = document.getElementById('login_id').value.trim().toLowerCase();
            const pass = document.getElementById('password').value;
            const users = EcoStore.getAllUsers();
            const found = users.find(u => (u.email.toLowerCase() === loginId || u.username.toLowerCase() === loginId) && u.password === pass);
            if (!found) {
                flash('Invalid email/username or password.', 'danger');
                renderFlashMessages();
                return;
            }
            EcoStore.setCurrentUser(found.id);
            if (found.role === 'resident' && !found.is_phone_verified) {
                navigate('#/verify-otp');
                return;
            }
            flash(`Welcome back, ${found.full_name}!`, 'success');
            if (found.role === 'admin') navigate('#/admin/dashboard');
            else if (found.role === 'personnel') navigate('#/personnel/dashboard');
            else navigate('#/resident/dashboard');
        });
    }

    function viewRegister(mainEl) {
        mainEl.innerHTML = `
            <div class="d-flex align-items-center justify-content-center py-3" style="min-height: 85vh;">
                <div class="linis-card overflow-hidden shadow-lg" style="max-width: 500px; width: 100%; border-radius: 1.35rem;">
                    <div style="background: #000000; padding: 1.4rem; text-align: center; border-bottom: 2px solid #16a34a;">
                        <img src="/images/linislink_logo.jpg" alt="LinisLink — Smarter, Cleaner, Greener" style="max-width: 180px; width: 100%; height: auto; object-fit: contain;">
                    </div>
                    <div class="p-4 p-md-5">
                        <div class="text-center mb-4">
                            <h1 class="h4 fw-bold mb-1">Create Resident Account</h1>
                            <p class="text-secondary small mb-0">Register your Barangay &amp; Philippine mobile number for SMS collection alerts</p>
                        </div>

                        <form id="registerForm">
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Full Name</label>
                                <input type="text" class="form-control" id="reg_name" placeholder="e.g. Juan Dela Cruz" required>
                            </div>
                            <div class="row g-2 mb-3">
                                <div class="col-md-6">
                                    <label class="form-label small fw-bold">Email Address</label>
                                    <input type="email" class="form-control" id="reg_email" placeholder="juan@example.com" required>
                                </div>
                                <div class="col-md-6">
                                    <label class="form-label small fw-bold">Username</label>
                                    <input type="text" class="form-control" id="reg_username" placeholder="juandc" required>
                                </div>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Registered Barangay in Minglanilla</label>
                                <select id="reg_bgy" class="form-select">
                                    ${MINGLANILLA_BARANGAYS.map(b => `<option value="${escapeHtml(b)}">Barangay ${escapeHtml(b)}</option>`).join('')}
                                </select>
                            </div>
                            <div class="mb-3">
                                <label class="form-label small fw-bold">Philippine Mobile Number <span class="text-danger">*</span></label>
                                <input type="text" class="form-control" id="reg_phone" placeholder="09171234567 or +639171234567" required>
                                <div class="form-text" style="font-size: 0.74rem;">Accepted formats: <code>09XXXXXXXXX</code> or <code>+639XXXXXXXXX</code></div>
                            </div>
                            <div class="row g-2 mb-4">
                                <div class="col-md-6">
                                    <label class="form-label small fw-bold">Password</label>
                                    <input type="password" class="form-control" id="reg_pass" placeholder="Min. 6 characters" required>
                                </div>
                                <div class="col-md-6">
                                    <label class="form-label small fw-bold">Confirm Password</label>
                                    <input type="password" class="form-control" id="reg_confirm" placeholder="Repeat password" required>
                                </div>
                            </div>
                            <button type="submit" class="btn btn-brand w-100 py-2 fw-bold">Create Account &amp; Verify via OTP</button>
                        </form>

                        <div class="text-center mt-4 pt-3 border-top small text-secondary">
                            Already have an account?
                            <a href="#/login" class="fw-bold text-success text-decoration-none ms-1">Sign In Here</a>
                        </div>
                    </div>
                </div>
            </div>
        `;

        document.getElementById('registerForm').addEventListener('submit', function (e) {
            e.preventDefault();
            const full_name = document.getElementById('reg_name').value.trim();
            const email = document.getElementById('reg_email').value.trim();
            const username = document.getElementById('reg_username').value.trim();
            const barangay = document.getElementById('reg_bgy').value;
            const phone_number = document.getElementById('reg_phone').value.trim();
            const password = document.getElementById('reg_pass').value;
            const confirm = document.getElementById('reg_confirm').value;

            if (password !== confirm) {
                flash('Passwords must match.', 'danger');
                renderFlashMessages();
                return;
            }
            const res = EcoStore.createUser({ full_name, email, username, phone_number, barangay, password, role: 'resident' });
            if (res.error) {
                flash(res.error, 'danger');
                renderFlashMessages();
                return;
            }
            EcoStore.setCurrentUser(res.user.id);
            flash(`SMS Gateway Notice: No SMS_API_KEY configured in .env. Use verification OTP code: ${res.otpCode}`, 'warning');
            navigate('#/verify-otp');
        });
    }

    function viewVerifyOtp(mainEl) {
        const user = EcoStore.getCurrentUser();
        if (!user) {
            navigate('#/login');
            return;
        }
        mainEl.innerHTML = `
            <div class="d-flex align-items-center justify-content-center py-4" style="min-height: 82vh;">
                <div class="linis-card overflow-hidden shadow-lg" style="max-width: 460px; width: 100%; border-radius: 1.35rem;">
                    <div style="background: #000000; padding: 1.4rem; text-align: center; border-bottom: 2px solid #16a34a;">
                        <img src="/images/linislink_logo.jpg" alt="LinisLink — Smarter, Cleaner, Greener" style="max-width: 180px; width: 100%; height: auto; object-fit: contain;">
                    </div>
                    <div class="p-4 p-md-5">
                        <div class="text-center mb-3">
                            <h1 class="h4 fw-bold mb-1">Verify Mobile Number</h1>
                            <p class="text-secondary small mb-0">
                                Enter the 6-digit OTP verification code for <strong class="text-dark font-monospace">${escapeHtml(user.phone_number)}</strong>
                            </p>
                            <span class="badge bg-light text-dark border mt-2">Barangay ${escapeHtml(user.barangay)}</span>
                        </div>

                        ${user.otp_code ? `
                        <div class="p-3 rounded-3 mb-3 border" style="background: #fffbeb; border-color: #fde68a !important;">
                            <div class="small fw-bold text-dark mb-1"><i class="bi bi-exclamation-triangle-fill text-warning me-1"></i>SMS Gateway Not Configured</div>
                            <div class="small text-secondary mb-2">No carrier SMS was sent because <code>SMS_API_KEY</code> is not set in environment variables.</div>
                            <div class="p-2 rounded bg-white border text-center">
                                <span class="small text-secondary">Verification OTP Code:</span>
                                <span class="fw-bold font-monospace fs-5 text-success ms-1">${escapeHtml(user.otp_code)}</span>
                            </div>
                        </div>
                        ` : ''}

                        <form id="otpForm">
                            <div class="mb-4">
                                <label class="form-label small fw-bold text-center d-block">6-Digit OTP Verification Code</label>
                                <input type="text" id="otp_input" class="form-control form-control-lg text-center font-monospace fw-bold" maxlength="6" placeholder="000000" style="letter-spacing: 0.45em; font-size: 1.35rem;" required>
                            </div>
                            <button type="submit" class="btn btn-brand w-100 py-2 fw-bold">Verify Phone Number</button>
                        </form>
                    </div>
                </div>
            </div>
        `;

        document.getElementById('otpForm').addEventListener('submit', function (e) {
            e.preventDefault();
            const code = document.getElementById('otp_input').value.trim();
            const res = EcoStore.verifyUserOtp(user.id, code);
            if (res.error) {
                flash(res.error, 'danger');
                renderFlashMessages();
                return;
            }
            flash(`Mobile number ${user.phone_number} verified! You will now receive SMS waste collection reminders for Barangay ${user.barangay}.`, 'success');
            navigate('#/resident/dashboard');
        });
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
                                <h2 class="h4 fw-bold mb-1">LinisLink Shared GIS Map</h2>
                                <p class="text-secondary small mb-0">
                                    Inspect pinpointed bins on the Barangay Poblacion Ward 1 GIS map and update collection status directly.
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
        } else if (routePath === '/login') {
            viewLogin(mainEl);
        } else if (routePath === '/register') {
            viewRegister(mainEl);
        } else if (routePath === '/verify-otp') {
            viewVerifyOtp(mainEl);
        } else if (routePath === '/settings') {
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
        sendScheduleSms,
        loadSampleData,
        clearAllReports
    };
})();

document.addEventListener('DOMContentLoaded', function () {
    EcoApp.init();
});
