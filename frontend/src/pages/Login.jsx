import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Eye, EyeOff, Lock, Mail } from "lucide-react";

import { api } from "../api";
import { startDemo } from "../auth";
import { saveSession } from "../session";

export default function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  const [slow, setSlow] = useState(false);

  const finish = (data) => {
    saveSession(data);
    window.location.href = "/dashboard";
  };

  const login = async () => {
    try {
      setLoading(true);
      setMessage("");
      const { data } = await api.post("/auth/login", { email, password });
      finish(data);
    } catch (e) {
      setMessage(e.response?.data?.error || "Could not sign in. Please try again.");
      setLoading(false);
    }
  };

  const tryDemo = async () => {
    try {
      setLoading(true);
      setSlow(false);
      setMessage("");
      await startDemo({ onSlow: () => setSlow(true) });
      window.location.href = "/dashboard";
    } catch (e) {
      setMessage(e.response?.data?.error || "The demo could not start. Please try again in a moment.");
      setLoading(false);
      setSlow(false);
    }
  };

  const fieldClass = "ci-input";

  return (
    <div className="min-h-screen bg-[#FFFCF7]" style={{ backgroundImage: "radial-gradient(600px circle at 50% 0%, rgba(37,84,199,0.06), transparent 60%)" }}>
      <main className="flex min-h-screen items-center justify-center px-6 py-10">
        <div className="w-full max-w-[410px] rounded-xl border border-[#E5E5E5] bg-white p-8 shadow-[0_8px_24px_rgba(17,17,17,0.06),0_2px_6px_rgba(17,17,17,0.04)]">
          <div className="mb-8 text-center">
            <Link to="/" className="text-[18px] font-semibold text-[#2554C7] no-underline">Credit<span className="text-[#111111]">IQ</span></Link>
            <h1 className="mt-6 text-[24px] font-semibold text-[#111111]">Sign in</h1>
            <p className="mt-2 text-[13px] text-[#737373]">Sign in to see the applications you have scored.</p>
          </div>

          <div className="space-y-5">
          <label className="block">
            <span className="mb-2 block text-[12px] font-medium text-[#404040]">Email address</span>
            <div className="ci-auth-field">
              <span className="ci-auth-icon"><Mail className="h-4 w-4" /></span>
              <input className={fieldClass} value={email} onChange={(e) => setEmail(e.target.value)} onKeyDown={(e) => e.key === "Enter" && login()} placeholder="you@example.com" type="email" autoComplete="email" />
            </div>
          </label>

          <label className="block">
            <span className="mb-2 block text-[12px] font-medium text-[#404040]">Password</span>
            <div className="ci-auth-field">
              <span className="ci-auth-icon"><Lock className="h-4 w-4" /></span>
              <input className={`${fieldClass} pr-10`} value={password} onChange={(e) => setPassword(e.target.value)} onKeyDown={(e) => e.key === "Enter" && login()} placeholder="Enter your password" type={showPassword ? "text" : "password"} autoComplete="current-password" />
              <button type="button" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword((value) => !value)} className="absolute right-3 top-1/2 -translate-y-1/2 text-[#737373] hover:text-[#111111]">
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </label>

          <button onClick={login} disabled={loading} className="ci-button w-full disabled:opacity-50">
            {loading ? "Signing in..." : <>Sign in <ArrowRight className="h-[15px] w-[15px]" /></>}
          </button>

          <button onClick={tryDemo} disabled={loading} className="ci-button-secondary w-full disabled:opacity-50">Try the demo (no sign-up)</button>
          <p className="text-center text-[11px] leading-5 text-[#737373]" role="status">{slow ? "The free server was asleep and is waking up. This can take up to a minute." : null}{slow ? " " : ""}The demo opens a private sandbox with six sample applications scored by the real models. It is deleted after 24 hours.</p>

          {message && <div role="alert" className="rounded-lg border border-[#F3C6C3] bg-[#FBECEB] p-3 text-[13px] font-medium text-[#B91C1C]">{message}</div>}

          <p className="text-center text-[13px] text-[#737373]">
            Don't have an account? <Link to="/register" className="font-medium text-[#2554C7] hover:underline">Create account</Link>
          </p>
          </div>
        </div>
      </main>
    </div>
  );
}



