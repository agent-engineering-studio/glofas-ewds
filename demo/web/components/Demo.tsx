"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ForecastChart, HistoryChart } from "@/components/Charts";
import { ask, day, failed, number, stamp } from "@/lib/format";
import { LANGS, LangContext, TEXT, useText, type Lang } from "@/lib/i18n";
import type { Discharge, Failed, Forecast, PlaceData, Places, River } from "@/lib/types";

const REPOSITORY = "https://github.com/agent-engineering-studio/glofas-ewds";
// Older than this, the banner of the age becomes a warning.
const FORECAST_OLD_DAYS = 1;
const DISCHARGE_OLD_DAYS = 3;

type Props = {
  places: Places | Failed;
  /** The place the page opens on, already read on the server. */
  id: string | null;
  data: PlaceData | Failed | null;
  lang: Lang;
  /** A place asked for in the address that is not in the store. */
  unknown: string | null;
};

const known = (value: number | null | undefined): value is number =>
  typeof value === "number" && Number.isFinite(value);

/** A value with its unit, or "not known": a null is never written as a zero. */
function Flow({ value }: { value: number | null | undefined }) {
  const t = useText();
  return known(value) ? (
    <>
      {number(value, t.locale)} {t.unit}
    </>
  ) : (
    <>{t.notKnown}</>
  );
}

/** Where a flow stands against the official thresholds of the model, in the words of the page. */
function useReturnPeriod() {
  const t = useText();
  return (years: number | null, below: boolean | null | undefined) => {
    if (known(years)) return t.above(number(years, t.locale));
    // "Below" is said only when the API says so: anything else is not known.
    return below === true ? t.below2 : t.notKnown;
  };
}

function Age({ discharge, forecast, today }: { discharge: Discharge | null; forecast: Forecast | null; today: string }) {
  const t = useText();
  const days = (n: number) => t.days(number(n, t.locale), n === 1);
  const forecastAge = forecast?.age_days ?? null;
  const dischargeAge = discharge?.age_days ?? null;
  const forecastOld = known(forecastAge) && forecastAge > FORECAST_OLD_DAYS;
  const dischargeOld = known(dischargeAge) && dischargeAge > DISCHARGE_OLD_DAYS;
  const stale = forecastOld || dischargeOld;
  return (
    <section
      className={stale ? "alert alert-warning age" : "alert alert-info age"}
      aria-labelledby="age-title"
      role={stale ? "alert" : undefined}
    >
      <h2 id="age-title" className="alert-heading h5">
        {stale ? t.ageStale : t.ageTitle}
      </h2>
      {forecastOld && <p className="age-old">{t.forecastOld(days(forecastAge))}</p>}
      {dischargeOld && <p className="age-old">{t.dischargeOld(days(dischargeAge))}</p>}
      <p>
        {forecast?.run && known(forecastAge)
          ? t.forecastRun(day(forecast.run, t.locale), days(forecastAge))
          : t.noForecastStored}
      </p>
      <p>
        {discharge?.day && known(dischargeAge)
          ? t.lastDischarge(day(discharge.day, t.locale), days(dischargeAge))
          : t.noDischargeStored}
      </p>
      <p className="quiet mb-0">{t.todayIs(day(today, t.locale))}</p>
    </section>
  );
}

function TrustBlock({ river }: { river: River }) {
  const t = useText();
  const n = (value: number) => number(value, t.locale);
  const { trust } = river;
  const record = trust.track_record;
  const long = record?.by_kind.long;
  const flash = record?.by_kind.flash;
  return (
    <div className="trust">
      <h3 className="h6">{t.trust}</h3>
      <p className="trust-level">
        <span className={`dot ${trust.level}`} aria-hidden />
        {t.levels[trust.level] ?? trust.level}
      </p>
      {trust.reasons.length > 0 && (
        <>
          <p className="label">{t.why}</p>
          <ul>
            {trust.reasons.map((reason) => (
              <li key={reason.key}>{t.reasons[reason.key] ?? reason.text}</li>
            ))}
          </ul>
        </>
      )}
      {river.river &&
        (record ? (
          <p>
            {t.trackRecord(n(record.seen), n(record.known_floods))}
            {long && flash ? t.byKind(n(long.seen), n(long.known_floods), n(flash.seen), n(flash.known_floods)) : ""}
            . {t.measuredOn}
          </p>
        ) : (
          <p>{t.trackRecordUnknown}</p>
        ))}
    </div>
  );
}

