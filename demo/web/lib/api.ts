// Where the Python API (demo/api.py) is. Read when a question comes, not when
// the page is built: one image, any deployment. Used on the server only.
export const API = () => (process.env.GLOFAS_EWDS_API ?? "http://127.0.0.1:8008").replace(/\/$/, "");

export const NO_ANSWER = "the glofas-ewds API does not answer: is demo/api.py running?";
