export async function copyWithFeedback(
  text: string,
  success: string,
  notify: (message: string) => void,
): Promise<void> {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    notify("Could not copy. Check clipboard permissions and retry.");
    return;
  }
  notify(success);
}
