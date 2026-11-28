// How the page writes what the API gives. Nothing here computes a number:
// a number is written with the decimal mark of the language, a day with its month in words.

import type { Failed } from "./types";

export const failed = (value: unknown): value is Failed =>
  typeof value === "object" && value !== null && "error" in value;

export async function ask<T>(path: string, signal?: AbortSignal): Promise<T> {
  const answer = await fetch(path, { signal, cache: "no-store" });
  const body = await answer.json().catch(() => ({ error: `HTTP ${answer.status}` }));
  if (!answer.ok) throw new Error(body.error ?? `HTTP ${answer.status}`);
  return body as T;
}

const NUMBERS = new Map<string, Intl.NumberFormat>();
/** 10.7 as "10,7" in Italian, "10.7" in English: the digits the API gave, no more. */
export function number(value: number, locale: string): string {
  let format = NUMBERS.get(locale);
  if (!format) {
    format = new Intl.NumberFormat(locale, { maximumFractionDigits: 3, useGrouping: false });
    NUMBERS.set(locale, format);
  }
  return format.format(value);
}

const DAYS = new Map<string, Intl.DateTimeFormat>();
function days(locale: string, month: "long" | "short"): Intl.DateTimeFormat {
  const key = `${locale} ${month}`;
  let format = DAYS.get(key);
  if (!format) {
    // UTC, so the day is the one written by the API wherever the reader is.
    format = new Intl.DateTimeFormat(locale, { day: "numeric", month, year: "numeric", timeZone: "UTC" });
    DAYS.set(key, format);
  }
  return format;
}

/** "2026-11-28", as the API writes a day, as "28 novembre 2026". */
export const day = (iso: string, locale: string) => days(locale, "long").format(new Date(`${iso}T00:00:00Z`));

/** The same day, shorter, for the axis of a chart. */
export const shortDay = (iso: string, locale: string) =>
  days(locale, "short").format(new Date(`${iso}T00:00:00Z`));

/** "2026-11-28T15:09Z", as the API writes a time: the day in words and the time, in UTC as given. */
export const stamp = (iso: string, locale: string) => `${day(iso.slice(0, 10), locale)}, ${iso.slice(11, 16)} UTC`;
