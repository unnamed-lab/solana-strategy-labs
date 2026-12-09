/** Only presentation text is cleaned; original bytes remain in the trace/hash. */
export function replayText(value: string, maxLength = 240): string {
  return value.replace(/[\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/g, "").slice(0, maxLength);
}
