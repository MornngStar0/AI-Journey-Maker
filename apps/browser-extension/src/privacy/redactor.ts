const SENSITIVE_NAME_RE = /(password|passwd|pwd|secret|token|apikey|api_key|auth|cookie|ssn|cvv|cvc|card|credit|otp|pin)/i;
const BEARER_RE = /\bBearer\s+[A-Za-z0-9\-._~+/]+=*/gi;
const CARD_DIGITS_RE = /\b(?:\d[ -]*?){13,19}\b/g;

export interface RedactionCheckInput {
  inputType?: string;
  name?: string;
  id?: string;
  autocomplete?: string;
  value?: string;
}

export interface RedactionResult {
  sensitive: boolean;
  safeValue: string | null;
  rules: string[];
}

export function isDomainExcluded(urlStr: string, excludedDomains: string[]): boolean {
  try {
    const hostname = new URL(urlStr).hostname.toLowerCase();
    return excludedDomains.some((dom) => {
      const d = dom.trim().toLowerCase();
      return d.length > 0 && (hostname === d || hostname.endsWith(`.${d}`));
    });
  } catch {
    return true;
  }
}

export function redactFieldInteraction(input: RedactionCheckInput): RedactionResult {
  const rules: string[] = [];
  const typeLow = (input.inputType || "").toLowerCase();
  const autoLow = (input.autocomplete || "").toLowerCase();
  const ident = `${input.name || ""} ${input.id || ""}`;

  if (typeLow === "password" || typeLow === "hidden") {
    rules.push(`${typeLow}_mask`);
  }
  if (autoLow.startsWith("cc-") || autoLow.includes("password")) {
    rules.push("autocomplete_sensitive_mask");
  }
  if (SENSITIVE_NAME_RE.test(ident)) {
    rules.push("sensitive_identifier_mask");
  }

  if (rules.length > 0) {
    return { sensitive: true, safeValue: "[REDACTED]", rules };
  }

  let val = input.value ?? "";
  if (BEARER_RE.test(val)) {
    val = val.replace(BEARER_RE, "Bearer [REDACTED]");
    rules.push("token_strip");
  }
  if (CARD_DIGITS_RE.test(val)) {
    val = val.replace(CARD_DIGITS_RE, "[CARD_REDACTED]");
    rules.push("payment_card_mask");
  }

  return {
    sensitive: rules.length > 0,
    safeValue: val.slice(0, 120),
    rules: rules.length > 0 ? rules : ["standard_pii_check"],
  };
}
