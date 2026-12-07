const password = document.getElementById('id_password');
const passwordToggle = document.querySelector('.login-password-toggle');

if (password && passwordToggle) {
    function setPasswordVisibility(visible) {
        password.type = visible ? 'text' : 'password';
        passwordToggle.setAttribute('aria-label', visible ? 'Hide password' : 'Show password');
    }

    passwordToggle.hidden = false;
    passwordToggle.addEventListener('click', () => {
        setPasswordVisibility(password.type === 'password');
    });
    window.addEventListener('pagehide', () => setPasswordVisibility(false));
}
