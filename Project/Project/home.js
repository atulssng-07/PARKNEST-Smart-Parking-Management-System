// ═══════════════════════════════════════════════════════════
//  ParkNest  —  home.js
//  Polls Flask server every 2 s for live slot data.
//  All bookings, releases, and bill calculations go through
//  the REST API at http://localhost:5000
// ═══════════════════════════════════════════════════════════

const API = 'http://localhost:5000/api';
const POLL_INTERVAL = 2000;   // ms

let parkingData   = { total: 0, free: 0, occupied: 0, slots: [] };
let currentFilter = 'all';
let userBookings  = [];        // local cache for history display
let pollTimer     = null;

// ─────────────────────────────────────────────────────────────
//  BOOT
// ─────────────────────────────────────────────────────────────
window.addEventListener('load', function () {
    if (sessionStorage.getItem('loggedIn') !== 'true') {
        window.location.href = 'login.html';
        return;
    }

    // Show username in header
    const uname = sessionStorage.getItem('username') || 'User';
    document.querySelectorAll('.user-name-display').forEach(el => el.textContent = uname);
    document.querySelectorAll('.user-avatar').forEach(el => el.textContent = uname[0].toUpperCase());

    fetchStatus();                          // immediate first poll
    pollTimer = setInterval(fetchStatus, POLL_INTERVAL);
});

// ─────────────────────────────────────────────────────────────
//  FETCH LIVE STATUS FROM FLASK
// ─────────────────────────────────────────────────────────────
async function fetchStatus() {
    try {
        const res  = await fetch(`${API}/status`);
        const data = await res.json();

        if (data.success) {
            parkingData = data;
            updateConnectionStatus(true, data.detector_running);
            updateStats();
            updateDisplay();
        }
    } catch (err) {
        updateConnectionStatus(false, false);
    }
}

// ─────────────────────────────────────────────────────────────
//  CONNECTION STATUS BADGE
// ─────────────────────────────────────────────────────────────
function updateConnectionStatus(connected, detectorRunning) {
    const el = document.getElementById('connectionStatus');
    if (connected && detectorRunning) {
        el.innerHTML = '<div class="status-dot"></div><span>Live Detection</span>';
        el.className = 'connection-status connected';
    } else if (connected) {
        el.innerHTML = '<div class="status-dot"></div><span>Server Connected</span>';
        el.className = 'connection-status connected';
    } else {
        el.innerHTML = '<div class="status-dot"></div><span>Server Offline</span>';
        el.className = 'connection-status disconnected';
    }
}

// ─────────────────────────────────────────────────────────────
//  STATS COUNTERS
// ─────────────────────────────────────────────────────────────
function updateStats() {
    document.getElementById('totalSlots').textContent    = parkingData.total    ?? 0;
    document.getElementById('availableSlots').textContent = parkingData.free    ?? 0;
    document.getElementById('occupiedSlots').textContent  = parkingData.occupied ?? 0;
}

// ─────────────────────────────────────────────────────────────
//  SLOT GRID
// ─────────────────────────────────────────────────────────────
function updateDisplay() {
    const grid = document.getElementById('slotsGrid');
    grid.innerHTML = '';

    let slots = parkingData.slots || [];

    if (currentFilter === 'available') slots = slots.filter(s => s.status === 'free');
    if (currentFilter === 'occupied')  slots = slots.filter(s => s.status === 'occupied');

    if (slots.length === 0) {
        grid.innerHTML = `<div style="grid-column:1/-1;text-align:center;color:#999;padding:40px;font-size:15px;">
            No slots to display</div>`;
        return;
    }

    slots.forEach(slot => {
        const div = document.createElement('div');
        div.className = `slot ${slot.status}`;

        const bookedLabel = slot.booked_by
            ? `<div class="slot-vehicle">${slot.booked_by}</div>` : '';

        div.innerHTML = `
            <div class="slot-number">${slot.slot_id}</div>
            <div class="slot-status">${slot.status.toUpperCase()}</div>
            ${bookedLabel}
        `;
        div.onclick = () => onSlotClick(slot);
        grid.appendChild(div);
    });

    updateSlotDropdown();
}

// ─────────────────────────────────────────────────────────────
//  SLOT CLICK
// ─────────────────────────────────────────────────────────────
function onSlotClick(slot) {
    if (slot.status === 'free') {
        document.getElementById('slotSelect').value = slot.slot_id;
        openBookingModal();
    } else {
        const info = slot.booked_by
            ? `Booked by vehicle: ${slot.booked_by}`
            : 'This slot is currently occupied.';
        showToast(`Slot ${slot.slot_id} is occupied. ${info}`, 'error');
    }
}

