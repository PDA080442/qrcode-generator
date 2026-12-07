// @vitest-environment jsdom
import type { ReactNode } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import assert from "node:assert/strict";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { I18nProvider } from "../i18n/I18nProvider";
import { EditorScreen } from "./Editor";
import { LabScreen } from "./screens";
import { ThemeProvider } from "./theme";

beforeEach(() => {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: (query: string) => ({
      matches: false,
      media: query,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
    }),
  });
  window.localStorage.setItem("qr_lang", "ru");
  sessionStorage.clear();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function shell(node: ReactNode) {
  return render(
    <I18nProvider>
      <ThemeProvider>{node}</ThemeProvider>
    </I18nProvider>,
  );
}

it("blocks a weak-contrast print file and does not call the network", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  shell(<EditorScreen />);
  fireEvent.click(screen.getByRole("switch", { name: "Простой режим" }));
  fireEvent.change(document.getElementById("fg") as HTMLInputElement, {
    target: { value: "#999999" },
  });
  fireEvent.change(document.getElementById("format") as HTMLSelectElement, {
    target: { value: "pdf" },
  });
  fireEvent.click(
    screen.getByRole("button", { name: "Скачать плоский код для печати" }),
  );
  const alert = await screen.findByRole("alert");
  assert.match(alert.textContent ?? "", /Печать/);
  expect(fetchMock).not.toHaveBeenCalled();
});

it("starts the camera locally and never sends a frame", async () => {
  const fetchMock = vi.fn();
  const beacon = vi.fn(() => true);
  vi.stubGlobal("fetch", fetchMock);
  Object.defineProperty(navigator, "sendBeacon", {
    configurable: true,
    value: beacon,
  });
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: {
      getUserMedia: vi.fn(async () => {
        throw new Error("no camera");
      }),
    },
  });
  shell(<LabScreen />);
  fireEvent.click(screen.getByRole("button", { name: "Проверить камерой" }));
  expect(
    await screen.findByText(
      "Камера недоступна. Кадр остался в браузере и никуда не отправлялся.",
    ),
  ).toBeTruthy();
  expect(fetchMock).not.toHaveBeenCalled();
  expect(beacon).not.toHaveBeenCalled();
});
