"""GloFAS river discharge and the Copernicus fire danger indices from the EWDS,
read on the right grid cell."""

from glofas_ewds.cells import (
    GRID_STEP,
    Node,
    cell_indices,
    declared_cell,
    distance_km,
    open_meteo_cell,
    point_for_cell,
)
from glofas_ewds.client import EWDS_URL, EwdsClient, cdsapi_client
from glofas_ewds.credibility import Credibility, credibility
from glofas_ewds.download import (
    Retriever,
    download_ensemble,
    download_fire,
    download_forecast,
    download_history,
)
from glofas_ewds.ensemble import exceedance_by_lead, exceedance_probability, peak_day
from glofas_ewds.errors import GlofasEwdsError
from glofas_ewds.facts import Facts
from glofas_ewds.fwi import FIRE_DATASET, FIRE_VARIABLES, fire_request, fire_values
from glofas_ewds.glofas import (
    discharge_by_day,
    discharge_series,
    ensemble_members,
    forecast_peak_days,
    forecast_peaks,
)
from glofas_ewds.reference import (
    MIN_REFERENCE_DAYS,
    PEAK_WINDOW_DAYS,
    discharge_ratio,
    peak_ratios,
    percentile,
    reference_before,
    references,
)
from glofas_ewds.request import (
    CONTROL,
    ENSEMBLE,
    FORECAST_DATASET,
    GLOFAS_VERSION,
    HISTORICAL_DATASET,
    HISTORY_LATENCY_DAYS,
    ITALY,
    Area,
    candidate_runs,
    forecast_request,
    historical_request,
    months,
)
from glofas_ewds.return_period import (
    MIN_YEARS,
    PEAK_TOLERANCE,
    RETURN_PERIODS,
    FloodLabel,
    annual_maxima,
    flood_label,
    gumbel_fit,
    return_level,
    return_levels,
)
from glofas_ewds.rivers import RIVER_RADIUS_KM, River, nearest_river
from glofas_ewds.store import Place, Run, Store
from glofas_ewds.text import check_text
from glofas_ewds.thresholds import (
    THRESHOLD_URL,
    flood_thresholds,
    read_threshold,
    threshold_file_name,
    threshold_url,
    threshold_window,
)
from glofas_ewds.trust import KNOWN_FLOODS, Trust, trust

__version__ = "0.4.0"

__all__ = [
    "CONTROL",
    "ENSEMBLE",
    "EWDS_URL",
    "FIRE_DATASET",
    "FIRE_VARIABLES",
    "FORECAST_DATASET",
    "GLOFAS_VERSION",
    "GRID_STEP",
    "HISTORICAL_DATASET",
    "HISTORY_LATENCY_DAYS",
    "ITALY",
    "KNOWN_FLOODS",
    "MIN_REFERENCE_DAYS",
    "MIN_YEARS",
    "PEAK_TOLERANCE",
    "PEAK_WINDOW_DAYS",
    "RETURN_PERIODS",
    "RIVER_RADIUS_KM",
    "THRESHOLD_URL",
    "Area",
    "Credibility",
    "EwdsClient",
    "Facts",
    "FloodLabel",
    "GlofasEwdsError",
    "Node",
    "Place",
    "Retriever",
    "River",
    "Run",
    "Store",
    "Trust",
    "__version__",
    "annual_maxima",
    "candidate_runs",
    "cdsapi_client",
    "cell_indices",
    "check_text",
    "credibility",
    "declared_cell",
    "discharge_by_day",
    "discharge_ratio",
    "discharge_series",
    "distance_km",
    "download_ensemble",
    "download_fire",
    "download_forecast",
    "download_history",
    "ensemble_members",
    "exceedance_by_lead",
    "exceedance_probability",
    "fire_request",
    "fire_values",
    "flood_label",
    "flood_thresholds",
    "forecast_peak_days",
    "forecast_peaks",
    "forecast_request",
    "gumbel_fit",
    "historical_request",
    "months",
    "nearest_river",
    "open_meteo_cell",
    "peak_day",
    "peak_ratios",
    "percentile",
    "point_for_cell",
    "read_threshold",
    "reference_before",
    "references",
    "return_level",
    "return_levels",
    "threshold_file_name",
    "threshold_url",
    "threshold_window",
    "trust",
]
