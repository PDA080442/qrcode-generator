import assert from "node:assert/strict";
import { describe, it } from "vitest";
import {
  accountComplete,
  bikComplete,
  maskAccount,
  maskBik,
  maskPhone,
  phoneComplete,
} from "./masks";

describe("input masks", () => {
  it("formats a Russian phone, a BIK, and an account", () => {
    assert.equal(maskPhone("8 999 123-45-67"), "+7 (999) 123-45-67");
    assert.equal(phoneComplete("+7 (999) 123-45-67"), true);
    assert.equal(phoneComplete("+7 (999)"), false);
    assert.equal(maskBik("044525225extra"), "044525225");
    assert.equal(bikComplete("044525225"), true);
    assert.equal(bikComplete("0445"), false);
    assert.equal(
      maskAccount("40702810900000000001"),
      "4070 2810 9000 0000 0001",
    );
    assert.equal(accountComplete("40702810900000000001"), true);
  });
});
