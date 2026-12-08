// tag::filters[]
// The filters each list offers, by class: a field's key, or a key ending `~` for "contains".
export const filters: Record<string, string[]> = {
  Author: ["label~"],
  Book: ["genre", "label~"],
};
// end::filters[]
