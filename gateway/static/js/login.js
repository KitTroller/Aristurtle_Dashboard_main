/**
 * Login page logic.
 *
 * Handles:
 *  - Email/password form submission via IMAP auth
 *  - "Keep me signed in" checkbox (remember_me)
 *  - Password visibility toggle
 *  - Google OAuth button (shown only if enabled)
 *  - Redirect to router (/) on success
 */

document.addEventListener('DOMContentLoaded', async () => {
    const form = document.getElementById('login-form');
    const emailInput = document.getElementById('email');
    const passwordInput = document.getElementById('password');
    const rememberMe = document.getElementById('remember-me');
    const submitBtn = document.getElementById('submit-btn');
    const submitText = document.getElementById('submit-text');
    const submitIcon = document.getElementById('submit-icon');
    const submitSpinner = document.getElementById('submit-spinner');
    const errorBox = document.getElementById('error-box');
    const errorText = document.getElementById('error-text');
    const togglePassword = document.getElementById('toggle-password');
    const googleSection = document.getElementById('google-section');
    const googleBtn = document.getElementById('google-btn');

    // If already authenticated, redirect to router
    const user = await fetchUser();
    if (user) {
        window.location.href = '/';
        return;
    }

    // Check if Google OAuth is enabled and show/hide the section
    const googleEnabled = await isGoogleOAuthEnabled();
    if (googleEnabled) {
        googleSection.classList.remove('hidden');
    }

    // Password visibility toggle
    togglePassword.addEventListener('click', () => {
        const icon = togglePassword.querySelector('.material-symbols-outlined');
        if (passwordInput.type === 'password') {
            passwordInput.type = 'text';
            icon.textContent = 'visibility';
        } else {
            passwordInput.type = 'password';
            icon.textContent = 'visibility_off';
        }
    });

    // Form submission
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        hideError();
        setLoading(true);

        const email = emailInput.value.trim();
        const password = passwordInput.value;

        // Client-side domain check
        if (!email.endsWith('@aristurtle.gr')) {
            showError('Only @aristurtle.gr accounts are allowed');
            setLoading(false);
            return;
        }

        try {
            const res = await fetch(`${AUTH_API}/login`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                credentials: 'same-origin',
                body: JSON.stringify({
                    email,
                    password,
                    remember_me: rememberMe.checked,
                }),
            });

            if (!res.ok) {
                const data = await res.json().catch(() => ({}));
                throw new Error(data.detail || 'Login failed');
            }

            // Success — redirect to router page
            window.location.href = '/';
        } catch (err) {
            showError(err.message);
        } finally {
            setLoading(false);
        }
    });

    // Google Sign-In button
    googleBtn.addEventListener('click', async () => {
        try {
            // Redirect to Google OAuth flow via gateway
            window.location.href = `${AUTH_API}/google/login`;
        } catch {
            showError('Google Sign-In is not available');
        }
    });

    function showError(message) {
        errorText.textContent = message;
        errorBox.classList.remove('hidden');
    }

    function hideError() {
        errorBox.classList.add('hidden');
    }

    function setLoading(loading) {
        submitBtn.disabled = loading;
        submitText.textContent = loading ? 'SIGNING IN...' : 'SIGN IN';
        submitIcon.classList.toggle('hidden', loading);
        submitSpinner.classList.toggle('hidden', !loading);
        submitBtn.classList.toggle('opacity-75', loading);
    }
});