function RiverCard({ river }: { river: River }) {
  const t = useText();
  const found = river.river;
  return (
    <section className="card card-bg no-after mb-4" aria-labelledby="river-title">
      <div className="card-body">
      <h2 id="river-title" className="card-title h4">{t.river}</h2>
      {!found && (
        <>
          <p className="fw-semibold">{t.noRiver}</p>
          <p>{t.noRiverMore}</p>
        </>
      )}
      <TrustBlock river={river} />
      {found && (
        <>
          <dl>
            <dt>{t.cell}</dt>
            <dd>
              {known(found.distance_km)
                ? t.cellAt(
                    number(found.distance_km, t.locale),
                    number(found.cell_lat, t.locale),
                    number(found.cell_lon, t.locale),
                  )
                : t.notKnown}
            </dd>
            <dt>{t.twoYear}</dt>
            <dd>
              <Flow value={found.two_year_flow_m3s} />
              <span className="quiet"> — {t.twoYearHelp}</span>
            </dd>
            <dt>{t.ownCell}</dt>
            <dd>
              {found.in_the_cell_of_the_place ? t.yes : t.no}
              {!found.in_the_cell_of_the_place && (
                <span className="quiet">
                  {" — "}
                  {known(found.flow_of_the_cell_of_the_place_m3s)
                    ? t.ownCellFlow(number(found.flow_of_the_cell_of_the_place_m3s, t.locale))
                    : t.ownCellFlowUnknown}
                </span>
              )}
            </dd>
            <dt>{t.size}</dt>
            <dd>{t.sizes[river.trust.river_size] ?? river.trust.river_size}</dd>
          </dl>
          <p className="quiet">{t.dailyMean}</p>
        </>
      )}
      </div>
    </section>
  );
}

function DischargeCard({ discharge, data }: { discharge: Discharge; data: PlaceData }) {
  const t = useText();
  const returnPeriod = useReturnPeriod();
  const n = (value: number | null | undefined) => (known(value) ? number(value, t.locale) : t.notKnown);
  const history = discharge.history;
  return (
    <section className="card card-bg no-after mb-4" aria-labelledby="discharge-title">
      <div className="card-body">
      <h2 id="discharge-title" className="card-title h4">{t.discharge}</h2>
      <p className="value">
        <Flow value={discharge.m3s} />
      </p>
      <p className="fw-semibold">{discharge.day ? t.lastValue(day(discharge.day, t.locale)) : t.noDischargeStored}</p>
      <dl>
        <dt>{t.returnPeriod}</dt>
        <dd>
          {returnPeriod(discharge.return_period_years, discharge.below_two_year_flow)}
          <span className="quiet"> — {t.ownWorld}</span>
        </dd>
        <dt>{t.inHistory}</dt>
        <dd>{known(discharge.share_of_days_below) ? t.shareBelow(n(discharge.share_of_days_below)) : t.notKnown}</dd>
        <dt>{t.history}</dt>
        <dd>
          {history
            ? t.historySpan(day(history.from, t.locale), day(history.to, t.locale), n(history.days))
            : t.notKnown}
        </dd>
        <dt>{t.minMedianMax}</dt>
        <dd>
          {history ? (
            <>
              {n(history.min_m3s)} · {n(history.median_m3s)} · {n(history.max_m3s)} {t.unit}
            </>
          ) : (
            t.notKnown
          )}
        </dd>
        <dt>{t.reference}</dt>
        <dd>
          <Flow value={discharge.reference_q90_m3s} />
        </dd>
        <dt>{t.ratio}</dt>
        <dd>{n(discharge.ratio_to_reference)}</dd>
      </dl>
      <HistoryChart
        days={data.history_days}
        q90={discharge.reference_q90_m3s}
        twoYear={discharge.thresholds_m3s?.["2"] ?? null}
      />
      <p className="quiet">{t.dailyMean}</p>
      <Source source={discharge.source} fetched={discharge.fetched} />
      </div>
    </section>
  );
}

function Source({ source, fetched }: { source: string | null; fetched: string | null }) {
  const t = useText();
  return (
    <p className="quiet source">
      {t.source}: {source ?? t.notKnown}. {t.fetched}: {fetched ? stamp(fetched, t.locale) : t.notKnown}.
    </p>
  );
}

