// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it, vi } from "vitest";
import { I18nProvider } from "../i18n/I18nProvider";
import { EditorScreen } from "./Editor";
import { ThemeProvider } from "./theme";

describe("private mode", () => {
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
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("builds a Wi-Fi code and downloads it without a network call", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    const open = vi.fn();
    vi.stubGlobal(
      "XMLHttpRequest",
      class {
        open = open;
        send = vi.fn();
      },
    );
    const beacon = vi.fn();
    Object.defineProperty(navigator, "sendBeacon", {
      configurable: true,
      value: beacon,
    });
    const sockets: unknown[] = [];
    vi.stubGlobal(
      "WebSocket",
      class {
        constructor(url: string) {
          sockets.push(url);
        }
      },
    );
    URL.createObjectURL = () => "blob:local";
    URL.revokeObjectURL = () => undefined;

    render(
      <ThemeProvider>
        <I18nProvider>
          <EditorScreen />
        </I18nProvider>
      </ThemeProvider>,
    );
    fireEvent.change(screen.getByLabelText("Тип кода"), {
      target: { value: "wifi" },
    });
    fireEvent.change(screen.getByLabelText("Имя сети"), {
      target: { value: "cafe;a:b" },
    });
    fireEvent.change(screen.getByLabelText("Пароль"), {
      target: { value: 'p"q' },
    });
    fireEvent.click(
      screen.getByRole("button", { name: "Скачать плоский код для печати" }),
    );
    await screen.findByText("Считается в браузере");
    assert.equal(fetchSpy.mock.calls.length, 0);
    assert.equal(open.mock.calls.length, 0);
    assert.equal(beacon.mock.calls.length, 0);
    assert.equal(sockets.length, 0);
    assert.equal(
      screen.queryByRole("button", { name: "Скачать серверный файл" }),
      null,
    );
  });
});
