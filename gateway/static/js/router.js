/**
 * Router page logic.
 *
 * On load:
 *  - Verifies authentication (redirect to /login if invalid)
 *  - Populates user email and avatar initials
 *  - Wires logout button
 */

document.addEventListener('DOMContentLoaded', async () => {
    const userEmail = document.getElementById('user-email');
    const userAvatar = document.getElementById('user-avatar');
    const logoutBtn = document.getElementById('logout-btn');

    // Check auth — redirects to /login if not authenticated
    const user = await checkAuth();
    if (!user) return;

    // Populate user info
    userEmail.textContent = user.email;
    userAvatar.textContent = getInitials(user.email);

    // Logout
    logoutBtn.addEventListener('click', () => logout());
});
