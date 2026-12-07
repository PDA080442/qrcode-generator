// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import assert from "node:assert/strict";
import { describe, it, vi } from "vitest";

import { AccountScreen } from "./AccountScreen";
import { I18nProvider } from "../i18n/I18nProvider";

describe("closed public registration", () => {
  it("shows the closed notice and no registration action", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({ authenticated: false, publicSignup: false }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
      ),
    );
    window.localStorage.setItem("qr_lang", "ru");
    render(
      <I18nProvider>
        <AccountScreen />
      </I18nProvider>,
    );
    assert.ok(
      await screen.findByText(
        "Публичная регистрация закрыта. Аккаунт выдаёт сотрудник.",
      ),
    );
    assert.equal(
      screen.queryByRole("button", { name: "Зарегистрироваться" }),
      null,
    );
    assert.ok(screen.getByRole("button", { name: "Войти" }));
    assert.ok(
      screen.getByRole("link", { name: "Политика конфиденциальности" }),
    );
  });
});
