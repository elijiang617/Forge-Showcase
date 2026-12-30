import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import * as P from "./plan.ts";

const KEY = "study-planner";
const COLORS = ["#2f6fb0", "#b4532a", "#2d7d58", "#8a4aa3", "#9a7110", "#b03060", "#3b7d86", "#5b5fc0"];
const day = (text: string) => new Date(text + "T00:00:00").toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: text.slice(0, 4) === P.today().slice(0, 4) ? undefined : "numeric" });

function when(task: P.Task, now: string) {
  const n = P.daysBetween(now, task.due);
  if (task.done) return day(task.due);
  return n === 0 ? "Today" : n === 1 ? "Tomorrow" : n === -1 ? "Yesterday" : n < 0 ? `${-n} days late` : n <= 7 ? `In ${n} days` : day(task.due);
}

/** What is saved. `held`: a damaged part could not be copied, so nothing is saved over it until the person agrees. */
function load() {
  let text: string | null;
  try { text = localStorage.getItem(KEY); } catch { return { text: null, tasks: [], held: false, note: "This browser does not allow saving. The plan is lost when you close the page." }; }
  const found = P.read(text), lost = `${found.lost} saved ${found.lost === 1 ? "entry" : "entries"} could not be read.`;
  if (!found.lost || !text) return { text, tasks: found.tasks, held: false, note: "" };
  try { localStorage.setItem(KEY + "-unreadable", text); return { text, tasks: found.tasks, held: false, note: `${lost} A copy was kept in this browser.` }; } // nothing is thrown away
  catch { return { text, tasks: found.tasks, held: true, note: `${lost} There is no room for a copy, so nothing new is saved.` }; }
}

export function App() {
  const [first] = useState(load);
  const [plan, show] = useState<P.Plan>({ now: first.tasks, before: [] });
  const [note, setNote] = useState(first.note);
  const [held, setHeld] = useState(first.held);
  const own = useRef({ plan, text: first.text }), next = useRef<string | null>(null); // `text` is what this window saw in the storage last
  const [filter, setFilter] = useState<P.Filter>({ show: "open", subject: "", words: "" });
  const [now, setNow] = useState(P.today());

  /** Takes over what another window saved. An older step back would undo its work too, so there is none. Nothing is written here. */
  function catchUp() {
    let text: string | null = null;
    try { text = localStorage.getItem(KEY); } catch { return; }
    if (text === null || text === own.current.text) return;
    const found = P.read(text);
    if (found.lost) return;
    own.current = { plan: { now: found.tasks, before: [] }, text };
    show(own.current.plan);
  }
  function save(tasks: P.Task[]) {
    const text = P.write(tasks);
    try { localStorage.setItem(KEY, text); own.current.text = text; setNote(""); } catch { setNote("This could not be saved. The browser's storage is full or turned off."); }
  }
  /** Every change begins with the newest plan, so two windows never save an old one over a new one. */
  function setPlan(step: (plan: P.Plan) => P.Plan) {
    catchUp();
    const now = step(own.current.plan);
    if (now === own.current.plan) return;
    own.current.plan = now;
    show(now);
    if (!held) save(now.now);
  }
  useEffect(() => {
    const other = (e: StorageEvent) => { if (e.key === KEY) catchUp(); };
    addEventListener("storage", other);
    return () => removeEventListener("storage", other);
  }, []);
  useEffect(() => { // the row with the focus is gone: go to the next one, so that a keyboard does not start from the top
    if (next.current !== null && document.activeElement === document.body) (document.getElementById(next.current) ?? document.querySelector<HTMLElement>(".tabs [aria-pressed=true]"))?.focus();
    next.current = null;
  }, [plan]);
  useEffect(() => { // a plan left open over night must know the new day
    const timer = setInterval(() => setNow(P.today()), 30_000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "z" && !(e.target instanceof HTMLInputElement && e.target.type !== "checkbox")) { e.preventDefault(); setPlan(P.undo); }
    };
    addEventListener("keydown", key);
    return () => removeEventListener("keydown", key);
  }, []);

  const all = P.subjects(plan.now), color = (s: string) => COLORS[all.indexOf(s) % COLORS.length];
  const seen = P.visible(plan.now, all.includes(filter.subject) ? filter : { ...filter, subject: "" });
  const open = plan.now.filter((t) => !t.done), late = open.filter((t) => t.due < now).length, due = open.filter((t) => t.due === now).length;
  const last = plan.before.at(-1), shown = P.groups(seen, now).flatMap((g) => g.tasks), box = (id: string) => "task-" + id;
  const after = (id: string) => { const i = shown.findIndex((t) => t.id === id), near = shown[i + 1] ?? shown[i - 1]; next.current = near ? box(near.id) : ""; };
  function toggle(t: P.Task) {
    after(t.id);
    setPlan((p) => P.toggle(p, t.id));
    if (t.done && !P.canToggle(own.current.plan, t.id)) setNote(`“${t.title}” is already open in the plan.`);
  }

  return (
    <main>
      <header>
        <h1>Study planner</h1>
        <p>{day(now)}: {due} due today{late ? `, ${late} late` : ""}, {open.length} open</p>
      </header>
      {note && <p className="note" role="alert">{note} {held && <button onClick={() => { setHeld(false); save(own.current.plan.now); }}>Save without the unreadable part</button>} <button onClick={() => setNote("")}>Close</button></p>}
      <New tasks={plan.now} now={now} subjects={all} onAdd={(draft) => { setPlan((p) => P.add(p, draft, crypto.randomUUID())); setFilter((f) => ({ ...f, show: f.show === "done" ? "open" : f.show, subject: "", words: "" })); }} />
      <section aria-label="Your plan">
        <div className="tools">
          <div role="group" aria-label="Show" className="tabs">
            {(["open", "done", "all"] as P.Show[]).map((s) => <button key={s} aria-pressed={filter.show === s} onClick={() => setFilter({ ...filter, show: s })}>{{ open: "Open", done: "Finished", all: "All" }[s]}</button>)}
          </div>
          <select aria-label="Subject" value={all.includes(filter.subject) ? filter.subject : ""} onChange={(e) => setFilter({ ...filter, subject: e.target.value })}>
            <option value="">All subjects</option>
            {all.map((s) => <option key={s}>{s}</option>)}
          </select>
          <input type="search" aria-label="Search" placeholder="Search" value={filter.words} onChange={(e) => setFilter({ ...filter, words: e.target.value })} />
        </div>
        {P.groups(seen, now).map((g) => (
          <div key={g.name} className={"group " + g.name.toLowerCase().replaceAll(" ", "-")}>
            <h2>{g.name} <span>{g.tasks.length}</span></h2>
            <ul>
              {g.tasks.map((t) => (
                <li key={t.id} className={t.done ? "done" : ""} style={{ borderLeftColor: color(t.subject) }}>
                  <label>
                    <input type="checkbox" id={box(t.id)} checked={t.done} onChange={() => toggle(t)} />
                    <span><b>{t.title}</b><small>{t.subject}, {when(t, now)}{t.priority === "normal" ? "" : `, ${t.priority} priority`}</small></span>
                  </label>
                  {t.priority === "high" && !t.done && <em aria-hidden="true">!</em>}
                  <button className="quiet" aria-label={`Delete ${t.title}`} onClick={() => { after(t.id); setPlan((p) => P.remove(p, t.id)); }}>Delete</button>
                </li>
              ))}
            </ul>
          </div>
        ))}
        {!seen.length && (plan.now.length
          ? <p className="empty">{filter.words || filter.subject ? "Nothing fits this search." : filter.show === "open" ? "Everything is finished." : "Nothing is finished yet."}</p>
          : <div className="empty"><p>Your plan is empty. Add your first task above.</p><button onClick={() => setPlan((p) => P.fill(p, now))}>Show me an example</button></div>)}
      </section>
      <footer>
        <p role="status">{last ? last.what + "." : "Saved in this browser only."}</p>
        <button disabled={!last} onClick={() => setPlan(P.undo)}>Undo</button>
        {plan.now.some((t) => t.done) && <button onClick={() => setPlan(P.clearDone)}>Clear finished</button>}
      </footer>
    </main>
  );
}

