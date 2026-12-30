// The rules of the planner. No page here, so tests can run them alone.
export type Priority = "high" | "normal" | "low";
export type Task = { id: string; title: string; subject: string; due: string; priority: Priority; done: boolean };
export type Show = "open" | "done" | "all";
export type Filter = { show: Show; subject: string; words: string };
export type Plan = { now: Task[]; before: { tasks: Task[]; what: string }[] };
export type Draft = { title: string; subject: string; due: string; priority: Priority };

export const PRIORITIES: Priority[] = ["high", "normal", "low"];
const STEPS_BACK = 30;
const DAY = 86_400_000;

/** A real day such as 2027-02-28. The 30th of February is refused, not moved to March. */
export function isDay(text: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return false;
  const date = new Date(text + "T00:00:00Z");
  return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === text && date.getUTCFullYear() >= 1900;
}

/** The day on this person's clock, not in London. */
export function today(now = new Date()): string {
  const two = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}

/** Whole days from one day to another. Counted in UTC, so a clock change does not matter. */
export const daysBetween = (from: string, to: string) => Math.round((Date.parse(to + "T00:00:00Z") - Date.parse(from + "T00:00:00Z")) / DAY);

const tidy = (text: string) => text.trim().replace(/\s+/g, " ");
const same = (a: string, b: string) => a.localeCompare(b, undefined, { sensitivity: "base" }) === 0;

/** What is wrong with a draft, by field. Empty if it can be saved. */
export function faults(draft: Draft, tasks: Task[], except = ""): Partial<Record<keyof Draft, string>> {
  const found: Partial<Record<keyof Draft, string>> = {};
  const title = tidy(draft.title), subject = tidy(draft.subject);
  if (!title) found.title = "Write what you want to do.";
  else if (title.length > 120) found.title = "Use at most 120 letters.";
  if (!subject) found.subject = "Name the subject.";
  else if (subject.length > 40) found.subject = "Use at most 40 letters.";
  if (!isDay(draft.due)) found.due = "Choose a real day.";
  if (!Object.keys(found).length && tasks.some((t) => t.id !== except && !t.done && same(t.title, title) && same(t.subject, subject) && t.due === draft.due)) found.title = "This task is already in the plan.";
  return found;
}

const step = (plan: Plan, now: Task[], what: string): Plan => ({ now, before: [...plan.before, { tasks: plan.now, what }].slice(-STEPS_BACK) });

export function add(plan: Plan, draft: Draft, id: string): Plan {
  if (Object.keys(faults(draft, plan.now)).length || plan.now.some((t) => t.id === id)) return plan;
  const known = plan.now.find((t) => same(t.subject, tidy(draft.subject)));
  return step(plan, [...plan.now, { id, title: tidy(draft.title), subject: known?.subject ?? tidy(draft.subject), due: draft.due, priority: draft.priority, done: false }], "Added");
}
/** Another open task that says the same. */
const twin = (tasks: Task[], task: Task) => tasks.some((t) => t.id !== task.id && !t.done && same(t.title, task.title) && same(t.subject, task.subject) && t.due === task.due);
/** A finished task cannot be opened again while the same one is open. */
export const canToggle = (plan: Plan, id: string) => { const task = plan.now.find((t) => t.id === id); return !!task && !(task.done && twin(plan.now, task)); };
export function toggle(plan: Plan, id: string): Plan {
  const task = plan.now.find((t) => t.id === id);
  return task && canToggle(plan, id) ? step(plan, plan.now.map((t) => (t.id === id ? { ...t, done: !t.done } : t)), task.done ? "Opened again" : "Finished") : plan;
}
export function remove(plan: Plan, id: string): Plan {
  return plan.now.some((t) => t.id === id) ? step(plan, plan.now.filter((t) => t.id !== id), "Deleted") : plan;
}
export function clearDone(plan: Plan): Plan {
  return plan.now.some((t) => t.done) ? step(plan, plan.now.filter((t) => !t.done), "Cleared the finished ones") : plan;
}
export function undo(plan: Plan): Plan {
  const last = plan.before.at(-1);
  return last ? { now: last.tasks, before: plan.before.slice(0, -1) } : plan;
}

