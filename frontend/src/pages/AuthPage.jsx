import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { Button, ErrorBox, Field } from "../components/ui";
import Logo from "../components/Logo";
import { useAuth } from "../lib/auth";

const SAMPLE_TAGS = [
  { type: "lost", title: "Black Sony headphones", where: "Library, 2nd floor", rotate: "-rotate-3" },
  { type: "found", title: "Student ID card", where: "Cafeteria", rotate: "rotate-2" },
  { type: "found", title: "Gray umbrella", where: "Campus garden", rotate: "-rotate-1" },
];

export default function AuthPage({ mode }) {
  const isLogin = mode === "login";
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={location.state?.from || "/"} replace />;

  const fields = error?.fieldErrors?.() || {};
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (isLogin) await login(form.email, form.password);
      else await register(form.name, form.email, form.password);
      navigate(location.state?.from || "/", { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <section className="relative hidden overflow-hidden bg-ink px-12 py-12 text-white lg:flex lg:flex-col">
        <Logo className="[&_circle]:fill-ink" />
        <div className="mt-auto max-w-lg">
          <h1 className="text-5xl font-semibold leading-[1.05]">Every lost thing on campus, in one place.</h1>
          <p className="mt-5 text-lg text-white/75">
            Post what you lost or found, see likely matches right away, and hand items back to the right person.
          </p>
        </div>
        <div className="mt-12 flex flex-col gap-4 pb-4">
          {SAMPLE_TAGS.map((t, i) => (
            <div key={t.title} className={`tag-shape tag-swing w-72 py-4 pl-10 pr-5 text-ink ${t.type === "lost" ? "bg-lost" : "bg-found"} ${t.rotate}`}
              style={{ animationDelay: `${150 + i * 120}ms`, marginLeft: `${i * 48}px` }}>
              <span className="tag-hole !bg-ink" aria-hidden="true" />
              <p className="text-sm font-bold">{t.type === "lost" ? "Lost" : "Found"}</p>
              <p className="font-display text-lg font-semibold">{t.title}</p>
              <p className="text-sm">{t.where}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="flex items-center justify-center px-5 py-12">
        <div className="w-full max-w-sm">
          <Logo className="mb-10 lg:hidden" />
          <h2 className="text-3xl font-semibold">{isLogin ? "Log in" : "Create your account"}</h2>
          <p className="mt-2 text-muted">
            {isLogin ? "Use your student email and password." : "It takes a minute. Use your student email."}
          </p>
          <form onSubmit={submit} className="mt-8 flex flex-col gap-4" noValidate>
            {!isLogin && (
              <Field label="Full name" id="name" error={fields.name}>
                <input id="name" className="field" value={form.name} onChange={set("name")} autoComplete="name" aria-invalid={!!fields.name} required />
              </Field>
            )}
            <Field label="Email" id="email" error={fields.email}>
              <input id="email" type="email" className="field" value={form.email} onChange={set("email")} autoComplete="email" aria-invalid={!!fields.email} required />
            </Field>
            <Field label="Password" id="password" error={fields.password}
              hint={isLogin ? null : "At least 8 characters, with a letter and a digit."}>
              <input id="password" type="password" className="field" value={form.password} onChange={set("password")}
                autoComplete={isLogin ? "current-password" : "new-password"} aria-invalid={!!fields.password} required />
            </Field>
            {error && !Object.keys(fields).length && <ErrorBox error={error} />}
            <Button type="submit" loading={busy} className="mt-2 py-2.5">{isLogin ? "Log in" : "Create account"}</Button>
          </form>
          <p className="mt-6 text-center text-muted">
            {isLogin ? "New to CampusFind? " : "Already have an account? "}
            <Link to={isLogin ? "/register" : "/login"} state={location.state} className="font-bold text-ink underline underline-offset-4">
              {isLogin ? "Create an account" : "Log in"}
            </Link>
          </p>
        </div>
      </section>
    </div>
  );
}
