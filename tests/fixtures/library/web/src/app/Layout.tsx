// tag::layout[]
import { Link, NavLink, Outlet, useParams } from "react-router";

import { useLiveRefresh } from "../domain/generated/rp_react";
import { libraryPath, segmentOf } from "./pages";
import type { AppConfig } from "./pages";

/** The frame of a library's pages: a navigation of the registered classes, the live status, the page. */
export function Layout({ app }: { app: AppConfig }) {
  const { t } = useParams();
  const live = useLiveRefresh();
  return (
    <>
      <header>
        <nav aria-label="Classes">
          <ul>
            {Object.keys(app.resources).map((name) => (
              <li key={name}>
                <NavLink to={libraryPath(t, segmentOf(app.resources, name))}>{name}</NavLink>
              </li>
            ))}
          </ul>
        </nav>
        {app.links.app && (
          <nav aria-label="Tools">
            {app.links.app.map(({ label, to }) => (
              <Link key={to} to={libraryPath(t, to)}>
                {label}
              </Link>
            ))}
          </nav>
        )}
        {live === "offline" && <p role="status">Live updates are off</p>}
      </header>
      <main>
        <Outlet />
      </main>
    </>
  );
}
// end::layout[]
