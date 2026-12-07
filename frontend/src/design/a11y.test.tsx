// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import axe from "axe-core";
import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it } from "vitest";
import { I18nProvider } from "../i18n/I18nProvider";
import {
  AccountScreen,
  AnalyticsScreen,
  BuilderScreen,
  EditorScreen,
  GalleryScreen,
  HelpScreen,
  LabScreen,
  LandingScreen,
} from "./screens";
import {
  BarcodeScreen,
  CardScreen,
  ReviewScreen,
  ScanScreen,
} from "./RfScreens";
import { ThemeProvider } from "./theme";

function installMatchMedia(reduced = false) {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    configurable: true,
    value: (query: string) => ({
      matches: reduced && query.includes("prefers-reduced-motion"),
      media: query,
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

function mount(node: ReactNode) {
  return render(
    <I18nProvider>
      <ThemeProvider>
        <main>{node}</main>
      </ThemeProvider>
    </I18nProvider>,
  );
}

async function expectNoViolations(container: HTMLElement) {
  const results = await axe.run(container, {
    rules: { "color-contrast": { enabled: false } },
  });
  const summary = results.violations
    .map((item) => `${item.id}: ${item.help} (${item.nodes.length})`)
    .join("\n");
  assert.equal(summary, "");
}

describe("interface accessibility", () => {
  beforeEach(() => {
    HTMLCanvasElement.prototype.getContext = () => null;
    installMatchMedia(false);
    window.localStorage.clear();
    window.localStorage.setItem("qr_lang", "ru");
    window.localStorage.setItem("qr_theme", "blueprint");
    window.localStorage.setItem("qr_quality", "medium");
  });

  afterEach(() => {
    cleanup();
  });

  it("keeps the editor download before the stage and passes axe", async () => {
    const view = mount(<EditorScreen />);
    const download = screen.getByRole("button", {
      name: "Скачать плоский код для печати",
    });
    const stage = screen.getByRole("figure", { name: /Предпросмотр кода/ });
    assert.ok(
      download.compareDocumentPosition(stage) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    );
    assert.equal(
      screen
        .getByRole("switch", { name: "Простой режим" })
        .getAttribute("aria-checked"),
      "true",
    );
    await expectNoViolations(view.container);
  });

  it("exposes the component gallery, flat scan theme, and a labelled warning", async () => {
    const view = mount(<GalleryScreen />);
    const warning = screen
      .getByText("Плохо сканируется")
      .closest("[role='status']");
    assert.ok(warning);
    assert.ok(warning.querySelector("svg"));
    fireEvent.click(screen.getByRole("button", { name: "Плоский режим" }));
    assert.equal(document.documentElement.dataset.theme, "scan");
    fireEvent.click(
      screen.getByRole("button", { name: "Открыть окно спецификации" }),
    );
    const dialog = screen.getByRole("dialog", { name: "Спецификация" });
    assert.equal(
      document.activeElement,
      screen.getByRole("button", { name: "Закрыть" }),
    );
    fireEvent.keyDown(document, { key: "Escape" });
    assert.equal(dialog.isConnected, false);
    await expectNoViolations(view.container);
  });

  it("passes axe on the other screen layouts", async () => {
    const layouts = [
      ["landing", <LandingScreen key="landing" />],
      ["lab", <LabScreen key="lab" />],
      ["account", <AccountScreen key="account" />],
      ["builder", <BuilderScreen key="builder" />],
      ["analytics", <AnalyticsScreen key="analytics" />],
      ["help", <HelpScreen key="help" />],
      ["scan", <ScanScreen key="scan" />],
      ["barcode", <BarcodeScreen key="barcode" />],
      ["card", <CardScreen key="card" />],
      ["reviews", <ReviewScreen key="reviews" />],
    ] as const;
    for (const [name, node] of layouts) {
      const view = mount(node);
      try {
        await expectNoViolations(view.container);
      } catch (error) {
        throw new Error(
          `${name}: ${error instanceof Error ? error.message : ""}`,
          { cause: error },
        );
      }
      cleanup();
    }
  });

  it("lets the system reduced-motion setting win", () => {
    cleanup();
    installMatchMedia(true);
    mount(<GalleryScreen />);
    assert.equal(document.documentElement.dataset.motion, "reduce");
    assert.ok(screen.getByText(/Система просит меньше движения/));
  });
});
