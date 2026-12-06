"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useState } from "react";
import { Logo } from "./logo";
import { Button, Card, Field, Input } from "./ui/primitives";
import { post, errMsg } from "@/lib/api";

const pw = z.string().min(10, "At least 10 characters").max(72, "At most 72 characters").regex(/[A-Za-z]/, "Include a letter").regex(/\d/, "Include a digit");
export const loginSchema = z.object({ email: z.string().email("Enter a valid email"), password: z.string().min(1, "Password is required") });
export const resetSchema = z.object({ password: pw, confirm: z.string() }).refine((v) => v.password === v.confirm, { message: "Passwords do not match", path: ["confirm"] });
export const registerSchema = z.object({ display_name: z.string().max(100).optional(), email: z.string().email("Enter a valid email"), password: pw });

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const next = useSearchParams().get("next");
  const [err, setErr] = useState<string | null>(null);
  const schema = mode === "login" ? loginSchema : registerSchema;
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<{ email: string; password: string; display_name?: string }>({ resolver: zodResolver(schema) });

  async function submit(v: { email: string; password: string; display_name?: string }) {
    setErr(null);
    try {
      await post(mode === "login" ? "/auth/login" : "/auth/register", v);
      const dest = next && next.startsWith("/") && !next.startsWith("//") ? next : "/dashboard";
      router.replace(dest);
      router.refresh();
    } catch (e) { setErr(errMsg(e)); }
  }

  return (
    <main className="grid min-h-screen place-items-center p-4">
      <div className="w-full max-w-sm space-y-6">
        <div className="flex justify-center"><Logo /></div>
        <Card className="p-6">
          <h1 className="text-lg font-semibold">{mode === "login" ? "Sign in" : "Create your account"}</h1>
          <p className="mb-5 mt-1 text-xs text-muted">{mode === "login" ? "Welcome back to your research workspace." : "A private workspace for strategies, backtests and paper trading."}</p>
          <form onSubmit={handleSubmit(submit)} className="space-y-4" noValidate>
            {mode === "register" && <Field label="Display name" error={errors.display_name?.message}><Input autoComplete="name" {...register("display_name")} /></Field>}
            <Field label="Email" error={errors.email?.message}><Input type="email" autoComplete="email" {...register("email")} /></Field>
            <Field label="Password" error={errors.password?.message} hint={mode === "register" ? "10+ characters with letters and digits." : undefined}>
              <Input type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} {...register("password")} />
            </Field>
            {mode === "login" && <div className="-mt-2 text-right"><Link className="text-xs text-gold hover:underline" href="/forgot-password">Forgot password?</Link></div>}
            {err && <p role="alert" className="rounded-md border border-down/40 bg-down/5 px-3 py-2 text-xs text-down">{err}</p>}
            <Button type="submit" loading={isSubmitting} className="w-full">{mode === "login" ? "Sign in" : "Create account"}</Button>
          </form>
        </Card>
        <p className="text-center text-xs text-muted">
          {mode === "login" ? <>No account? <Link className="text-gold hover:underline" href="/register">Register</Link></> : <>Already registered? <Link className="text-gold hover:underline" href="/login">Sign in</Link></>}
        </p>
        <p className="text-center text-[10px] text-muted">Educational platform. Simulated results only. Not investment advice.</p>
      </div>
    </main>
  );
}

function Shell({ title, sub, children }: { title: string; sub: string; children: React.ReactNode }) {
  return (
    <main className="grid min-h-screen place-items-center p-4">
      <div className="w-full max-w-sm space-y-6">
        <div className="flex justify-center"><Logo /></div>
        <Card className="p-6"><h1 className="text-lg font-semibold">{title}</h1><p className="mb-5 mt-1 text-xs text-muted">{sub}</p>{children}</Card>
        <p className="text-center text-xs"><Link className="text-gold hover:underline" href="/login">Back to sign in</Link></p>
      </div>
    </main>
  );
}

export function ForgotForm() {
  const [sent, setSent] = useState(false), [err, setErr] = useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<{ email: string }>({ resolver: zodResolver(z.object({ email: z.string().email("Enter a valid email") })) });
  return (
    <Shell title="Forgot your password?" sub="Enter your account email and we will send a link to choose a new one.">
      {sent ? <p role="status" className="rounded-md border border-gold/40 bg-gold/5 px-3 py-2 text-sm">If an account exists for that email, a reset link has been sent. The link works for 30 minutes and only once.</p> : (
        <form className="space-y-4" noValidate onSubmit={handleSubmit(async (v) => { setErr(null); try { await post("/auth/forgot-password", v); setSent(true); } catch (e) { setErr(errMsg(e)); } })}>
          <Field label="Email" error={errors.email?.message}><Input type="email" autoComplete="email" {...register("email")} /></Field>
          {err && <p role="alert" className="rounded-md border border-down/40 bg-down/5 px-3 py-2 text-xs text-down">{err}</p>}
          <Button type="submit" loading={isSubmitting} className="w-full">Send reset link</Button>
        </form>)}
    </Shell>
  );
}

export function ResetForm() {
  const router = useRouter();
  const token = useSearchParams().get("token") ?? "";
  const [err, setErr] = useState<string | null>(null), [done, setDone] = useState(false);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<{ password: string; confirm: string }>({ resolver: zodResolver(resetSchema) });
  if (!token) return <Shell title="Reset link missing" sub="Open the link from your email, or request a new one."><Link href="/forgot-password"><Button className="w-full">Request a new link</Button></Link></Shell>;
  return (
    <Shell title="Choose a new password" sub="10+ characters with letters and digits. You will be signed out everywhere.">
      {done ? <div className="space-y-3"><p role="status" className="rounded-md border border-gold/40 bg-gold/5 px-3 py-2 text-sm">Password updated.</p><Button className="w-full" onClick={() => router.replace("/login")}>Go to sign in</Button></div> : (
        <form className="space-y-4" noValidate onSubmit={handleSubmit(async (v) => { setErr(null); try { await post("/auth/reset-password", { token, new_password: v.password }); setDone(true); } catch (e) { setErr(errMsg(e)); } })}>
          <Field label="New password" error={errors.password?.message}><Input type="password" autoComplete="new-password" {...register("password")} /></Field>
          <Field label="Confirm password" error={errors.confirm?.message}><Input type="password" autoComplete="new-password" {...register("confirm")} /></Field>
          {err && <p role="alert" className="rounded-md border border-down/40 bg-down/5 px-3 py-2 text-xs text-down">{err} <Link className="underline" href="/forgot-password">Request a new link</Link></p>}
          <Button type="submit" loading={isSubmitting} className="w-full">Update password</Button>
        </form>)}
    </Shell>
  );
}
