// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it } from "vitest";
import { I18nProvider } from "../i18n/I18nProvider";
import { EditorScreen } from "./screens";
import { ThemeProvider } from "./theme";

function installMatchMedia(reduced = false) {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    configurable: true,
    value: (query: string) => ({
      matches: reduced && query.includes("prefers-reduced-motion"),
      media: "",
      onchange: null,
      addListener() {},
      removeListener() {},
      addEventListener() {},
      removeEventListener() {},
      dispatchEvent() {
        return false;
      },
    }),
  });
}

describe("studio fallback", () => {
  beforeEach(() => {
    HTMLCanvasElement.prototype.getContext = () => null;
    installMatchMedia();
    window.localStorage.clear();
    window.localStorage.setItem("qr_lang", "ru");
    window.localStorage.setItem("qr_theme", "blueprint");
    window.localStorage.setItem("qr_quality", "medium");
  });

  afterEach(() => {
    cleanup();
  });

  it("keeps download and the flat preview when the spatial view is unavailable", async () => {
    render(
      <I18nProvider>
        <ThemeProvider>
          <EditorScreen />
        </ThemeProvider>
      </I18nProvider>,
    );
    const download = screen.getByRole("button", {
      name: "Скачать плоский код для печати",
    });
    const mode = screen.getByLabelText("Режим сцены");
    assert.ok(
      download.compareDocumentPosition(mode) & Node.DOCUMENT_POSITION_FOLLOWING,
    );
    await waitFor(() => {
      assert.ok(document.querySelector(".stage svg"));
    });
    fireEvent.change(mode, { target: { value: "studio" } });
    assert.ok(
      screen.getByText(
        "Объёмный вид недоступен. Плоская схема, поля и скачивание остаются.",
      ),
    );
    assert.equal(download.isConnected, true);
    assert.ok(document.querySelector(".stage svg"));
    fireEvent.change(mode, { target: { value: "anatomy" } });
    assert.ok(await screen.findByText(/Поисковые узоры/));
    assert.equal(
      screen.queryByText(
        "Объёмный вид недоступен. Плоская схема, поля и скачивание остаются.",
      ),
      null,
    );
  });

  it("keeps the flat preview when the system asks for less motion", async () => {
    cleanup();
    installMatchMedia(true);
    render(
      <I18nProvider>
        <ThemeProvider>
          <EditorScreen />
        </ThemeProvider>
      </I18nProvider>,
    );
    assert.equal(document.documentElement.dataset.motion, "reduce");
    await waitFor(() => {
      assert.ok(document.querySelector(".stage svg"));
    });
    fireEvent.change(screen.getByLabelText("Режим сцены"), {
      target: { value: "studio" },
    });
    assert.ok(
      screen.getByText(
        "Объёмный вид недоступен. Плоская схема, поля и скачивание остаются.",
      ),
    );
    assert.ok(document.querySelector(".stage svg"));
  });
});
