import assert from "node:assert/strict";
import test from "node:test";
import { distance } from "./route.mjs";

test("round the total, with halves upwards", () => {
  assert.equal(distance([450, 450]), "1 km");
  assert.equal(distance([499]), "0 km");
  assert.equal(distance([500]), "1 km");
});

test("distinguish missing and empty", () => {
  assert.equal(distance(null), "Unknown");
  assert.equal(distance([]), "0 km");
});