// ─────────────────────────────────────────────────────────────
//  SLOT DROPDOWN IN BOOKING MODAL
// ─────────────────────────────────────────────────────────────
function updateSlotDropdown() {
    const sel   = document.getElementById('slotSelect');
    const free  = (parkingData.slots || []).filter(s => s.status === 'free');
    sel.innerHTML = free.length
        ? free.map(s => `<option value="${s.slot_id}">Slot ${s.slot_id}</option>`).join('')
        : '<option value="">No slots available</option>';
}

// ─────────────────────────────────────────────────────────────
//  FILTER TOGGLE
// ─────────────────────────────────────────────────────────────
function showAllSlots()       { currentFilter = 'all';       updateActiveToggle(0); updateDisplay(); }
function showAvailableOnly()  { currentFilter = 'available'; updateActiveToggle(1); updateDisplay(); }
function showOccupiedOnly()   { currentFilter = 'occupied';  updateActiveToggle(2); updateDisplay(); }

function updateActiveToggle(idx) {
    document.querySelectorAll('.toggle-btn').forEach((b, i) =>
        b.classList.toggle('active', i === idx));
}

// ─────────────────────────────────────────────────────────────
//  MODALS
// ─────────────────────────────────────────────────────────────
function openBookingModal() {
    if (!parkingData.free) { showToast('No slots available right now!', 'error'); return; }
    updateSlotDropdown();
    openModal('bookingModal');
}

function openBillModal()     { openModal('billModal'); }
function showProfile()       {
    document.getElementById('totalBookings').textContent = userBookings.length;
    openModal('profileModal');
}

function openModal(id)  { document.getElementById(id).classList.add('show'); }
function closeModal(id) {
    document.getElementById(id).classList.remove('show');
    if (id === 'bookingModal') {
        document.getElementById('vehicleNumber').value = '';
        document.getElementById('duration').value      = '1';
    }
    if (id === 'billModal') {
        document.getElementById('billHours').value     = '1';
        document.getElementById('billResult').style.display = 'none';
    }
    if (id === 'releaseModal') {
        document.getElementById('releaseBookingId').value = '';
    }
}

// ─────────────────────────────────────────────────────────────
//  CONFIRM BOOKING  →  POST /api/book
// ─────────────────────────────────────────────────────────────
async function confirmBooking() {
    const slot_id     = parseInt(document.getElementById('slotSelect').value);
    const vehicle_no  = document.getElementById('vehicleNumber').value.trim().toUpperCase();
    const duration_hrs = parseInt(document.getElementById('duration').value);
    const user_name   = sessionStorage.getItem('username') || 'User';

    if (!vehicle_no)         { showToast('Please enter vehicle number', 'error'); return; }
    if (!duration_hrs || duration_hrs < 1) { showToast('Enter valid duration', 'error'); return; }
    if (!slot_id)            { showToast('Please select a slot', 'error'); return; }

    try {
        const res  = await fetch(`${API}/book`, {
            method : 'POST',
            headers: { 'Content-Type': 'application/json' },
            body   : JSON.stringify({ slot_id, vehicle_no, duration_hrs, user_name })
        });
        const data = await res.json();

        if (data.success) {
            userBookings.push(data.booking);
            closeModal('bookingModal');
            showToast(`✅ Slot ${slot_id} booked! ID: ${data.booking.booking_id} | ₹${data.booking.amount}`, 'success');
            showBookingTicket(data.booking);
            fetchStatus();
        } else {
            showToast(`❌ ${data.message}`, 'error');
        }
    } catch {
        showToast('Server unreachable. Is server.py running?', 'error');
    }
}

// ─────────────────────────────────────────────────────────────
//  BOOKING TICKET POPUP
// ─────────────────────────────────────────────────────────────
function showBookingTicket(b) {
    document.getElementById('ticketSlot').textContent    = `Slot ${b.slot_id}`;
    document.getElementById('ticketId').textContent      = b.booking_id;
    document.getElementById('ticketVehicle').textContent = b.vehicle_no;
    document.getElementById('ticketDuration').textContent = `${b.duration_hrs} hour(s)`;
    document.getElementById('ticketAmount').textContent  = `₹${b.amount}`;
    document.getElementById('ticketTime').textContent    = b.booked_at;
    openModal('ticketModal');
}

