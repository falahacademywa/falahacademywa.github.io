// Student profile: what the one-click onboarding did (phase 53, President 2026-11-30).
// Accept -> Enroll queues it; the "Onboard new students" job makes the parent login, the welcome package
// and the office task; the school Gmail script makes a draft to the parent (never sent automatically);
// the President's PC files the package in records/. Admins and staff who see students; Try again: admins.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase, configMissing } from "../lib/supabase";
import { useAuth } from "../lib/auth";
import { openLater } from "../lib/openFile";
import { usDate } from "../lib/format";

interface Ob {
  id: string; status: "queued" | "working" | "package_ready" | "draft_ready" | "failed"; error: string | null;
  login: "created" | "existing" | null; files: { name: string; path: string; bytes: number; print?: boolean }[];
  task_code: string | null; whatsapp_task_code: string | null; first_day: string | null; queued_at: string; package_at: string | null; draft_at: string | null;
  filed_at: string | null; creds_saved_at: string | null;
}
interface Task { code: string; due_date: string | null; assigned_to: string; is_done: boolean; status: string }

const when = (ts: string | null) => ts ? new Date(ts).toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : "";

export default function AdmissionPackage({ studentId }: { studentId: string }) {
  const { profile } = useAuth();
  const [ob, setOb] = useState<Ob | null | undefined>(undefined);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [msg, setMsg] = useState<string | null>(null);

  async function load() {
    if (configMissing) return;
    const { data } = await supabase.from("onboarding")
      .select("id, status, error, login, files, task_code, whatsapp_task_code, first_day, queued_at, package_at, draft_at, filed_at, creds_saved_at")
      .eq("student_id", studentId).maybeSingle();
    setOb((data as Ob) ?? null);
    const codes = [(data as Ob | null)?.task_code, (data as Ob | null)?.whatsapp_task_code].filter(Boolean) as string[];
    if (codes.length) {
      const { data: t } = await supabase.from("admin_tasks").select("code, due_date, assigned_to, is_done, status").in("code", codes);
      setTasks(codes.map((c) => ((t as Task[]) ?? []).find((x) => x.code === c)).filter(Boolean) as Task[]);
    }
  }
  useEffect(() => { load(); }, [studentId]);
  // while it is being made, look again every 30 s
  useEffect(() => {
    if (!ob || !["queued", "working", "package_ready"].includes(ob.status)) return;
    const t = window.setInterval(load, 30000);
    return () => window.clearInterval(t);
  }, [ob?.status]);

  if (!ob) return null;   // accepted before phase 53, or not loaded yet

  async function open(path: string) {
    const go = openLater();
    const { data, error } = await supabase.storage.from("admission-packages").createSignedUrl(path, 600);
    if (error || !data?.signedUrl) { go(null); setMsg("The file could not be opened: " + (error?.message ?? "no link")); return; }
    go(data.signedUrl);
  }
  async function retry() {
    const { error } = await supabase.rpc("onboarding_retry", { p_student: studentId });
    setMsg(error ? "Could not queue it again: " + error.message : "Queued again: the job runs every 10 minutes.");
    load();
  }

  const ready = ob.status === "package_ready" || ob.status === "draft_ready";
  const step = (done: boolean, label: React.ReactNode, sub?: React.ReactNode, bad = false) => (
    <li className="flex gap-2.5">
      <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${
        bad ? "bg-red-100 text-red-700" : done ? "bg-emerald-100 text-emerald-deep" : "bg-silver text-gray-400"}`}>{bad ? "!" : done ? "✓" : "…"}</span>
      <span className="min-w-0 text-sm"><span className={done ? "font-semibold text-navy" : "text-gray-600"}>{label}</span>
        {sub && <span className="block text-xs text-gray-500">{sub}</span>}</span>
    </li>
  );
  const printFile = ob.files.find((f) => f.print);
  return (
    <section className="rounded-xl bg-white p-5 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <h2 className="font-display text-lg font-semibold text-navy">📦 Admission package</h2>
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
          ob.status === "failed" ? "bg-red-100 text-red-700" : ready ? "bg-emerald-100 text-emerald-deep" : "bg-amber-100 text-amber-800"}`}>
          {ob.status === "failed" ? "Needs attention" : ob.status === "draft_ready" ? "Ready · Gmail draft waiting" : ob.status === "package_ready" ? "Ready" : "Being prepared"}
        </span>
        {ob.first_day && <span className="text-xs text-gray-500">First day {usDate(ob.first_day)}</span>}
        {printFile && (
          <button onClick={() => open(printFile.path)} className="ml-auto rounded-lg bg-navy px-3 py-1.5 text-xs font-semibold text-white hover:bg-royal">🖨 Print the whole package</button>
        )}
      </div>

      {ob.status === "failed" && (
        <div className="mb-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          {ob.error ?? "Something went wrong."}
          {profile?.role === "admin" && <button onClick={retry} className="ml-2 font-semibold underline">Try again</button>}
        </div>
      )}

      <ol className="space-y-2.5">
        {step(true, "Accepted and enrolled", when(ob.queued_at))}
        {step(!!ob.login, ob.login === "existing" ? "Parent login: already had one (linked)" : ob.login === "created" ? "Parent login created" : "Parent login",
          ob.login === "created" ? "Temporary password in the Family Portal Login letter; the parent chooses a new one at first sign-in." : !ob.login ? "made by the job (every 10 minutes)" : null,
          ob.status === "failed" && !ob.login)}
        {step(ready, "Welcome package", ready ? (
          <span className="mt-1 flex flex-wrap gap-1.5">
            {ob.files.filter((f) => !f.print).map((f) => (
              <button key={f.path} onClick={() => open(f.path)} className="rounded-full border border-royal/40 px-2 py-0.5 text-[11px] font-semibold text-royal hover:bg-royal hover:text-white">
                {f.name.split(" - ").slice(1).join(" - ").replace(/\.pdf$/, "").replace(/ 2026-2027$/, "")}
              </button>
            ))}
          </span>) : null, ob.status === "failed" && ob.login !== null && !ready)}
        {step(tasks.length > 0, tasks.length ? <>Office tasks {tasks.map((t, i) => (
              <span key={t.code}>{i ? " · " : ""}<Link to={`/admin/tasks?task=${t.code}`} className="text-royal hover:underline">#{t.code}</Link>
                <span className="font-normal text-gray-500"> {t.code === ob.whatsapp_task_code ? "(WhatsApp groups)" : "(package, forms)"}{t.is_done ? " ✓" : ""}</span></span>))}</> : "Office tasks",
          tasks.length ? `${tasks[0].assigned_to} · due ${usDate(tasks[0].due_date)}` : null)}
        {step(ob.status === "draft_ready", "Gmail draft to the parent",
          ob.status === "draft_ready"
            ? <>Made {when(ob.draft_at)} — <a href="https://mail.google.com/mail/#drafts" target="_blank" rel="noreferrer" className="text-royal hover:underline">open the school Gmail → Drafts</a>, check it and press Send. Nothing is sent automatically.</>
            : ready ? "made within about 10 minutes by the school Gmail" : null)}
        {step(!!ob.filed_at, "Filed in OneDrive (records/17_Students)",
          ob.filed_at ? `${when(ob.filed_at)}${ob.login === "created" ? (ob.creds_saved_at ? " · login added to the credentials workbook" : " · login not in the workbook yet (open in Excel?)") : ""}` : ready ? "by your PC's hourly task" : null)}
      </ol>
      {msg && <p className="mt-3 text-xs text-gray-600">{msg}</p>}
    </section>
  );
}
