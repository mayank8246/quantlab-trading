"use client";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { errMsg, get, patch, post } from "@/lib/api";
import { useInstruments, useMe } from "@/lib/hooks";
import { PageHeader } from "@/components/shell";
import { Button, Card, CardHeader, ErrorState, Field, Input, PageSkeleton, Select } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlay";

type S = { theme: string; currency: string; default_benchmark_instrument_id: number | null; risk_free_rate: number; data_preferences: Record<string, unknown> };
const pwSchema = z.object({
  current_password: z.string().min(1, "Required"),
  new_password: z.string().min(10, "At least 10 characters").max(72).regex(/[A-Za-z]/, "Include a letter").regex(/\d/, "Include a digit"),
});

export default function Page() {
  const toast = useToast();
  const qc = useQueryClient();
  const me = useMe();
  const inst = useInstruments();
  const st = useQuery({ queryKey: ["settings"], queryFn: () => get<S>("/auth/settings") });
  const [nameDraft, setName] = useState<string | null>(null);
  const [draft, setS] = useState<S | null>(null);
  const name = nameDraft ?? me.data?.display_name ?? "";
  const s = draft ?? st.data ?? null;

  const saveProfile = useMutation({ mutationFn: () => patch("/auth/profile", { display_name: name }), onSuccess: () => { toast("success", "Profile updated"); qc.invalidateQueries({ queryKey: ["me"] }); }, onError: (e) => toast("error", errMsg(e)) });
  const saveSettings = useMutation({
    mutationFn: () => patch("/auth/settings", { theme: s!.theme, currency: s!.currency, default_benchmark_instrument_id: s!.default_benchmark_instrument_id, risk_free_rate: s!.risk_free_rate, data_preferences: s!.data_preferences }),
    onSuccess: () => { toast("success", "Settings saved"); ["settings", "portfolio", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); }, onError: (e) => toast("error", errMsg(e)),
  });
  const pw = useForm<z.infer<typeof pwSchema>>({ resolver: zodResolver(pwSchema) });
  const changePw = useMutation({ mutationFn: (v: z.infer<typeof pwSchema>) => post("/auth/password", v), onSuccess: () => { toast("success", "Password changed. Other sessions were signed out."); pw.reset(); }, onError: (e) => toast("error", errMsg(e)) });

  if (st.isLoading || inst.isLoading || !s) return st.isError ? <ErrorState error={st.error} retry={() => st.refetch()} /> : <PageSkeleton />;
  return (
    <>
      <PageHeader title="Settings" sub="Profile, defaults and account security." />
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader title="Profile" />
          <form className="space-y-3 p-4" onSubmit={(e) => { e.preventDefault(); saveProfile.mutate(); }}>
            <Field label="Email"><Input value={me.data?.email ?? ""} disabled readOnly /></Field>
            <Field label="Display name"><Input value={name} maxLength={100} onChange={(e) => setName(e.target.value)} /></Field>
            <Button type="submit" loading={saveProfile.isPending}>Save profile</Button>
          </form>
        </Card>
        <Card>
          <CardHeader title="Preferences" />
          <form className="space-y-3 p-4" onSubmit={(e) => { e.preventDefault(); saveSettings.mutate(); }}>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Theme" hint="Light theme is not available yet"><Select value={s.theme} onChange={(e) => setS({ ...s, theme: e.target.value })}><option value="dark">Dark</option></Select></Field>
              <Field label="Currency"><Select value={s.currency} onChange={(e) => setS({ ...s, currency: e.target.value })}>{["INR", "USD", "EUR", "GBP"].map((c) => <option key={c}>{c}</option>)}</Select></Field>
            </div>
            <Field label="Default benchmark"><Select value={s.default_benchmark_instrument_id ?? ""} onChange={(e) => setS({ ...s, default_benchmark_instrument_id: e.target.value ? Number(e.target.value) : null })}><option value="">None (same instrument)</option>{inst.data!.map((i) => <option key={i.id} value={i.id}>{i.symbol}</option>)}</Select></Field>
            <Field label="Risk-free rate (annual, %)" hint="Used for Sharpe, Sortino and alpha. e.g. 6.5"><Input type="number" min={0} max={50} step={0.1} value={+(s.risk_free_rate * 100).toFixed(4)} onChange={(e) => setS({ ...s, risk_free_rate: Math.min(0.5, Math.max(0, Number(e.target.value) / 100)) })} /></Field>
            <Button type="submit" loading={saveSettings.isPending}>Save preferences</Button>
          </form>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader title="Change password" sub="Signs out all other sessions." />
          <form className="grid gap-3 p-4 sm:grid-cols-3" onSubmit={pw.handleSubmit((v) => changePw.mutate(v))} noValidate>
            <Field label="Current password" error={pw.formState.errors.current_password?.message}><Input type="password" autoComplete="current-password" {...pw.register("current_password")} /></Field>
            <Field label="New password" error={pw.formState.errors.new_password?.message}><Input type="password" autoComplete="new-password" {...pw.register("new_password")} /></Field>
            <Button type="submit" loading={changePw.isPending} className="self-end">Change password</Button>
          </form>
        </Card>
      </div>
    </>
  );
}
