// SPDX-License-Identifier: GPL-3.0-or-later
// Reads what the user types in the settings for Jira.

// The address of the Jira site, from a name, a site address, or any page copied from the browser. Null if it isn't one.
export function siteAddress(text) {
  text = text.trim();
  if (!text) return "";
  let url;
  try {
    url = new URL(/^\w+:\/\//.test(text) ? text : `https:${text}`);
  } catch (e) {
    return null;
  }
  if (url.protocol !== "https:" || !url.hostname.includes(".") || url.username || url.password) return null;
  if (url.hostname.endsWith(".atlassian.net")) return url.origin;
  // Your own server can be in a folder, such as jira.example.com/jira: keep what comes before Jira's own pages.
  const folder = url.pathname.replace(/\/(browse|projects|secure|issues|plugins|login\.jsp)(\/.*)?$/, "").replace(/\/+$/, "");
  return url.origin + folder;
}

// The project keys, such as ["WEB", "OPS"]. Null if one can't be a key.
export function projectKeys(text) {
  const keys = text.toUpperCase().split(/[\s,;]+/).filter(Boolean);
  return keys.every((k) => /^[A-Z][A-Z0-9_]+$/.test(k)) ? [...new Set(keys)] : null;
}
