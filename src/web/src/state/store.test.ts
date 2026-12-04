import { expect, it } from "vitest";
import { applyConfigMeta, getState, recordResponseMeta } from "./store";

it("ignores a stale pre-apply hash and accepts a different backend hash", () => {
  const asOf = "2019-06-28";
  applyConfigMeta({ config_hash: "applied", as_of: asOf }, "previous", 0.05);
  recordResponseMeta({ config_hash: "previous", as_of: asOf });
  expect(getState().meta.config_hash).toBe("applied");

  recordResponseMeta({ config_hash: "external", as_of: asOf });
  expect(getState().meta.config_hash).toBe("external");
});
