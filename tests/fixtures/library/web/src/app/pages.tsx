// tag::imports[]
import { Link, useNavigate, useParams, useSearchParams } from "react-router";

import {
  Discussion,
  ResourceDetail,
  ResourceForm,
  ResourceList,
  Transitions,
  listStateFromSearch,
  listStateToSearch,
  useResource,
} from "../domain/generated/rp_react";
import type { ListState, Resources } from "../domain/generated/rp_react";
// end::imports[]

// tag::config[]
/** A link to a page of the library: `to` is below `/libraries/{t}/`, and `{id}` stands for the open member's id. */
export interface PageLink {
  label: string;
  to: string;
}

/** The pages the generic ones link to; the app names them (the generic pages know no class). */
export interface Links {
  app?: PageLink[];
  list?: Record<string, PageLink[]>;
  detail?: Record<string, PageLink[]>;
}

/** What the generic pages need of the app: its registry, its filters by class, its extra links. */
export interface AppConfig {
  resources: Resources;
  filters: Record<string, string[]>;
  links: Links;
}
// end::config[]

// tag::segment[]
/** The URL segment of a class: the last segment of its collection path. */
export function segmentOf(resources: Resources, className: string): string {
  return resources[className]?.collection.split("/").pop() ?? "";
}

export function libraryPath(t: string | undefined, below = ""): string {
  return `/libraries/${t ?? ""}/${below}`;
}

function useCurrent(app: AppConfig) {
  const { t, className: segment, id } = useParams();
  const className = Object.keys(app.resources).find((name) => segmentOf(app.resources, name) === segment);
  const base = libraryPath(t, segment);
  const open = useNavigate();
  const onOpen = (name: string, memberId: string) => open(libraryPath(t, `${segmentOf(app.resources, name)}/${memberId}`));
  return { className, base, id, open, onOpen };
}

function LinkList({ links, id }: { links: PageLink[]; id?: string }) {
  const { t } = useParams();
  return (
    <>
      {links.map(({ label, to }) => (
        <Link key={to} to={libraryPath(t, to.replace("{id}", id ?? ""))}>
          {label}
        </Link>
      ))}
    </>
  );
}

export function Home() {
  return <h1>Choose a class</h1>;
}

function Unknown() {
  return <p role="alert">There is no such page.</p>;
}
// end::segment[]

// tag::list[]
export function ListPage({ app }: { app: AppConfig }) {
  const { className, base, onOpen } = useCurrent(app);
  const [search, setSearch] = useSearchParams();
  if (className === undefined) return <Unknown />;
  const onState = (state: ListState) => setSearch(listStateToSearch(state));
  return (
    <>
      <h1>{className}</h1>
      <p>
        <Link to={`${base}/new`}>New</Link>
        <LinkList links={app.links.list?.[className] ?? []} />
      </p>
      <ResourceList
        className={className}
        state={listStateFromSearch(search.toString())}
        onState={onState}
        onOpen={onOpen}
        filters={app.filters[className] ?? []}
      />
    </>
  );
}
// end::list[]

// tag::new[]
export function NewPage({ app }: { app: AppConfig }) {
  const { className, base, open } = useCurrent(app);
  if (className === undefined) return <Unknown />;
  return (
    <>
      <h1>{`New ${className}`}</h1>
      <ResourceForm className={className} onCreated={(id) => open(`${base}/${id}`)} onCancel={() => open(base)} />
    </>
  );
}
// end::new[]

// tag::detail[]
function Heading({ className, id, prefix = "" }: { className: string; id: string; prefix?: string }) {
  const label = useResource(className, id).body?.label;
  return <h1>{`${prefix}${typeof label === "string" ? label : id}`}</h1>;
}

export function DetailPage({ app }: { app: AppConfig }) {
  const { className, base, id, open, onOpen } = useCurrent(app);
  if (className === undefined || id === undefined) return <Unknown />;
  return (
    <>
      <Heading className={className} id={id} />
      <p>
        <LinkList links={app.links.detail?.[className] ?? []} id={id} />
      </p>
      <ResourceDetail className={className} id={id} onOpen={onOpen} onEdit={() => open(`${base}/${id}/edit`)} onDeleted={() => open(base)} />
      <Transitions className={className} id={id} />
      <Discussion className={className} id={id} />
    </>
  );
}
// end::detail[]

// tag::edit[]
export function EditPage({ app }: { app: AppConfig }) {
  const { className, base, id, open } = useCurrent(app);
  if (className === undefined || id === undefined) return <Unknown />;
  return (
    <>
      <Heading className={className} id={id} prefix="Edit " />
      <ResourceForm className={className} id={id} onSaved={() => open(`${base}/${id}`)} onCancel={() => open(`${base}/${id}`)} />
    </>
  );
}
// end::edit[]
