/** localStorage key of the user's choice: "light" | "dark" (absent = follow the system). */
export const MODE_KEY = "theme-mode";

/** Runs in <head> before first paint, so a stored or system theme never flashes (see app/layout.tsx). */
export const THEME_SCRIPT = `(function(){try{var m=localStorage.getItem("${MODE_KEY}");var t=(m==="light"||m==="dark")?m:(matchMedia("(prefers-color-scheme: light)").matches?"light":"dark");document.documentElement.setAttribute("data-theme",t)}catch(e){}})()`;
