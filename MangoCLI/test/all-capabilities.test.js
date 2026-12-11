import test from "node:test";
import assert from "node:assert/strict";
import { PassThrough, Writable } from "node:stream";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { catalog } from "../src/catalog.js";
import { run } from "../src/cli.js";

const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

test("relational version commands dispatch current routes and preserve binding/concurrency inputs", async () => {
  const routes = [
    ["checkout-api-info-release-to-editing", "POST", "api/info/release/checkout"],
    ["create-api-info-release-from-current", "POST", "api/info/release/freeze"],
    ["publish-api-info-release", "POST", "api/info/release"],
    ["delete-api-info-release", "DELETE", "api/info/release"],
    ["checkout-api-case-revision-to-editing", "POST", "api/case/version/checkout"],
    ["create-api-case-revision-from-current", "POST", "api/case/version/freeze"],
    ["delete-api-case-revision", "DELETE", "api/case/version"],
  ];
  const claims = Buffer.from(JSON.stringify({ id: 7, exp: 4102444800 })).toString("base64url");
  for (const [command, method, route] of routes) {
    let observed;
    await run(["node", "mango", "--server", "https://example.com", "api", command,
      "-p", "api_info_id=1", "-p", "case_id=2", "-p", "release_id=3",
      "-p", "expected_update_time=2026-12-06T10:00:00+08:00"], {
      stdin: new PassThrough(), stdout: sink(), stderr: sink(),
      env: { MANGO_TOKEN: `header.${claims}.signature` },
      fetchImpl: async (url, init) => {
        observed = { url: new URL(url), init };
        return new Response('{"code":200,"data":{}}', { headers: { "Content-Type": "application/json" } });
      },
    });
    assert.equal(observed.init.method, method);
    assert.equal(observed.url.pathname, `/api/${route}`);
    assert.equal(JSON.parse(observed.init.body).release_id, 3);
    assert.equal(JSON.parse(observed.init.body).expected_update_time, "2026-12-06T10:00:00+08:00");
  }
});

function sink() {
  return new Writable({ write(_chunk, _encoding, callback) { callback(); } });
}

test("every completed capability dispatches its declared REST method and path", async () => {
  const claims = Buffer.from(JSON.stringify({ id: 7, username: "tester", exp: 4102444800 })).toString("base64url");
  const token = `header.${claims}.signature`;
  const completed = catalog.filter((item) => item.status === "complete");
  assert.equal(completed.length, 251);

  for (const spec of completed) {
    let observed;
    const fetchImpl = async (url, init) => {
      observed = { url: new URL(url), init };
      return new Response('{"code":200,"msg":"ok","data":{}}', {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    };
    const argv = ["node", "mango", "--server", "https://example.com", spec.domain, spec.command];
    if (spec.command === "switch-user-test-environment") argv.push("-p", "selected_environment=0");
    if (spec.multipart) argv.push("--file", path.join(projectRoot, "package.json"));
    await run(argv, {
      stdin: new PassThrough(),
      stdout: sink(),
      stderr: sink(),
      env: { MANGO_TOKEN: token },
      fetchImpl,
    });
    assert.equal(observed.init.method, spec.method, spec.legacy_name);
    assert.equal(observed.url.pathname, `/api/${spec.path}`, spec.legacy_name);
    assert.equal(observed.init.headers.Authorization, token, spec.legacy_name);
    if (spec.command === "switch-user-test-environment") {
      assert.deepEqual(JSON.parse(observed.init.body), [{ key: "selected_environment", value: 0 }]);
    }
  }
});
