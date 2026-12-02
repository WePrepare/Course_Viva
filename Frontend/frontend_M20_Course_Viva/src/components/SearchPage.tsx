/**
 * Search: courses by code, title or syllabus, and the pages of material that
 * mention the words — with the page number, so the hit can be checked.
 */

import { Fragment, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { EmptyState, ErrorNote, Icon, PageHeader, SkeletonRows } from "@ai/core";

import { useCampus, useSearch, useTree } from "../api";
import { KIND_LABEL, ROOT, campusFor, paths, splitCourseId } from "../ui/bits";

/** The filters a search keeps when it is run again (FR-20.9). */
const FILTERS = ["campus", "programme", "semester", "course"] as const;

export function SearchBox({ initial = "" }: { initial?: string }) {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [q, setQ] = useState(initial);
  useEffect(() => setQ(initial), [initial]);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (q.trim().length < 2) return;
    const next = new URLSearchParams({ q: q.trim() });
    for (const key of FILTERS) {
      const value = params.get(key);
      if (value) next.set(key, value);
    }
    navigate(`${ROOT}/search?${next.toString()}`);
  }

  return (
    <form onSubmit={submit} role="search" className="flex max-w-2xl gap-2">
      <label className="relative flex-1">
        <span className="sr-only">Search courses and material</span>
        <Icon name="search" size={16} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-ink-faint" />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="A course code, a title, or a topic: 23CSE201, page replacement…"
          className="w-full rounded-lg border border-line bg-surface py-2.5 pr-3 pl-9 text-sm text-ink placeholder:text-ink-faint"
        />
      </label>
      <button type="submit" className="rounded-lg bg-brand px-4 text-sm font-medium text-on-brand hover:bg-brand-hover">
        Search
      </button>
    </form>
  );
}

/** FTS5 wraps the matched words in [ and ]: show them, never inject HTML. */
function Snippet({ text }: { text: string }) {
  const parts = text.split(/(\[[^\]]*\])/g);
  return (
    <>
      {parts.map((part, i) =>
        part.startsWith("[") && part.endsWith("]") ? (
          <mark key={i} className="hit text-ink">
            {part.slice(1, -1)}
          </mark>
        ) : (
          <Fragment key={i}>{part}</Fragment>
        ),
      )}
    </>
  );
}

function courseLink(courseId: string, campuses: string[]): string | null {
  const campus = campusFor(campuses);
  if (!campus) return null;
  const { programme, year, code } = splitCourseId(courseId);
  return paths.course(campus, programme, year, code);
}

const SELECT = "rounded-lg border border-line bg-surface px-2.5 py-1.5 text-sm text-ink";
const FILTER_LABEL = "flex items-center gap-1.5 text-xs text-ink-soft";

function BranchFilter({ campus, value, onChange }: { campus: string; value: string; onChange: (v: string) => void }) {
  const view = useCampus(campus);
  return (
    <label className={FILTER_LABEL}>
      Branch
      {/* Branch names run long ("Artificial Intelligence (AI) and Data Science…"):
          held to a width, so the semester stays on the same line. */}
      <select value={value} onChange={(e) => onChange(e.target.value)} className={`${SELECT} w-64 truncate`}>
        <option value="">Any branch</option>
        {(view.data?.programmes ?? []).map((p) => (
          <option key={p.id} value={p.id}>
            {p.short} · {p.name}
          </option>
        ))}
      </select>
    </label>
  );
}

/** FR-20.9: campus, then the branches that campus runs, and a semester. */
function Filters() {
  const [params, setParams] = useSearchParams();
  const tree = useTree();
  const campus = params.get("campus") ?? "";
  const programme = params.get("programme") ?? "";
  const semester = params.get("semester") ?? "";
  const course = params.get("course") ?? "";

  function set(key: (typeof FILTERS)[number], value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    // A branch belongs to a campus: a new campus starts its branch afresh.
    if (key === "campus") next.delete("programme");
    setParams(next, { replace: true });
  }

  function clear() {
    const next = new URLSearchParams();
    const q = params.get("q");
    if (q) next.set("q", q);
    setParams(next, { replace: true });
  }

  return (
    <div className="flex flex-wrap items-center gap-3" role="group" aria-label="Filter the results">
      <label className={FILTER_LABEL}>
        Campus
        <select value={campus} onChange={(e) => set("campus", e.target.value)} className={SELECT}>
          <option value="">Any campus</option>
          {(tree.data?.campuses ?? []).map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </label>
      {campus && <BranchFilter campus={campus} value={programme} onChange={(v) => set("programme", v)} />}
      <label className={FILTER_LABEL}>
        Semester
        <select value={semester} onChange={(e) => set("semester", e.target.value)} className={SELECT}>
          <option value="">Any semester</option>
          {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => (
            <option key={n} value={String(n)}>
              {n}
            </option>
          ))}
        </select>
      </label>
      {course && (
        <button
          type="button"
          onClick={() => set("course", "")}
          className="inline-flex items-center gap-1 rounded-full border border-line bg-surface-sunken px-2.5 py-1 text-xs text-ink"
          title="Search every course again"
        >
          Only in <span className="code">{splitCourseId(course).code}</span>
          <Icon name="close" size={12} />
        </button>
      )}
      {(campus || programme || semester || course) && (
        <button type="button" onClick={clear} className="text-xs text-ink-soft underline hover:text-ink">
          Clear filters
        </button>
      )}
    </div>
  );
}