/** The examples as one step, so that one undo takes them all back. */
export const fill = (plan: Plan, day: string): Plan => plan.now.length ? plan : step(plan, samples(day).map((s, i) => ({ ...s, id: `sample-${i}` })), "Added examples");

export const subjects = (tasks: Task[]) => [...new Set(tasks.map((t) => t.subject))].sort((a, b) => a.localeCompare(b));

export function visible(tasks: Task[], filter: Filter): Task[] {
  const words = filter.words.trim().toLocaleLowerCase();
  return tasks
    .filter((t) => (filter.show === "all" || t.done === (filter.show === "done")) && (!filter.subject || t.subject === filter.subject) && (!words || `${t.title} ${t.subject}`.toLocaleLowerCase().includes(words)))
    .sort((a, b) => a.due.localeCompare(b.due) || PRIORITIES.indexOf(a.priority) - PRIORITIES.indexOf(b.priority) || a.title.localeCompare(b.title));
}

export type Group = { name: string; tasks: Task[] };
export function groups(tasks: Task[], day: string): Group[] {
  const names = ["Late", "Today", "Next 7 days", "Later", "Finished"];
  const of = (t: Task) => { const n = daysBetween(day, t.due); return t.done ? 4 : n < 0 ? 0 : n === 0 ? 1 : n <= 7 ? 2 : 3; };
  return names.map((name, i) => ({ name, tasks: tasks.filter((t) => of(t) === i) })).filter((g) => g.tasks.length);
}

/** Reads what was saved. Good tasks survive a bad one next to them. `lost` counts what could not be read. */
export function read(text: string | null): { tasks: Task[]; lost: number } {
  if (text === null) return { tasks: [], lost: 0 };
  let data: unknown;
  try { data = JSON.parse(text); } catch { return { tasks: [], lost: 1 }; }
  const list = (data as { version?: number; tasks?: unknown })?.tasks;
  if (!Array.isArray(list)) return { tasks: [], lost: 1 };
  const tasks: Task[] = [], seen = new Set<string>();
  for (const t of list as Partial<Task>[]) {
    const good = t && typeof t.id === "string" && !seen.has(t.id) && typeof t.title === "string" && t.title.trim() && typeof t.subject === "string" && t.subject.trim() && typeof t.due === "string" && isDay(t.due) && PRIORITIES.includes(t.priority as Priority) && typeof t.done === "boolean";
    if (good) { seen.add(t.id!); tasks.push({ id: t.id!, title: t.title!, subject: t.subject!, due: t.due!, priority: t.priority!, done: t.done! }); }
  }
  return { tasks, lost: list.length - tasks.length };
}
export const write = (tasks: Task[]) => JSON.stringify({ version: 1, tasks });

/** Something to look at in an empty plan. */
export function samples(day: string): Omit<Task, "id">[] {
  const at = (n: number) => new Date(Date.parse(day + "T00:00:00Z") + n * DAY).toISOString().slice(0, 10);
  return [
    { title: "Read chapter 4 and mark what is unclear", subject: "History", due: at(-1), priority: "normal", done: false },
    { title: "Practice fractions, 20 minutes", subject: "Mathematics", due: at(0), priority: "high", done: false },
    { title: "Learn the 15 new words", subject: "Spanish", due: at(2), priority: "normal", done: false },
    { title: "Draw the water cycle", subject: "Science", due: at(6), priority: "low", done: false },
    { title: "Practice test, chapters 1 to 4", subject: "History", due: at(16), priority: "high", done: false },
    { title: "Buy a new notebook", subject: "Science", due: at(-2), priority: "low", done: true },
  ];
}
