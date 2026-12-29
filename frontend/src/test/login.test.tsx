import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../App';
import { DemoAuthProvider } from '../context/DemoAuthContext';
import { LoginPage } from '../pages/LoginPage';

function renderLogin() {
  return render(
    <DemoAuthProvider>
      <MemoryRouter initialEntries={['/login']}>
        <LoginPage />
      </MemoryRouter>
    </DemoAuthProvider>,
  );
}

describe('KisanAI LoginPage', () => {
  let consoleErrorSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    consoleErrorSpy = vi.spyOn(console, 'error').mockImplementation(() => {});
  });

  afterEach(() => {
    consoleErrorSpy.mockRestore();
    vi.restoreAllMocks();
  });

  it('renders farmer photo, curved divider, branding, and login card cleanly', () => {
    const { container } = renderLogin();

    const img = screen.getByRole('img', { name: /smiling indian farmer/i });
    expect(img).toBeInTheDocument();
    expect(img.getAttribute('src')).toBeTruthy();

    expect(container.querySelector('.login-curve-divider svg')).toBeInTheDocument();
    expect(container.querySelector('.login-curve-divider-mobile svg')).toBeInTheDocument();
    expect(
      screen.getByRole('img', { name: /KisanAI — Smart Agricultural Advisory/i }),
    ).toBeInTheDocument();

    expect(screen.getByRole('heading', { level: 1, name: 'KisanAI' })).toBeInTheDocument();
    expect(screen.getByText(/Smart Tomato Disease Detection &/i)).toBeInTheDocument();
    expect(screen.getByText(/Agricultural Advisory/i)).toBeInTheDocument();

    expect(screen.getByRole('heading', { level: 2, name: 'Login to KisanAI' })).toBeInTheDocument();
    expect(
      screen.getByText('Access your farmer account and get AI-powered crop support'),
    ).toBeInTheDocument();

    expect(screen.getByPlaceholderText('Email / Username')).toBeInTheDocument();
    expect(screen.getByPlaceholderText('Password')).toBeInTheDocument();
    expect(screen.getByRole('checkbox', { name: 'Remember me' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Forgot Password?' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Login' })).toBeInTheDocument();
    expect(screen.getByText("Don't have an account?")).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Create New Account' })).toBeInTheDocument();

    expect(consoleErrorSpy).not.toHaveBeenCalled();
  });

  it('renders standalone /login route inside App without navbar or footer', () => {
    window.history.pushState({}, 'Login', '/login');
    render(<App />);

    expect(screen.getByRole('heading', { level: 2, name: 'Login to KisanAI' })).toBeInTheDocument();
    expect(screen.queryByRole('navigation')).not.toBeInTheDocument();
    expect(screen.queryByRole('contentinfo')).not.toBeInTheDocument();

    window.history.pushState({}, 'Home', '/');
  });

  it('validates empty and malformed email/username and password inputs', async () => {
    const user = userEvent.setup();
    renderLogin();

    await user.click(screen.getByRole('button', { name: 'Login' }));
    expect(screen.getByText('Please enter your email or username.')).toBeInTheDocument();
    expect(screen.getByText('Please enter your password.')).toBeInTheDocument();

    await user.type(screen.getByPlaceholderText('Email / Username'), 'bad@email');
    await user.type(screen.getByPlaceholderText('Password'), '123');
    await user.click(screen.getByRole('button', { name: 'Login' }));

    expect(screen.getByText('Please enter a valid email address.')).toBeInTheDocument();
    expect(screen.getByText('Password must be at least 6 characters.')).toBeInTheDocument();
  });

  it('toggles password visibility and remember me checkbox', async () => {
    const user = userEvent.setup();
    renderLogin();

    const passwordInput = screen.getByPlaceholderText('Password') as HTMLInputElement;
    const toggleBtn = screen.getByRole('button', { name: 'Show password' });
    expect(passwordInput.type).toBe('password');
    expect(toggleBtn).toHaveAttribute('aria-pressed', 'false');

    await user.click(toggleBtn);
    expect(passwordInput.type).toBe('text');
    expect(screen.getByRole('button', { name: 'Hide password' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );

    const rememberCheckbox = screen.getByRole('checkbox', { name: 'Remember me' });
    expect(rememberCheckbox).not.toBeChecked();
    await user.click(rememberCheckbox);
    expect(rememberCheckbox).toBeChecked();
  });

  it('handles valid login submit honestly without fake auth or network calls', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    const user = userEvent.setup();
    renderLogin();

    await user.type(screen.getByPlaceholderText('Email / Username'), 'farmer@example.com');
    await user.type(screen.getByPlaceholderText('Password'), 'secret123');
    await user.click(screen.getByRole('button', { name: 'Login' }));

    const status = screen.getByRole('status');
    expect(status).toHaveTextContent(/backend authentication service has not been implemented/i);
    expect(status).toHaveTextContent(/no credentials were sent or stored/i);
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('handles Forgot Password and Create New Account honestly', async () => {
    const user = userEvent.setup();
    renderLogin();

    await user.click(screen.getByRole('button', { name: 'Forgot Password?' }));
    expect(screen.getByRole('status')).toHaveTextContent(/password reset is not implemented yet/i);

    await user.click(screen.getByRole('button', { name: 'Create New Account' }));
    expect(screen.getByRole('status')).toHaveTextContent(/account registration is not implemented yet/i);
    expect(consoleErrorSpy).not.toHaveBeenCalled();
  });
});