// ─────────────────────────────────────────────────────────────
//  BILL CALCULATION  →  GET /api/bill
// ─────────────────────────────────────────────────────────────
async function calculateBill() {
    const hours = parseInt(document.getElementById('billHours').value);
    if (!hours || hours < 1) { showToast('Enter valid hours', 'error'); return; }

    try {
        const res  = await fetch(`${API}/bill?hours=${hours}`);
        const data = await res.json();
        if (data.success) {
            document.getElementById('totalAmount').textContent = `₹${data.total}`;
            document.getElementById('billResult').style.display = 'block';
        }
    } catch {
        // Fallback calculation
        document.getElementById('totalAmount').textContent = `₹${hours * 50}`;
        document.getElementById('billResult').style.display = 'block';
    }
}

// ─────────────────────────────────────────────────────────────
//  BOOKING HISTORY  →  GET /api/bookings
// ─────────────────────────────────────────────────────────────
async function showBookings() {
    try {
        const vehicle = '';   // show all for this user session
        const res     = await fetch(`${API}/bookings`);
        const data    = await res.json();

        if (data.success) {
            userBookings = data.bookings;
            renderBookingHistory(data.bookings);
            openModal('historyModal');
        }
    } catch {
        // Show local cache if server unreachable
        renderBookingHistory(userBookings);
        openModal('historyModal');
    }
}

function renderBookingHistory(list) {
    const el = document.getElementById('bookingHistoryList');
    if (!list || list.length === 0) {
        el.innerHTML = `<div style="text-align:center;color:#999;padding:30px;">
            No bookings yet. Book a slot to get started!</div>`;
        return;
    }
    el.innerHTML = list.map(b => `
        <div class="history-item ${b.status}">
            <div class="history-header">
                <span class="history-slot">Slot ${b.slot_id}</span>
                <span class="history-id">ID: ${b.booking_id}</span>
                <span class="history-badge ${b.status}">${b.status.toUpperCase()}</span>
            </div>
            <div class="history-details">
                <span>🚗 ${b.vehicle_no}</span>
                <span>⏱ ${b.duration_hrs}h</span>
                <span>💰 ₹${b.amount}</span>
                <span>📅 ${b.booked_at}</span>
            </div>
            ${b.status === 'active'
                ? `<button class="release-btn" onclick="quickRelease('${b.booking_id}')">
                       Release Slot</button>` : ''}
        </div>
    `).join('');
}

// ─────────────────────────────────────────────────────────────
//  RELEASE SLOT  →  POST /api/release
// ─────────────────────────────────────────────────────────────
function openReleaseModal()  { openModal('releaseModal'); }

async function confirmRelease() {
    const booking_id = document.getElementById('releaseBookingId').value.trim().toUpperCase();
    if (!booking_id) { showToast('Enter booking ID', 'error'); return; }
    await releaseBooking(booking_id);
    closeModal('releaseModal');
}

async function quickRelease(booking_id) {
    await releaseBooking(booking_id);
    closeModal('historyModal');
}

async function releaseBooking(booking_id) {
    try {
        const res  = await fetch(`${API}/release`, {
            method : 'POST',
            headers: { 'Content-Type': 'application/json' },
            body   : JSON.stringify({ booking_id })
        });
        const data = await res.json();
        if (data.success) {
            showToast(`✅ Slot ${data.booking.slot_id} released successfully!`, 'success');
            fetchStatus();
        } else {
            showToast(`❌ ${data.message}`, 'error');
        }
    } catch {
        showToast('Server unreachable.', 'error');
    }
}

// ─────────────────────────────────────────────────────────────
//  TOAST NOTIFICATION
// ─────────────────────────────────────────────────────────────
function showToast(msg, type = 'success') {
    let toast = document.getElementById('toastEl');
    if (!toast) {
        toast = document.createElement('div');
        toast.id = 'toastEl';
        document.body.appendChild(toast);
    }
    toast.textContent = msg;
    toast.className   = `toast toast-${type} show`;
    clearTimeout(toast._t);
    toast._t = setTimeout(() => toast.classList.remove('show'), 4000);
}

// ─────────────────────────────────────────────────────────────
//  LOGOUT
// ─────────────────────────────────────────────────────────────
function logout() {
    if (confirm('Are you sure you want to logout?')) {
        clearInterval(pollTimer);
        sessionStorage.removeItem('loggedIn');
        sessionStorage.removeItem('username');
        window.location.href = 'login.html';
    }
}

// ─────────────────────────────────────────────────────────────
//  CLOSE MODAL ON OUTSIDE CLICK
// ─────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.modal').forEach(modal => {
        modal.addEventListener('click', e => {
            if (e.target === modal) modal.classList.remove('show');
        });
    });
});