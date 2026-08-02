/**
 * Narrowing `unknown` from the network into the shapes this codebase declares.
 *
 * The alternative is casting the response to its interface and trusting it. That trust is
 * misplaced for the same reason the backend validates at its own boundary: a field that
 * arrives missing or renamed then travels as `undefined` until something far away renders
 * "NaN" or a blank posterior, and the reader blames the model rather than the transport.
 * Failing here names the field and the endpoint instead.
 */

export class MalformedResponseError extends Error {
  constructor(readonly path: string, expected: string) {
    super(`${path}: expected ${expected}`);
    this.name = "MalformedResponseError";
  }
}

export function asRecord(value: unknown, path: string): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new MalformedResponseError(path, "an object");
  }
  return value as Record<string, unknown>;
}

export function asString(value: unknown, path: string): string {
  if (typeof value !== "string") throw new MalformedResponseError(path, "a string");
  return value;
}

export function asNumber(value: unknown, path: string): number {
  if (typeof value !== "number" || Number.isNaN(value)) {
    throw new MalformedResponseError(path, "a number");
  }
  return value;
}

export function asBoolean(value: unknown, path: string): boolean {
  if (typeof value !== "boolean") throw new MalformedResponseError(path, "a boolean");
  return value;
}

export function asArray(value: unknown, path: string): unknown[] {
  if (!Array.isArray(value)) throw new MalformedResponseError(path, "an array");
  return value;
}

export function asStringArray(value: unknown, path: string): string[] {
  return asArray(value, path).map((item, index) => asString(item, `${path}[${String(index)}]`));
}

export function asNullableString(value: unknown, path: string): string | null {
  return value === null ? null : asString(value, path);
}

/**
 * A string constrained to a known set.
 *
 * Rejecting an unexpected value rather than widening to `string` means a new evidence source
 * added on the backend shows up here as a loud failure instead of silently falling through
 * whatever `switch` renders it.
 */
export function asOneOf<const T extends readonly string[]>(
  value: unknown,
  allowed: T,
  path: string,
): T[number] {
  const found = asString(value, path);
  if (!allowed.includes(found)) {
    throw new MalformedResponseError(path, `one of ${allowed.join(", ")}`);
  }
  return found;
}
