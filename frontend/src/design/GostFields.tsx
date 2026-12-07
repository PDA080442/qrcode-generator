import { digits, maskAccount, maskBik } from "./masks";
import type { GostIssue } from "../qr/gost";
import { useI18n } from "../i18n/I18nProvider";
import { TextField } from "./ui";

const ISSUE_KEY: Record<string, string> = {
  required: "gost.issueRequired",
  separator: "gost.issueSeparator",
  length: "gost.issueLength",
  bik: "gost.issueBik",
  account: "gost.issueAccount",
  key: "gost.issueKey",
  inn: "gost.issueInn",
  kpp: "gost.issueKpp",
  kbk: "gost.issueKbk",
  oktmo: "gost.issueOktmo",
  sum: "gost.issueSum",
  "sum-zero": "gost.issueSumZero",
  "corresp-prefix": "gost.issueCorresp",
};

export function gostIssueText(
  t: (key: string) => string,
  code: string,
): string {
  return t(ISSUE_KEY[code] ?? "gost.issueRequired");
}

export function GostFields({
  values,
  issues,
  onChange,
}: {
  values: Record<string, string>;
  issues: GostIssue[];
  onChange: (key: string, value: string) => void;
}) {
  const { t } = useI18n();
  const errorFor = (field: string) => {
    const issue = issues.find((item) => item.field === field);
    return issue ? gostIssueText(t, issue.code) : undefined;
  };
  return (
    <div className="stack">
      <TextField
        id="gost-name"
        label={t("gost.name")}
        value={values.name ?? ""}
        hint={t("gost.hintName")}
        error={errorFor("Name")}
        onChange={(value) => onChange("name", value)}
      />
      <TextField
        id="gost-account"
        label={t("gost.personalAcc")}
        value={values.personalAcc ?? ""}
        hint={t("gost.hintAccount")}
        error={errorFor("PersonalAcc")}
        inputMode="numeric"
        onChange={(value) => onChange("personalAcc", maskAccount(value))}
      />
      <TextField
        id="gost-bank"
        label={t("gost.bankName")}
        value={values.bankName ?? ""}
        hint={t("gost.hintBank")}
        error={errorFor("BankName")}
        onChange={(value) => onChange("bankName", value)}
      />
      <TextField
        id="gost-bic"
        label={t("gost.bic")}
        value={values.bic ?? ""}
        hint={t("gost.hintBic")}
        error={errorFor("BIC")}
        inputMode="numeric"
        onChange={(value) => onChange("bic", maskBik(value))}
      />
      <TextField
        id="gost-corresp"
        label={t("gost.correspAcc")}
        value={values.correspAcc ?? ""}
        hint={t("gost.hintCorresp")}
        error={errorFor("CorrespAcc")}
        inputMode="numeric"
        onChange={(value) => onChange("correspAcc", maskAccount(value))}
      />
      <TextField
        id="gost-sum"
        label={t("gost.sum")}
        value={values.sum ?? ""}
        hint={t("gost.hintSum")}
        error={errorFor("Sum")}
        inputMode="numeric"
        onChange={(value) => onChange("sum", digits(value, 18))}
      />
      <TextField
        id="gost-purpose"
        label={t("gost.purpose")}
        value={values.purpose ?? ""}
        hint={t("gost.hintPurpose")}
        error={errorFor("Purpose")}
        onChange={(value) => onChange("purpose", value)}
      />
      <TextField
        id="gost-inn"
        label={t("gost.payeeInn")}
        value={values.payeeInn ?? ""}
        hint={t("gost.hintInn")}
        error={errorFor("PayeeINN")}
        inputMode="numeric"
        onChange={(value) => onChange("payeeInn", digits(value, 12))}
      />
      <TextField
        id="gost-kpp"
        label={t("gost.kpp")}
        value={values.kpp ?? ""}
        hint={t("gost.hintKpp")}
        error={errorFor("KPP")}
        onChange={(value) =>
          onChange(
            "kpp",
            value
              .toUpperCase()
              .replace(/[^0-9A-Z]/g, "")
              .slice(0, 9),
          )
        }
      />
      <TextField
        id="gost-kbk"
        label={t("gost.cbc")}
        value={values.cbc ?? ""}
        hint={t("gost.hintKbk")}
        error={errorFor("CBC")}
        inputMode="numeric"
        onChange={(value) => onChange("cbc", digits(value, 20))}
      />
      <TextField
        id="gost-oktmo"
        label={t("gost.oktmo")}
        value={values.oktmo ?? ""}
        hint={t("gost.hintOktmo")}
        error={errorFor("OKTMO")}
        inputMode="numeric"
        onChange={(value) => onChange("oktmo", digits(value, 11))}
      />
    </div>
  );
}
