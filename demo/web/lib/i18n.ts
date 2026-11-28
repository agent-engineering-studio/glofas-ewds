// The words of the page, in Italian and in English. The numbers come from the API,
// which has no language: what it says in words (a reason, a credit) is put here too,
// by its key. A sentence takes its numbers already written, and adds none of its own.

import { createContext, useContext } from "react";
import type { TrustLevel } from "./types";

export type Lang = "it" | "en";
export const LANGS: Lang[] = ["it", "en"];

const en = {
  locale: "en-GB",
  titleOf: (name: string) => `The river of ${name}`,
  titleNone: "The river of a place",
  tagline: "What GloFAS, the global river model of Copernicus, says of it, and how far to trust it",
  skip: "Skip to the content",
  whatTitle: "What this page is",
  place: "Place",
  language: "Language",
  notAnAlert: "Model discharge, not an alert: the official alert is the bulletin of the civil protection.",
  notKnown: "not known",
  yes: "yes",
  no: "no",
  unit: "m³/s",
  reading: "Reading the stored data…",
  apiDown: "The data are not available right now.",
  noPlaces: "No place is stored yet: run “glofas-ewds init” and “glofas-ewds update”.",
  unknownPlace: (id: string) => `No place “${id}” is stored: this is the default one.`,

  // The age of the data.
  ageTitle: "How old the data are",
  ageStale: "Warning: the data are old",
  days: (n: string, one: boolean) => (one ? `${n} day` : `${n} days`),
  forecastRun: (day: string, age: string) => `Forecast: run of ${day}, age ${age}.`,
  lastDischarge: (day: string, age: string) => `Discharge: last day ${day}, age ${age}.`,
  forecastOld: (age: string) => `The forecast data are ${age} old.`,
  dischargeOld: (age: string) => `The discharge data are ${age} old.`,
  noForecastStored: "Forecast: not known, no run is stored.",
  noDischargeStored: "Discharge: not known, no history is stored.",
  todayIs: (day: string) => `Ages are counted to ${day}.`,

  // The river.
  river: "The river",
  noRiver: "GloFAS models no river within reach of this place.",
  noRiverMore:
    "So there is no discharge and no forecast to show here. It does not mean there is no water and no danger: it means this model does not know.",
  cell: "River cell",
  cellAt: (km: string, lat: string, lon: string) => `${km} km from the place (cell at ${lat}° N, ${lon}° E)`,
  twoYear: "2-year flow",
  twoYearHelp: "The discharge the model reaches on average once every 2 years, in its own world.",
  ownCell: "In the place's own cell",
  ownCellFlow: (flow: string) => `the cell under the place has a 2-year flow of ${flow} m³/s`,
  ownCellFlowUnknown: "the 2-year flow of the cell under the place is not known",
  size: "River size for GloFAS",
  sizes: { small: "small", medium: "medium", large: "large", none: "none" } as Record<string, string>,
  dailyMean: "The mean of a day on a 5 km cell: a peak of a few hours is not in it.",

  // Trust.
  trust: "How far to trust GloFAS here",
  levels: { good: "good", fair: "fair", poor: "poor", none: "none" } as Record<TrustLevel, string>,
  reasons: {
    no_river: "GloFAS models no river within reach of this place",
    small_river: "a small river: a flash flood is shorter than the day GloFAS averages",
    medium_river: "a medium river: long rain is seen, a short storm may not be",
    river_far: "the river cell is far from the place: it may be another river",
    other_cell: "the river is in another cell than the one under the place",
  } as Record<string, string>,
  why: "Why",
  trackRecord: (seen: string, known: string) =>
    `On rivers this size GloFAS reached its own 2-year flow in ${seen} of ${known} known floods`,
  byKind: (longSeen: string, longKnown: string, flashSeen: string, flashKnown: string) =>
    ` (${longSeen} of ${longKnown} from long rain, ${flashSeen} of ${flashKnown} flash floods)`,
  measuredOn: "Measured on the reanalysis, not on the forecasts of the time.",
  trackRecordUnknown: "Track record: not known.",

  // Return periods.
  below2: "below the 2-year flow",
  above: (years: string) => `above the ${years}-year flow`,
  ownWorld: "These are thresholds of the model's own world, not of the real river.",
  returnPeriod: "Return period",

  // Discharge.
  discharge: "Discharge",
  lastValue: (day: string) => `Mean of ${day}, the last day stored`,
  inHistory: "Its place in the stored history",
  shareBelow: (share: string) => `share of the stored days with a lower discharge: ${share} (on a scale from 0 to 1)`,
  history: "Stored history",
  historySpan: (from: string, to: string, days: string) => `from ${from} to ${to}, ${days} days`,
  minMedianMax: "Minimum, median, maximum",
  reference: "Reference (90th percentile of the history)",
  ratio: "Ratio to the reference",
  source: "Source",
  fetched: "Downloaded",
  historyChart: (from: string, to: string) => `Daily discharge from ${from} to ${to}`,
  historyChartAria: (from: string, to: string, top: string) =>
    `Line chart of the daily model discharge from ${from} to ${to}; the scale goes from 0 to ${top} m³/s.`,
  q90: "90th percentile",
  legendDaily: "daily discharge",
  aboveScale: "Above the scale of this chart",
  noChart: "No days to draw.",

  // Forecast.
  forecast: "Forecast",
  peak: (day: string) => `Peak of the control run, on ${day}`,
  ensembleSentence: (over: string, members: string, level: string, share: string) =>
    `Ensemble: ${over} of ${members} members reach the 2-year flow (${level} m³/s); share ${share}, on a scale from 0 to 1.`,
  ensembleUnknown: "Ensemble: not known.",
  persistenceSentence: (row: string, earlier: string) =>
    `Earlier runs: ${row} runs in a row, ending with this one, reach the 2-year flow (${earlier} earlier runs stored).`,
  persistenceNoRuns: "Earlier runs: not known: no earlier run stored.",
  persistenceUnknown: "Earlier runs: not known.",
  aForecast: "A forecast, not a measurement: it can change with the next run.",
  forecastChart: (from: string, to: string) => `Forecast from ${from} to ${to}`,
  forecastChartAria: (from: string, to: string, top: string) =>
    `Chart of the forecast discharge from ${from} to ${to}: the control run as a line, the minimum and maximum of the ensemble as a band; the scale goes from 0 to ${top} m³/s.`,
  legendControl: "control run",
  legendBand: "ensemble, minimum to maximum",
  legendPeak: "peak",
  years: (n: string) => `${n} years`,
  dayByDay: "Day by day",
  colDay: "Day",
  colControl: "Control",
  colMin: "Minimum",
  colMedian: "Median",
  colMax: "Maximum",

  // The footer.
  credits: "Credits",
  creditWhat: { "River discharge": "River discharge", "Flood thresholds": "Flood thresholds" } as Record<string, string>,
  madeWith: "Made with",
  madeWithMore: "an open Python library: this page shows what it reads from disk and computes nothing.",
};

