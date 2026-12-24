/** Windows and Chrome drop longer links without a word, and then no email opens at all. */
const LONGEST_MAIL_LINK = 2000;

export interface MailLink {
  href: string;
  /** False when the message does not fit in the link, and has to be pasted. */
  hasText: boolean;
}

/** Opens a new email. An address from a resume cannot add its own commands, such as a copy. */
export function mailLink(email: string, subject: string, text: string): MailLink {
  const to = `mailto:${encodeURIComponent(email).replace("%40", "@")}?subject=${encodeURIComponent(subject)}`;
  const href = `${to}&body=${encodeURIComponent(text.replace(/\r?\n/g, "\r\n"))}`;
  return href.length > LONGEST_MAIL_LINK ? { href: to, hasText: false } : { href, hasText: true };
}

/** The number as WhatsApp wants it, or null when the country is not certain. It is never guessed. */
export function whatsAppNumber(phone: string): string | null {
  const [, rest] = /^\s*\(?(?:\+|00)(.+)$/.exec(phone) ?? [];
  // In "+44 (0)20 …" the zero is only for calls inside the country.
  const digits = rest?.replace("(0)", "").replace(/\D/g, "") ?? "";
  return digits.length >= 8 && digits.length <= 15 ? digits : null;
}

export const whatsAppLink = (number: string, text: string) =>
  `https://wa.me/${number}?text=${encodeURIComponent(text)}`;
