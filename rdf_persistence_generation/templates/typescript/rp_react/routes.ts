// The routes (react-layer D-4): the path templates of the classes the application serves, and what is made of
// a template and of an item's `id`. No React and no I/O here.

/** The path templates of one served class: the collection, the member, and the two optional sub-resources. */
export interface ResourceRoutes<P extends string = string> {
  collection: P;
  member: P;
  comments?: P;
  transitions?: P;
  referrers?: P;
  content?: P;
}

export type Resources = Record<string, ResourceRoutes>;

/** The registry of served classes by name; each path must be a path of `P`, the app's generated `paths`. */
export function defineResources<P extends object>(routes: Record<string, ResourceRoutes<keyof P & string>>): Resources {
  return routes;
}

/** A path template with `{aggregate_id}` given the id and any other `{name}` its value in `params`. */
export function fillPath(template: string, params: Record<string, string>, id?: string): string {
  return template.replace(/\{([^}]+)\}/g, (_match, name: string) => {
    const value = name === "aggregate_id" && id !== undefined ? id : params[name];
    if (value === undefined) throw new Error(`no value for {${name}} in ${template}`);
    return encodeURIComponent(value);
  });
}

/** An item's id: the last segment of its `id`, URI-decoded; a malformed escape keeps the raw segment. */
export function itemId(item: { id: string }): string {
  const path = item.id.split(/[?#]/, 1)[0] ?? "";
  const segment = path.split("/").filter((part) => part.length > 0).pop() ?? "";
  try {
    return decodeURIComponent(segment);
  } catch {
    return segment;
  }
}

/** The template of a class's sub-resource route; a class that names none is refused. */
export function subPath(routes: ResourceRoutes, name: "comments" | "transitions", className: string): string {
  const template = routes[name];
  if (template === undefined) throw new Error(`${className} has no ${name} route`);
  return template;
}
