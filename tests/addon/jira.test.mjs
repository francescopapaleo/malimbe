// SPDX-License-Identifier: GPL-3.0-or-later
// What the user can type in the Jira settings. The links themselves are tested in a real Thunderbird.
import assert from "node:assert/strict";
import test from "node:test";
import { projectKeys, siteAddress } from "../../addon/jira/address.js";

test("the address can be a name, a site or any page of it", () => {
  for (const [typed, address] of [
    ["", ""], ["  ", ""],
    ["acme.atlassian.net", "https://acme.atlassian.net"],
    [" https://ACME.atlassian.net/ ", "https://acme.atlassian.net"],
    ["https://acme.atlassian.net/jira/software/projects/WEB/boards/1?a=b#c", "https://acme.atlassian.net"],
    ["https://acme.atlassian.net/browse/WEB-1", "https://acme.atlassian.net"],
    ["jira.acme.example:8443", "https://jira.acme.example:8443"],
    ["https://acme.example/jira/", "https://acme.example/jira"],
    ["https://acme.example/jira/browse/WEB-1", "https://acme.example/jira"],
    ["https://jira.acme.example/secure/Dashboard.jspa", "https://jira.acme.example"],
  ]) assert.equal(siteAddress(typed), address, typed);
});

test("anything else is refused", () => {
  for (const typed of ["http://jira.acme.example", "javascript:alert(1)", "javascript://acme.example/%0Aalert(1)", "acme",
    "file:///etc/passwd", "https://", "two words", "https://me:secret@acme.atlassian.net", "data:text/html,x"]) {
    assert.equal(siteAddress(typed), null, typed);
  }
});

test("project keys", () => {
  assert.deepEqual(projectKeys(" web, OPS;web  R2D2\nMY_APP "), ["WEB", "OPS", "R2D2", "MY_APP"]);
  assert.deepEqual(projectKeys(""), []);
  for (const typed of ["W", "2WEB", "WEB-12", "WEB|.*", "(", "ÉTÉ"]) assert.equal(projectKeys(typed), null, typed);
});
