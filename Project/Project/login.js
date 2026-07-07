// Login Script for ParkNest Portal

// Demo credentials
const VALID_USERNAME = 'user';
const VALID_PASSWORD = '12345';

// Check if user is already logged in
window.addEventListener('load', function() {
    const isLoggedIn = sessionStorage.getItem('loggedIn');
    if (isLoggedIn === 'true') {
        window.location.href = 'home.html';
    }
});

// Handle form submission
document.getElementById('loginForm').addEventListener('submit', function(event) {
    event.preventDefault(); // Prevent default form submission

    const username = document.getElementById('username').value.trim();
    const password = document.getElementById('password').value;
    const messageEl = document.getElementById('message');

    // Clear previous messages
    messageEl.textContent = '';
    messageEl.className = 'message';

    // Validate credentials
    if (username === VALID_USERNAME && password === VALID_PASSWORD) {
        // Success
        messageEl.textContent = '✓ Login successful! Redirecting...';
        messageEl.classList.add('success');

        // Store login state in sessionStorage
        sessionStorage.setItem('loggedIn', 'true');
        sessionStorage.setItem('username', username);

        // Redirect to home page after short delay
        setTimeout(function() {
            window.location.href = 'home.html';
        }, 1000);
    } else {
        // Error
        messageEl.textContent = '✗ Invalid username or password. Please try again.';
        messageEl.classList.add('error');

        // Shake animation for error
        const loginCard = document.querySelector('.login-card');
        loginCard.style.animation = 'shake 0.5s';
        setTimeout(() => {
            loginCard.style.animation = 'slideIn 0.6s ease';
        }, 500);
    }
});

// Enter key support
document.getElementById('password').addEventListener('keypress', function(event) {
    if (event.key === 'Enter') {
        document.getElementById('loginForm').dispatchEvent(new Event('submit'));
    }
});