function New({ tasks, now, subjects, onAdd }: { tasks: P.Task[]; now: string; subjects: string[]; onAdd: (draft: P.Draft) => void }) {
  const empty: P.Draft = { title: "", subject: "", due: now, priority: "normal" };
  const [draft, setDraft] = useState(empty);
  const [faults, setFaults] = useState<ReturnType<typeof P.faults>>({});
  const title = useRef<HTMLInputElement>(null), id = useId(), chosen = useRef(false);
  useEffect(() => { if (!chosen.current) setDraft((d) => ({ ...d, due: now })); }, [now]); // the offered day moves on after midnight, a chosen one does not
  const change = (part: Partial<P.Draft>) => { setDraft({ ...draft, ...part }); setFaults({}); };

  function save(e: FormEvent) {
    e.preventDefault();
    const found = P.faults(draft, tasks);
    setFaults(found);
    if (Object.keys(found).length) { document.getElementById(`${id}-${Object.keys(found)[0]}`)?.focus(); return; }
    onAdd(draft);
    setDraft({ ...empty, subject: draft.subject, due: draft.due });
    title.current?.focus();
  }
  const field = (name: keyof P.Draft) => ({ id: `${id}-${name}`, "aria-invalid": !!faults[name], "aria-describedby": faults[name] ? `${id}-${name}-fault` : undefined });
  const fault = (name: keyof P.Draft) => faults[name] && <span className="fault" id={`${id}-${name}-fault`}>{faults[name]}</span>;

  return (
    <form onSubmit={save} noValidate aria-label="New task">
      <label className="wide">Task<input ref={title} {...field("title")} value={draft.title} onChange={(e) => change({ title: e.target.value })} placeholder="What do you want to do?" />{fault("title")}</label>
      <label>Subject<input {...field("subject")} list={id + "-list"} value={draft.subject} onChange={(e) => change({ subject: e.target.value })} />{fault("subject")}</label>
      <datalist id={id + "-list"}>{subjects.map((s) => <option key={s} value={s} />)}</datalist>
      <label>Due<input type="date" {...field("due")} value={draft.due} onChange={(e) => { chosen.current = true; change({ due: e.target.value }); }} />{fault("due")}</label>
      <label>Priority<select value={draft.priority} onChange={(e) => change({ priority: e.target.value as P.Priority })}>{P.PRIORITIES.map((p) => <option key={p} value={p}>{p[0].toUpperCase() + p.slice(1)}</option>)}</select></label>
      <button className="add">Add</button>
    </form>
  );
}
