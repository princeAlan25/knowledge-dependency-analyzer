/**
 * Join class names, dropping the absent ones.
 *
 * CSS module members are typed `string | undefined`, so composing them with template literals
 * puts "undefined" in the DOM when a name is misspelled. This drops those instead, which
 * fails visibly as missing styling rather than invisibly as a broken selector.
 */
export function cx(...parts: readonly (string | false | null | undefined)[]): string {
  return parts.filter((part): part is string => typeof part === "string" && part.length > 0).join(" ");
}