export function SearchPage() {
  const [params] = useSearchParams();
  const q = params.get("q") ?? "";
  const filters = {
    campus: params.get("campus") ?? "",
    programme: params.get("programme") ?? "",
    semester: params.get("semester") ?? "",
    course: params.get("course") ?? "",
  };
  const filtered = Boolean(filters.campus || filters.programme || filters.semester || filters.course);
  const found = useSearch(q, filters);
  const data = found.data;

  return (
    <div className="space-y-6">
      <PageHeader title="Search" subtitle="Courses across every campus and branch, and the pages of material that mention your words." />
      <SearchBox initial={q} />
      <Filters />

      {q.trim().length < 2 ? null : found.isPending ? (
        <SkeletonRows label="Searching" rows={5} />
      ) : found.isError ? (
        <ErrorNote message="The search did not run." onRetry={() => found.refetch()} />
      ) : data && !data.courses.length && !data.pages.length ? (
        <EmptyState title={`Nothing matches "${q}"${filtered ? " with these filters" : ""}`}>
          {filtered
            ? "Try clearing a filter: the match may be in another campus, branch or semester."
            : "Try a course code (23CSE201), part of a title, or one word from the syllabus."}
        </EmptyState>
      ) : data ? (
        <div className="grid gap-8 lg:grid-cols-2">
          <section aria-labelledby="hits-courses">
            <h2 id="hits-courses" className="eyebrow mb-3">
              Courses · {data.courses.length}
            </h2>
            <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
              {data.courses.map((c) => {
                const to = courseLink(c.id, c.campuses);
                const body = (
                  <>
                    <span className="code mr-3 text-ink-soft">{c.code}</span>
                    <span className="font-medium text-ink">{c.title}</span>
                    <span className="mt-0.5 block text-xs text-ink-faint" title={c.programme}>
                      <span className="code font-medium text-ink-soft">{c.short}</span> · {c.year}
                      {c.semester ? ` · semester ${c.semester}` : " · elective"}
                      {c.match === "syllabus" && " · its syllabus mentions it"}
                    </span>
                  </>
                );
                return (
                  <li key={c.id}>
                    {to ? (
                      <Link to={to} className="block px-4 py-3 hover:bg-surface-sunken">
                        {body}
                      </Link>
                    ) : (
                      <div className="px-4 py-3">{body}</div>
                    )}
                  </li>
                );
              })}
              {!data.courses.length && <li className="px-4 py-3 text-sm text-ink-faint">No course matches.</li>}
            </ul>
          </section>

          <section aria-labelledby="hits-pages">
            <h2 id="hits-pages" className="eyebrow mb-3">
              In the material · {data.pages.length}
            </h2>
            <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
              {data.pages.map((p) => {
                const to = courseLink(p.course_id, p.campuses);
                return (
                  <li key={`${p.material_id}-${p.page}`} className="px-4 py-3">
                    <p className="text-sm">
                      {to ? (
                        <Link to={to} className="font-medium text-ink hover:text-brand">
                          {p.title}
                        </Link>
                      ) : (
                        <span className="font-medium text-ink">{p.title}</span>
                      )}
                      <span className="code ml-2 text-ink-faint">p. {p.page}</span>
                    </p>
                    <p className="mt-0.5 text-xs text-ink-faint">
                      {KIND_LABEL[p.kind]} · {p.course}
                    </p>
                    <p className="mt-1.5 text-sm text-ink-soft">
                      <Snippet text={p.snippet} />
                    </p>
                  </li>
                );
              })}
              {!data.pages.length && (
                <li className="px-4 py-3 text-sm text-ink-faint">
                  No page of material mentions it yet.
                </li>
              )}
            </ul>
          </section>
        </div>
      ) : null}
    </div>
  );
}
