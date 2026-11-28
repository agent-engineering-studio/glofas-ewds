import Demo from "@/components/Demo";
import { API, NO_ANSWER } from "@/lib/api";
import type { Lang } from "@/lib/i18n";
import type { Failed, PlaceData, Places } from "@/lib/types";

type Params = Promise<Record<string, string | string[] | undefined>>;

/** The first answer is asked here, on the server: the page arrives already written. */
async function read<T>(path: string): Promise<T | Failed> {
  try {
    const answer = await fetch(`${API()}${path}`, { cache: "no-store" });
    const body = await answer.json().catch(() => ({ error: `HTTP ${answer.status}` }));
    return answer.ok ? (body as T) : { error: body.error ?? `HTTP ${answer.status}` };
  } catch {
    return { error: NO_ANSWER };
  }
}

// Read when the page is asked for, not when it is built: one image, any municipality.
export default async function Page({ searchParams }: { searchParams: Params }) {
  const asked = await searchParams;
  const one = (name: string) => {
    const value = asked[name];
    return (Array.isArray(value) ? value[0] : value)?.trim() || null;
  };
  const lang: Lang = one("lang") === "en" ? "en" : "it";
  const wanted = one("place");
  const places = await read<Places>("/api/places");
  let id: string | null = null;
  let unknown: string | null = null;
  if (!("error" in places)) {
    const stored = places.places.some((place) => place.id === wanted);
    id = stored ? wanted : places.default;
    if (wanted && !stored) unknown = wanted.slice(0, 80);
  }
  const data = id ? await read<PlaceData>(`/api/place/${encodeURIComponent(id)}`) : null;
  return <Demo places={places} id={id} data={data} lang={lang} unknown={unknown} />;
}
