/**
 * Settings page logic.
 *
 * Handles:
 *  - Load and display user profile
 *  - Google account linking/unlinking (when OAuth is enabled)
 *  - Logout
 */

document.addEventListener('DOMContentLoaded', async () => {
    const profileEmail = document.getElementById('profile-email');
    const profileCreated = document.getElementById('profile-created');
    const profileLogin = document.getElementById('profile-login');
    const googleSection = document.getElementById('google-section');
    const googleLinked = document.getElementById('google-linked');
    const googleUnlinked = document.getElementById('google-unlinked');
    const googleEmail = document.getElementById('google-email');
    const linkGoogleBtn = document.getElementById('link-google-btn');
    const unlinkGoogleBtn = document.getElementById('unlink-google-btn');
    const logoutBtn = document.getElementById('logout-btn');

    // Check auth
    const user = await checkAuth();
    if (!user) return;

    // Populate profile
    profileEmail.textContent = user.email;
    profileCreated.textContent = formatDate(user.created_at);
    profileLogin.textContent = formatDate(user.last_login);

    // Google OAuth section
    const googleEnabled = await isGoogleOAuthEnabled();
    if (googleEnabled) {
        googleSection.classList.remove('hidden');

        if (user.google_email) {
            googleLinked.classList.remove('hidden');
            googleEmail.textContent = user.google_email;
        } else {
            googleUnlinked.classList.remove('hidden');
        }
    }

    // Link Google account
    linkGoogleBtn.addEventListener('click', () => {
        // State parameter carries the user's intent to "link" (vs login)
        window.location.href = `${AUTH_API}/google/login?action=link`;
    });

    // Unlink Google account
    unlinkGoogleBtn.addEventListener('click', async () => {
        if (!confirm('Unlink your Google account? You will no longer be able to sign in with Google.')) {
            return;
        }

        try {
            const res = await fetch(`${AUTH_API}/google/unlink`, {
                method: 'POST',
                credentials: 'same-origin',
            });

            if (!res.ok) {
                const data = await res.json().catch(() => ({}));
                throw new Error(data.detail || 'Failed to unlink');
            }

            showToast('Google account unlinked', 'success');
            // Refresh page to update UI
            setTimeout(() => window.location.reload(), 1000);
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    // Logout
    logoutBtn.addEventListener('click', () => logout());
});

function formatDate(isoString) {
    if (!isoString) return 'Unknown';
    try {
        const date = new Date(isoString);
        return date.toLocaleDateString('en-GB', {
            day: 'numeric',
            month: 'long',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
        });
    } catch {
        return isoString;
    }
}
