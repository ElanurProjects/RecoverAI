
import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import App from "./App";
import {
  apiRequest,
  clearAccessToken,
  getAccessToken,
  saveAccessToken,
} from "./api";

type AuthUser = {
  id: string;
  email: string;
  tenant_id: string;
  is_active: boolean;
};

type TokenResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
};

type AuthMode = "login" | "register";

export default function AuthGate() {
  const [mode, setMode] = useState<AuthMode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [tenantId, setTenantId] = useState("");
  const [registrationKey, setRegistrationKey] = useState("");
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;

    async function restoreSession() {
      const token = getAccessToken();

      if (!token) {
        if (active) setLoading(false);
        return;
      }

      try {
        const profile = await apiRequest<AuthUser>("/auth/me");

        if (active) {
          setUser(profile);
        }
      } catch {
        clearAccessToken();
      } finally {
        if (active) setLoading(false);
      }
    }

    void restoreSession();

    const handleUnauthorized = () => {
      setUser(null);
      setError("Oturum süreniz sona erdi. Lütfen tekrar giriş yapın.");
    };

    window.addEventListener(
      "recoverai:unauthorized",
      handleUnauthorized,
    );

    return () => {
      active = false;
      window.removeEventListener(
        "recoverai:unauthorized",
        handleUnauthorized,
      );
    };
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setError("");
    setMessage("");
    setSubmitting(true);

    try {
      if (mode === "register") {
        await apiRequest<AuthUser>("/auth/register", {
          method: "POST",
          body: JSON.stringify({
            email: email.trim(),
            password,
            tenant_id: tenantId.trim(),
            registration_key: registrationKey.trim(),
          }),
        });

        setMessage("Hesap oluşturuldu. Şimdi giriş yapabilirsiniz.");
        setMode("login");
        setPassword("");
        setRegistrationKey("");
        return;
      }

      const tokenResult = await apiRequest<TokenResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: email.trim(),
          password,
        }),
      });

      saveAccessToken(tokenResult.access_token);

      const profile = await apiRequest<AuthUser>("/auth/me");
      setUser(profile);
      setPassword("");
    } catch (err) {
      clearAccessToken();
      setError(
        err instanceof Error
          ? err.message
          : "Kimlik doğrulama sırasında bir hata oluştu.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  function handleLogout() {
    clearAccessToken();
    setUser(null);
    setPassword("");
    setError("");
    setMessage("");
  }

  if (loading) {
    return (
      <div style={screenStyle}>
        <div style={cardStyle}>
          <h2 style={{ color: "#edf1fa" }}>RecoverAI</h2>
          <p style={{ color: "#aab7cb" }}>Oturum kontrol ediliyor...</p>
        </div>
      </div>
    );
  }

  if (user) {
    return (
      <>
        <div style={sessionBarStyle}>
          <span>
            Signed in as <strong>{user.email}</strong>
            {" · "}
            Tenant: <strong>{user.tenant_id}</strong>
          </span>
          <button onClick={handleLogout} style={logoutStyle}>
            Sign out
          </button>
        </div>
        <App />
      </>
    );
  }

  return (
    <div style={screenStyle}>
      <section style={cardStyle}>
        <div style={brandStyle}>
          <div style={brandIconStyle}>R</div>
          <div>
            <h1 style={{ margin: 0, color: "#edf1fa" }}>RecoverAI</h1>
            <small style={{ color: "#8fa1bd" }}>
              DISASTER RECOVERY INTELLIGENCE
            </small>
          </div>
        </div>

        <h2 style={{ color: "#edf1fa", marginBottom: 6 }}>
          {mode === "login" ? "Welcome back" : "Create your account"}
        </h2>

        <p style={{ color: "#9eacc2", fontSize: 13 }}>
          {mode === "login"
            ? "Sign in to access your recovery workspace."
            : "Register an authorized RecoverAI workspace account."}
        </p>

        <form onSubmit={handleSubmit}>
          <label style={labelStyle}>
            Email address
            <input
              style={inputStyle}
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="you@company.com"
            />
          </label>

          <label style={labelStyle}>
            Password
            <input
              style={inputStyle}
              type="password"
              required
              minLength={mode === "register" ? 12 : 1}
              maxLength={128}
              autoComplete={
                mode === "login" ? "current-password" : "new-password"
              }
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder={
                mode === "register"
                  ? "At least 12 characters"
                  : "Your password"
              }
            />
          </label>

          {mode === "register" && (
            <>
              <label style={labelStyle}>
                Tenant ID
                <input
                  style={inputStyle}
                  required
                  minLength={3}
                  maxLength={100}
                  value={tenantId}
                  onChange={(event) => setTenantId(event.target.value)}
                  placeholder="your-organization"
                />
              </label>

              <label style={labelStyle}>
                Registration Key
                <input
                  style={inputStyle}
                  type="password"
                  required
                  minLength={20}
                  maxLength={256}
                  value={registrationKey}
                  onChange={(event) =>
                    setRegistrationKey(event.target.value)
                  }
                  placeholder="Authorized registration key"
                />
              </label>
            </>
          )}

          {error && (
            <p style={{ color: "#ff7777", fontSize: 13 }}>{error}</p>
          )}

          {message && (
            <p style={{ color: "#42d69b", fontSize: 13 }}>{message}</p>
          )}

          <button
            type="submit"
            disabled={submitting}
            style={submitStyle}
          >
            {submitting
              ? "Please wait..."
              : mode === "login"
                ? "Sign in"
                : "Create account"}
          </button>
        </form>

        <button
          type="button"
          onClick={() => {
            setMode(mode === "login" ? "register" : "login");
            setError("");
            setMessage("");
          }}
          style={switchStyle}
        >
          {mode === "login"
            ? "Need an account? Register"
            : "Already registered? Sign in"}
        </button>

        <p style={footerStyle}>
          RecoverAI · Engineering & Consulting Initiative
        </p>
      </section>
    </div>
  );
}

