const UI_ATTRIBUTES = new Set([
  "placeholder",
  "title",
  "alt",
  "aria-label",
  "aria-description",
  "aria-placeholder",
]);

function hasLetters(value) {
  return /[A-Za-zА-Яа-яЁё]/.test(value);
}

const rule = {
  meta: {
    type: "problem",
    docs: {
      description: "UI copy must come from the ru/en dictionaries.",
    },
    schema: [],
    messages: {
      hardcoded:
        "Hardcoded UI string. Add it to the ru/en dictionaries and call t().",
    },
  },
  create(context) {
    const filename = context.filename ?? context.getFilename();
    const normalized = filename.split("\\").join("/");
    if (
      normalized.includes("/i18n/dictionaries/") ||
      normalized.endsWith(".test.ts") ||
      normalized.endsWith(".test.tsx")
    ) {
      return {};
    }

    function report(node, value) {
      if (typeof value === "string" && hasLetters(value.trim())) {
        context.report({ node, messageId: "hardcoded" });
      }
    }

    return {
      JSXText(node) {
        report(node, node.value);
      },
      JSXAttribute(node) {
        if (
          node.name.type !== "JSXIdentifier" ||
          !UI_ATTRIBUTES.has(node.name.name)
        ) {
          return;
        }
        if (node.value && node.value.type === "Literal") {
          report(node, node.value.value);
        }
        if (
          node.value &&
          node.value.type === "JSXExpressionContainer" &&
          node.value.expression.type === "Literal"
        ) {
          report(node, node.value.expression.value);
        }
      },
      JSXExpressionContainer(node) {
        if (
          node.parent.type !== "JSXElement" &&
          node.parent.type !== "JSXFragment"
        ) {
          return;
        }
        if (node.expression.type === "Literal") {
          report(node, node.expression.value);
        }
        if (
          node.expression.type === "TemplateLiteral" &&
          node.expression.expressions.length === 0
        ) {
          report(
            node,
            node.expression.quasis.map((part) => part.value.cooked).join(""),
          );
        }
      },
    };
  },
};

const plugin = {
  rules: {
    "no-hardcoded-ui-string": rule,
  },
};

export default plugin;
