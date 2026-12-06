export const en = {
  app: {
    title: "QR site",
    workingName: "Working title. The product name and domain are not chosen.",
    skeleton:
      "Application shell. Creating codes is not connected at this stage.",
    home: "Back to the home page",
    healthLabel: "Service status",
    healthOk: "The service is responding",
    healthDown: "The service is not responding",
    healthUnknown: "The status is not known yet",
    languageLabel: "Language",
    languageRu: "Русский",
    languageEn: "English",
    enginesLabel: "Editor modules",
    enginesHint:
      "Three.js and Pixi.js load separately and are not part of the initial page.",
    enginesLoad: "Load modules",
    enginesIdle: "Modules are not loaded.",
    enginesThree: "The 3D scene module is marked and is not running.",
    enginesPixi: "The flat animation module is marked and is not running.",
    privacy: "Privacy policy",
    offer: "Offer",
  },
  nav: {
    label: "Layout sections",
    landing: "Landing",
    editor: "Editor",
    lab: "Laboratory",
    account: "Account",
    builder: "Page builder",
    analytics: "Analytics",
    help: "Help",
    gallery: "Components",
  },
  theme: {
    label: "Theme",
    blueprint: "Blueprint",
    paper: "Light sheet",
    scan: "Flat scan mode",
    note: "The default theme is not approved yet. Blueprint opens first, and the switch changes it.",
  },
  motion: {
    label: "Motion and quality",
    low: "Low",
    medium: "Medium",
    high: "High",
    economy: "Economy",
    full: "Ordinary motion",
    reduced:
      "The system asks for less motion: auto-rotation and line drawing are off.",
    fpsNote: "A numeric frame cap is not set.",
  },
  privacy: {
    mark: "Computed in your browser",
  },
  mode: {
    label: "Code mode",
    static: "Static",
    dynamic: "Dynamic",
    banner:
      "A dynamic address can be changed after printing. The printed picture then no longer leads where it led on the day it was printed.",
  },
  warn: {
    scanTitle: "Scans poorly",
    scanBody:
      "The contrast or the margins are too weak for a confident camera read. Open flat mode and check the mark without effects.",
    generic: "Check the field: the value is incomplete.",
  },
  help: {
    open: "Explanation",
    scanTitle: "Why a mark may not scan",
    scanBody:
      "A warning is always an icon plus words. Flat mode removes effects and keeps a dark mark on a light field.",
    dynamicTitle: "What dynamic mode changes",
    dynamicBody:
      "The link inside a dynamic code lives apart from the printed picture. Changing the address does not rewrite a sheet that is already printed.",
    honestTitle: "What this service does not do",
    honestBody:
      "The service does not issue an SBP identifier and does not dress marks up to look like Chestny ZNAK, the tax service, or Gosuslugi.",
  },
  field: {
    name: "Sheet name",
    phone: "Phone",
    bik: "BIK",
    account: "Account",
    hintPhone: "Mask for a Russian number. The carrier is not checked.",
    hintBik: "Nine digits. A bank directory is not connected.",
    hintAccount: "Twenty digits. No payment is sent.",
    incomplete: "The field is not complete.",
  },
  select: {
    ecc: "Error correction",
    l: "L",
    m: "M",
    q: "Q",
    h: "H",
  },
  switch: {
    simple: "Simple mode",
    simpleHint: "Blueprint panels stay hidden while this is on.",
  },
  table: {
    caption: "Laboratory tolerances",
    version: "Version",
    ecc: "Correction",
    status: "Status",
    empty: "There are no checks yet.",
    sampleNote: "The row below is a layout sample, not an account record.",
    rowName: "Sample sheet",
    rowVersion: "not calculated",
    rowStatus: "layout draft",
  },
  status: {
    loading: "Loading",
    error: "The block could not be shown",
    empty: "Nothing here yet",
    retry: "Try again",
  },
  modal: {
    open: "Open the specification window",
    title: "Specification",
    body: "A window for sheet parameters. Saving arrives in a later phase.",
    close: "Close",
  },
  toast: {
    show: "Show a notice",
    message: "Creating a code is not connected at this stage.",
    dismiss: "Hide the notice",
  },
  editor: {
    title: "Editor",
    lead: "A drawing sheet. The code matrix is not built here.",
    download: "Download the flat code for print",
    versionLabel: "QR version",
    versionEmpty: "not calculated",
    sizeLabel: "Module size",
    sizeEmpty: "millimetres are not set",
    spec: "Specification",
    showSpec: "Show the specification",
    stageCaption:
      "A sheet diagram. This is not a code for print and not a matrix for a scanner.",
    webglMissing:
      "The spatial view is unavailable. The flat diagram, the fields, and download stay.",
    showFlat: "Flat diagram",
    showPen: "Drawing pen",
    showWire: "Layer frame",
    oneEngine: "Only one spatial mode runs at a time.",
  },
  landing: {
    title: "QR article",
    lead: "Landing layout: callouts on the parts of a mark. Figures and the product name are not set.",
    simple: "A simple action comes first. The drawing opens on request.",
    quiet: "Quiet zone",
    quietBody:
      "The margin around the mark. The width in millimetres arrives with the calculation.",
    data: "Data",
    dataBody:
      "What will go into the code. At this stage the field only shows a mask.",
    check: "Check",
    checkBody:
      "The laboratory will compare the same flat mark, without substituting the scene picture.",
    print: "Print",
    printBody:
      "The file gets a dark mark on a light field. Scene effects do not enter the file.",
  },
  lab: {
    title: "Laboratory",
    note: "Tolerance table. Numeric limits are not approved, so the cells are empty.",
    check: "Check",
    result: "Now",
    limit: "Tolerance",
    quiet: "Quiet zone",
    contrast: "Contrast",
    unset: "not set",
  },
  account: {
    title: "Sheet register",
    empty: "There are no sheets yet.",
  },
  builder: {
    title: "Page builder",
    lead: "The order of blocks on a page a person will assemble later. Publishing is off.",
    hero: "Header",
    text: "Text",
    slot: "Mark slot",
  },
  analytics: {
    title: "Analytics",
    empty:
      "No data series is connected. The axes are a chart frame, without numbers.",
  },
  gallery: {
    title: "Component library",
    lead: "Live states of fields, tables, windows, and warnings.",
  },
};