const screenStyle = {
  minHeight: "100vh",
  display: "flex",
  alignItems: "center",
  justifyContent: "center",
  background: "#08111f",
  padding: 20,
  fontFamily: "Arial, sans-serif",
};

const cardStyle = {
  width: "100%",
  maxWidth: 430,
  padding: 32,
  borderRadius: 14,
  border: "1px solid #263650",
  background: "#111d30",
  boxShadow: "0 20px 60px rgba(0,0,0,0.3)",
};

const brandStyle = {
  display: "flex",
  alignItems: "center",
  gap: 12,
  marginBottom: 32,
};

const brandIconStyle = {
  width: 42,
  height: 42,
  display: "grid",
  placeItems: "center",
  borderRadius: 10,
  background: "#4778f5",
  color: "white",
  fontSize: 23,
  fontWeight: 800,
};

const labelStyle = {
  display: "block",
  color: "#b7c4d8",
  fontSize: 12,
  marginTop: 18,
};

const inputStyle = {
  display: "block",
  boxSizing: "border-box" as const,
  width: "100%",
  marginTop: 7,
  padding: 12,
  borderRadius: 7,
  border: "1px solid #34435d",
  background: "#0b1425",
  color: "#edf1fa",
  fontSize: 14,
};

const submitStyle = {
  width: "100%",
  marginTop: 24,
  padding: 13,
  border: "none",
  borderRadius: 7,
  background: "#4778f5",
  color: "white",
  fontWeight: 700,
  cursor: "pointer",
};

const switchStyle = {
  width: "100%",
  marginTop: 16,
  padding: 10,
  border: "none",
  background: "transparent",
  color: "#8eafff",
  cursor: "pointer",
};

const footerStyle = {
  marginTop: 28,
  color: "#71819a",
  fontSize: 10,
  textAlign: "center" as const,
};

const sessionBarStyle = {
  display: "flex",
  justifyContent: "space-between",
  alignItems: "center",
  gap: 12,
  padding: "10px 20px",
  background: "#101d30",
  color: "#b7c4d8",
  fontSize: 12,
};

const logoutStyle = {
  border: "1px solid #34435d",
  borderRadius: 6,
  padding: "7px 12px",
  background: "#1b2a40",
  color: "white",
  cursor: "pointer",
};