function ForecastCard({ forecast }: { forecast: Forecast }) {
  const t = useText();
  const returnPeriod = useReturnPeriod();
  const n = (value: number | null | undefined) => (known(value) ? number(value, t.locale) : t.notKnown);
  const { ensemble, persistence } = forecast;
  return (
    <section className="card card-bg no-after mb-4" aria-labelledby="forecast-title">
      <div className="card-body">
      <h2 id="forecast-title" className="card-title h4">{t.forecast}</h2>
      <p className="value">
        <Flow value={forecast.peak_m3s} />
      </p>
      <p className="fw-semibold">{forecast.peak_day ? t.peak(day(forecast.peak_day, t.locale)) : t.noForecastStored}</p>
      <dl>
        <dt>{t.returnPeriod}</dt>
        <dd>
          {returnPeriod(forecast.return_period_years, forecast.below_two_year_flow)}
          <span className="quiet"> — {t.ownWorld}</span>
        </dd>
      </dl>
      <p>
        {ensemble
          ? t.ensembleSentence(n(ensemble.members_over), n(ensemble.members), n(ensemble.level_m3s), n(ensemble.share))
          : t.ensembleUnknown}
      </p>
      <p>
        {!persistence
          ? t.persistenceUnknown
          : known(persistence.runs_in_a_row)
            ? t.persistenceSentence(n(persistence.runs_in_a_row), n(persistence.earlier_runs))
            : t.persistenceNoRuns}
      </p>
      <ForecastChart days={forecast.days} thresholds={forecast.thresholds_m3s} peakDay={forecast.peak_day} />
      {forecast.days.length > 0 && (
        <details>
          <summary>{t.dayByDay}</summary>
          <div className="table-responsive">
            <table className="table table-sm">
              <thead>
                <tr>
                  <th scope="col">{t.colDay}</th>
                  <th scope="col">{t.colControl}</th>
                  <th scope="col">{t.colMin}</th>
                  <th scope="col">{t.colMedian}</th>
                  <th scope="col">{t.colMax}</th>
                </tr>
              </thead>
              <tbody>
                {forecast.days.map((one) => (
                  <tr key={one.day}>
                    <th scope="row">{day(one.day, t.locale)}</th>
                    <td>{n(one.control_m3s)}</td>
                    <td>{n(one.min_m3s)}</td>
                    <td>{n(one.median_m3s)}</td>
                    <td>{n(one.max_m3s)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="quiet">{t.unit}</p>
        </details>
      )}
      <p className="quiet">{t.aForecast}</p>
      <Source source={forecast.source} fetched={forecast.fetched} />
      </div>
    </section>
  );
}

function PlaceView({ data }: { data: PlaceData }) {
  const hasRiver = data.river.river !== null;
  return (
    <>
      {hasRiver && <Age discharge={data.discharge} forecast={data.forecast} today={data.today} />}
      <RiverCard river={data.river} />
      {/* With no river there is nothing to measure: no number is shown, not even a zero. */}
      {hasRiver && data.discharge && <DischargeCard discharge={data.discharge} data={data} />}
      {hasRiver && data.forecast && <ForecastCard forecast={data.forecast} />}
    </>
  );
}

export default function Demo({ places, id: firstId, data: firstData, lang: firstLang, unknown }: Props) {
  const [lang, setLang] = useState<Lang>(firstLang);
  const [shown, setShown] = useState<{ id: string | null; data: PlaceData | Failed | null }>({
    id: firstId,
    data: firstData,
  });
  const [missing, setMissing] = useState(unknown);
  const asking = useRef<AbortController | null>(null);
  const t = TEXT[lang];
  const stored = failed(places) ? [] : places.places;

  /** Read another place through the proxy of the page; the answer to an older choice is dropped. */
  const open = useCallback((id: string) => {
    asking.current?.abort();
    const stop = new AbortController();
    asking.current = stop;
    setShown({ id, data: null });
    ask<PlaceData>(`/api/place/${encodeURIComponent(id)}`, stop.signal)
      .then((data) => setShown({ id, data }))
      .catch((error) => {
        if (!stop.signal.aborted) setShown({ id, data: { error: error instanceof Error ? error.message : "—" } });
      });
  }, []);

  /** The address of the page says what it shows: a municipality can link its own place. */
  const address = (change: (query: URLSearchParams) => void, push: boolean) => {
    const url = new URL(window.location.href);
    change(url.searchParams);
    if (push) window.history.pushState(null, "", url);
    else window.history.replaceState(null, "", url);
  };

  const choose = (id: string) => {
    setMissing(null);
    address((query) => query.set("place", id), true);
    open(id);
  };

  const speak = (next: Lang) => {
    setLang(next);
    address((query) => (next === "it" ? query.delete("lang") : query.set("lang", next)), false);
  };

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  // Back and forward in the browser: show the place of the address.
  useEffect(() => {
    const back = () => {
      const query = new URL(window.location.href).searchParams;
      const id = query.get("place") ?? (failed(places) ? null : places.default);
      if (id && stored.some((place) => place.id === id)) open(id);
      setLang(query.get("lang") === "en" ? "en" : "it");
    };
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, [open, places, stored]);

  const name = stored.find((place) => place.id === shown.id)?.name ?? null;
  const data = shown.data;
  const credits = data && !failed(data) ? data.credits : [];

  const notice = "alert alert-info";

  return (
    <LangContext.Provider value={lang}>
      <title>{`${name ? t.titleOf(name) : t.titleNone} · glofas-ewds`}</title>
      <a className="visually-hidden-focusable skip" href="#content">
        {t.skip}
      </a>
      <header className="it-header-wrapper">
        <div className="it-header-slim-wrapper">
          <div className="container narrow">
            <div className="it-header-slim-wrapper-content">
              <span className="navbar-brand">glofas-ewds</span>
              <div className="it-header-slim-right-zone">
                <div className="langs" role="radiogroup" aria-label={t.language}>
                  {LANGS.map((one) => (
                    <button key={one} type="button" role="radio" lang={one} aria-checked={one === lang} onClick={() => speak(one)}>
                      {one.toUpperCase()}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
        <div className="it-nav-wrapper">
          <div className="it-header-center-wrapper">
            <div className="container narrow">
              <div className="it-header-center-content-wrapper">
                <div className="it-brand-wrapper">
                  <div className="it-brand-text">
                    <h1 className="it-brand-title">{name ? t.titleOf(name) : t.titleNone}</h1>
                    <div className="it-brand-tagline">{t.tagline}</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </header>

      <main id="content" className="container narrow">
        <p className="not-alert">{t.notAnAlert}</p>
        {stored.length > 0 && (
          <div className="select-wrapper pick">
            <label htmlFor="place">{t.place}</label>
            <select id="place" value={shown.id ?? ""} onChange={(event) => choose(event.target.value)}>
              {stored.map((place) => (
                <option key={place.id} value={place.id}>
                  {place.name}
                </option>
              ))}
            </select>
          </div>
        )}
        {missing && <p className={notice}>{t.unknownPlace(missing)}</p>}
        {failed(places) ? (
          <p className={notice}>
            {t.apiDown} <span className="quiet">({places.error})</span>
          </p>
        ) : stored.length === 0 ? (
          <p className={notice}>{t.noPlaces}</p>
        ) : data === null ? (
          <p className={notice} aria-live="polite">
            {t.reading}
          </p>
        ) : failed(data) ? (
          <p className={notice}>
            {t.apiDown} <span className="quiet">({data.error})</span>
          </p>
        ) : (
          <PlaceView data={data} />
        )}
      </main>

      <footer className="it-footer">
        <div className="it-footer-main">
          <div className="container narrow">
            <div className="row py-4">
              <section className="col-md-6">
                <h2 className="h6">{t.whatTitle}</h2>
                <p>{t.notAnAlert}</p>
              </section>
              {credits.length > 0 && (
                <section className="col-md-6">
                  <h2 className="h6">{t.credits}</h2>
                  <ul className="list-unstyled">
                    {credits.map((credit) => (
                      <li key={credit.url}>
                        {t.creditWhat[credit.what] ?? credit.what}:{" "}
                        <a href={credit.url} rel="noreferrer">
                          {credit.who}
                        </a>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
            </div>
          </div>
        </div>
        <div className="it-footer-small-prints clearfix">
          <div className="container narrow">
            <ul className="it-footer-small-prints-list list-inline mb-0 d-flex flex-column flex-md-row">
              <li className="list-inline-item">
                <a href={REPOSITORY}>
                  {t.madeWith} glofas-ewds, {t.madeWithMore}
                </a>
              </li>
            </ul>
          </div>
        </div>
      </footer>
    </LangContext.Provider>
  );
}
