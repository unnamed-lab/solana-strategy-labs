import type { Metadata } from "next";
import type { ReactElement } from "react";

import { ModelLabScreen } from "@/components/modellab/model-lab-screen";

export const metadata: Metadata = { title: "Model Lab" };

export const dynamic = "force-dynamic";

export default function ModelLabPage(): ReactElement {
  return <ModelLabScreen />;
}