const it: typeof en = {
  locale: "it-IT",
  titleOf: (name) => `Il fiume di ${name}`,
  titleNone: "Il fiume di un luogo",
  tagline: "Che cosa ne dice GloFAS, il modello globale dei fiumi di Copernicus, e quanto fidarsi",
  skip: "Vai al contenuto",
  whatTitle: "Che cos'è questa pagina",
  place: "Luogo",
  language: "Lingua",
  notAnAlert:
    "Portata di un modello, non un'allerta: l'allerta ufficiale è il bollettino della protezione civile.",
  notKnown: "non noto",
  yes: "sì",
  no: "no",
  unit: "m³/s",
  reading: "Lettura dei dati in archivio…",
  apiDown: "I dati non sono disponibili in questo momento.",
  noPlaces: "Nessun luogo in archivio: eseguire «glofas-ewds init» e «glofas-ewds update».",
  unknownPlace: (id) => `Il luogo «${id}» non è in archivio: questo è quello predefinito.`,

  ageTitle: "Quanto sono vecchi i dati",
  ageStale: "Attenzione: i dati sono vecchi",
  days: (n, one) => (one ? `${n} giorno` : `${n} giorni`),
  forecastRun: (day, age) => `Previsione: corsa del modello del ${day}, età ${age}.`,
  lastDischarge: (day, age) => `Portata: ultimo giorno ${day}, età ${age}.`,
  forecastOld: (age) => `I dati della previsione sono vecchi di ${age}.`,
  dischargeOld: (age) => `I dati della portata sono vecchi di ${age}.`,
  noForecastStored: "Previsione: non nota, nessuna corsa in archivio.",
  noDischargeStored: "Portata: non nota, nessuno storico in archivio.",
  todayIs: (day) => `Le età sono contate fino al ${day}.`,

  river: "Il fiume",
  noRiver: "GloFAS non modella alcun fiume nel raggio di questo luogo.",
  noRiverMore:
    "Qui non c'è quindi né portata né previsione da mostrare. Non vuol dire che non ci sia acqua o pericolo: vuol dire che questo modello non lo sa.",
  cell: "Cella del fiume",
  cellAt: (km, lat, lon) => `a ${km} km dal luogo (cella a ${lat}° N, ${lon}° E)`,
  twoYear: "Portata dei 2 anni",
  twoYearHelp: "La portata che il modello raggiunge in media una volta ogni 2 anni, nel suo mondo.",
  ownCell: "Nella cella del luogo",
  ownCellFlow: (flow) => `la cella sotto il luogo ha una portata dei 2 anni di ${flow} m³/s`,
  ownCellFlowUnknown: "la portata dei 2 anni della cella sotto il luogo non è nota",
  size: "Taglia del fiume per GloFAS",
  sizes: { small: "piccolo", medium: "medio", large: "grande", none: "nessuno" },
  dailyMean: "La media di un giorno su una cella di 5 km: un picco di poche ore non c'è.",

  trust: "Quanto fidarsi di GloFAS qui",
  levels: { good: "buona", fair: "discreta", poor: "scarsa", none: "nessuna" },
  reasons: {
    no_river: "GloFAS non modella alcun fiume nel raggio di questo luogo",
    small_river: "un fiume piccolo: una piena improvvisa dura meno del giorno su cui GloFAS fa la media",
    medium_river: "un fiume medio: la pioggia prolungata si vede, un temporale breve può non vedersi",
    river_far: "la cella del fiume è lontana dal luogo: può essere un altro fiume",
    other_cell: "il fiume è in una cella diversa da quella sotto il luogo",
  },
  why: "Perché",
  trackRecord: (seen, known) =>
    `Sui fiumi di questa taglia GloFAS ha raggiunto la propria portata dei 2 anni in ${seen} di ${known} piene note`,
  byKind: (longSeen, longKnown, flashSeen, flashKnown) =>
    ` (${longSeen} di ${longKnown} da pioggia prolungata, ${flashSeen} di ${flashKnown} piene improvvise)`,
  measuredOn: "Misurato sulla rianalisi, non sulle previsioni dell'epoca.",
  trackRecordUnknown: "Precedenti: non noti.",

  below2: "sotto la portata dei 2 anni",
  above: (years) => `sopra la portata dei ${years} anni`,
  ownWorld: "Sono soglie del mondo del modello, non del fiume reale.",
  returnPeriod: "Tempo di ritorno",

  discharge: "Portata",
  lastValue: (day) => `Media del ${day}, l'ultimo giorno in archivio`,
  inHistory: "Il suo posto nello storico in archivio",
  shareBelow: (share) => `quota dei giorni in archivio con una portata più bassa: ${share} (su una scala da 0 a 1)`,
  history: "Storico in archivio",
  historySpan: (from, to, days) => `dal ${from} al ${to}, ${days} giorni`,
  minMedianMax: "Minimo, mediana, massimo",
  reference: "Riferimento (90° percentile dello storico)",
  ratio: "Rapporto con il riferimento",
  source: "Fonte",
  fetched: "Scaricato",
  historyChart: (from, to) => `Portata giornaliera dal ${from} al ${to}`,
  historyChartAria: (from, to, top) =>
    `Grafico a linea della portata giornaliera del modello dal ${from} al ${to}; la scala va da 0 a ${top} m³/s.`,
  q90: "90° percentile",
  legendDaily: "portata giornaliera",
  aboveScale: "Sopra la scala di questo grafico",
  noChart: "Nessun giorno da disegnare.",

  forecast: "Previsione",
  peak: (day) => `Picco della corsa di controllo, il ${day}`,
  ensembleSentence: (over, members, level, share) =>
    `Insieme: ${over} di ${members} membri raggiungono la portata dei 2 anni (${level} m³/s); quota ${share}, su una scala da 0 a 1.`,
  ensembleUnknown: "Insieme: non noto.",
  persistenceSentence: (row, earlier) =>
    `Corse precedenti: ${row} corse di fila, fino a questa, raggiungono la portata dei 2 anni (${earlier} corse precedenti in archivio).`,
  persistenceNoRuns: "Corse precedenti: non noto: nessuna corsa precedente in archivio.",
  persistenceUnknown: "Corse precedenti: non noto.",
  aForecast: "Una previsione, non una misura: può cambiare con la prossima corsa.",
  forecastChart: (from, to) => `Previsione dal ${from} al ${to}`,
  forecastChartAria: (from, to, top) =>
    `Grafico della portata prevista dal ${from} al ${to}: la corsa di controllo come linea, il minimo e il massimo dell'insieme come fascia; la scala va da 0 a ${top} m³/s.`,
  legendControl: "corsa di controllo",
  legendBand: "insieme, dal minimo al massimo",
  legendPeak: "picco",
  years: (n) => `${n} anni`,
  dayByDay: "Giorno per giorno",
  colDay: "Giorno",
  colControl: "Controllo",
  colMin: "Minimo",
  colMedian: "Mediana",
  colMax: "Massimo",

  credits: "Crediti",
  creditWhat: { "River discharge": "Portata dei fiumi", "Flood thresholds": "Soglie di piena" },
  madeWith: "Fatto con",
  madeWithMore: "una libreria Python aperta: questa pagina mostra ciò che legge dal disco e non calcola nulla.",
};

export type Text = typeof en;
export const TEXT: Record<Lang, Text> = { it, en };

export const LangContext = createContext<Lang>("it");
export const useText = () => TEXT[useContext(LangContext)];
