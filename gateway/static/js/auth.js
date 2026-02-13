/**
 * Shared authentication utilities for gateway pages.
 *
 * Provides:
 *  - AUTH_API base path
 *  - checkAuth()   — verify JWT, redirect to /login if invalid
 *  - fetchUser()   — get current user info
 *  - logout()      — clear session and redirect
 */

const AUTH_API = '/api/auth';

/**
 * Check if user is authenticated. If not, redirect to /login.
 * Returns the user object on success.
 */
async function checkAuth() {
    try {
        const res = await fetch(`${AUTH_API}/me`, { credentials: 'same-origin' });
        if (!res.ok) {
            window.location.href = '/login';
            return null;
        }
        return await res.json();
    } catch {
        window.location.href = '/login';
        return null;
    }
}

/**
 * Fetch current user info (no redirect on failure).
 * Returns user object or null.
 */
async function fetchUser() {
    try {
        const res = await fetch(`${AUTH_API}/me`, { credentials: 'same-origin' });
        if (!res.ok) return null;
        return await res.json();
    } catch {
        return null;
    }
}

/**
 * Log out: clear cookie and redirect to /login.
 */
async function logout() {
    try {
        await fetch(`${AUTH_API}/logout`, {
            method: 'POST',
            credentials: 'same-origin',
        });
    } catch {
        // Best-effort — redirect anyway
    }
    window.location.href = '/login';
}

/**
 * Check if Google OAuth is enabled on the backend.
 */
async function isGoogleOAuthEnabled() {
    try {
        const res = await fetch(`${AUTH_API}/google/enabled`, { credentials: 'same-origin' });
        if (!res.ok) return false;
        const data = await res.json();
        return data.enabled === true;
    } catch {
        return false;
    }
}

/**
 * Show a toast notification.
 * @param {string} message
 * @param {'error'|'success'|'info'} type
 */
function showToast(message, type = 'error') {
    const existing = document.getElementById('toast');
    if (existing) existing.remove();

    const colors = {
        error: 'bg-red-500/90 border-red-400',
        success: 'bg-emerald-500/90 border-emerald-400',
        info: 'bg-primary/90 border-primary',
    };

    const toast = document.createElement('div');
    toast.id = 'toast';
    toast.className = `toast ${colors[type] || colors.info} text-white text-sm font-medium px-5 py-3 rounded-lg border backdrop-blur-sm shadow-xl`;
    toast.textContent = message;
    document.body.appendChild(toast);

    // Trigger show
    requestAnimationFrame(() => toast.classList.add('show'));

    // Auto-hide after 4s
    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

/**
 * Extract initials from an email (e.g. "tsaousis@aristurtle.gr" → "TS").
 */
function getInitials(email) {
    const name = email.split('@')[0];
    if (name.length <= 2) return name.toUpperCase();
    return name.substring(0, 2).toUpperCase();
}
