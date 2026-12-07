import type { ReactNode } from "react";

import { ShellFrame } from "./shell-frame";

/*
 * Every route renders inside this shell: one rail, one content column, one
 * mobile navigation. Pages supply their own header and panels, never their own
 * navigation or page frame.
 */
export function AppShell({ children }: { children: ReactNode }) {
  return <ShellFrame>{children}</ShellFrame>;
}
