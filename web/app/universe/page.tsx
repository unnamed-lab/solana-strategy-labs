import { redirect } from "next/navigation";

/** The pool universe now lives inside Markets as the Solana pools view. */
export default function UniversePage(): never {
  redirect("/markets?view=pools");
}
