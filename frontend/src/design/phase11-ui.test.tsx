// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import assert from "node:assert/strict";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, it, vi } from "vitest";
import { I18nProvider } from "../i18n/I18nProvider";
import { EditorScreen } from "./Editor";
import { CardScreen, ReviewScreen, ScanScreen } from "./RfScreens";
import { ThemeProvider } from "./theme";

function mount(node: ReactNode) {
  return render(
    <ThemeProvider>
      <I18nProvider>{node}</I18nProvider>
    </ThemeProvider>,
  );
}

describe("phase 11 screens", () => {
  beforeEach(() => {
    window.matchMedia = ((query: string) => ({
      matches: false,
      media: query,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      addListener: () => undefined,
      removeListener: () => undefined,
      dispatchEvent: () => false,
    })) as unknown as typeof window.matchMedia;
    window.localStorage.setItem("qr_lang", "ru");
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("blocks a GOST download until the details match", () => {
    mount(<EditorScreen />);
    fireEvent.change(screen.getByLabelText("Тип кода"), {
      target: { value: "gost" },
    });
    assert.ok(screen.getByText(/Проверьте в банковском приложении/));
    assert.equal(
      screen
        .getByRole("button", { name: "Скачать плоский код для печати" })
        .hasAttribute("disabled"),
      true,
    );
    assert.ok(document.querySelector("#gost-bic"));
    assert.ok(document.querySelector("#gost-account"));
  });

  it("shows the SBP notice and no requisites form", () => {
    mount(<EditorScreen />);
    fireEvent.change(screen.getByLabelText("Тип кода"), {
      target: { value: "payment" },
    });
    assert.ok(screen.getByText(/не выдаёт QR_ID/));
    assert.equal(screen.queryByLabelText(/Расчётный счёт/), null);
    assert.ok(screen.getByLabelText("Адрес"));
  });

  it("keeps the scanner, the card form, and reviews on the device", () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    mount(<ScanScreen />);
    assert.ok(screen.getAllByText(/не отправляется на сервер/).length > 0);
    assert.ok(screen.getByLabelText("Файл с кодом"));
    cleanup();
    mount(<CardScreen />);
    assert.ok(screen.getByText(/Сбор персональных данных выключен/));
    assert.equal(
      screen
        .getByRole("button", { name: "Отправить" })
        .hasAttribute("disabled"),
      true,
    );
    assert.ok(screen.getByText(/сертификаты не заданы/));
    cleanup();
    mount(<ReviewScreen />);
    assert.ok(screen.getByText(/Публикация выключена/));
    assert.equal(
      screen
        .getByRole("button", { name: "Опубликовать" })
        .hasAttribute("disabled"),
      true,
    );
    assert.equal(fetchSpy.mock.calls.length, 0);
  });
});
